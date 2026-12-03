#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Coletor da legislação do Estado do Paraná (portal da Casa Civil) - projeto leis-abertas.

Só biblioteca padrão (Python 3.11). Rodar com `python -I pr.py ...`.

Fonte: https://www.legislacao.pr.gov.br/legislacao/  (sem login, sem bloqueio).
Política de cortesia: no máximo 2 requisições por segundo (global, mesmo com
várias threads), User-Agent identificado, retentativas só para erro transitório
(5xx/timeout). HTTP 403/429 ou CAPTCHA => o coletor PARA e reporta; nunca contorna.

Exemplos
  # contar (não baixa nada): Leis e LCs, 1989-2026
  python -I pr.py --tipos lei,lc --de 1989 --ate 2026 --listar
  # normas específicas pelo codAto do portal
  python -I pr.py --codatos 9779,9371,7352 --saida ../leis-abertas-acervo
  # todas as leis ordinárias de 2024, guardando o HTML bruto (gzip) em _fonte/PR
  python -I pr.py --tipos lei --de 2024 --ate 2024 --saida ../leis-abertas-acervo --bruto

Saída
  <saida>/estaduais/PR/<pasta>/<ANO>/<arquivo>.md      pastas: constituicao,
      emendas-constitucionais, leis-ordinarias, leis-complementares, decretos
  <saida>/estaduais/PR/corrigendas/<ANO>/<arquivo>-corrigenda-<cod>.md
  <saida>/estaduais/PR/_falhas.jsonl                   falhas (uma por linha, JSON)
  <saida>/_fonte/PR/<pasta>/<ANO>/<cod>.html.gz        bruto (opcional, --bruto)

O texto gravado é o "compilado": trechos revogados (<strike>) são removidos do corpo e as
notas de alteração ("(Redação dada pela ...)", "(Revogado pela ...)") são mantidas.

Particularidades do portal (observadas na coleta de teste de 2024)
  * A listagem por tipo+ano é a "pesquisa por tema": o total ("419 registros") conta uma linha por tema
    (atos com 2 temas aparecem 2x, às vezes em páginas diferentes) e NÃO traz atos sem tema. Por isso o
    coletor deduplica por codAto e, depois da listagem, sonda pela pesquisa rápida (tipo+número+ano) os
    números que faltam entre o menor e o maior do ano (e 3 números além de cada ponta).
  * A pesquisa rápida respondeu HTTP 403 numa rodada com 2 threads: o coletor para (exit code 2) e grava o
    corpo da resposta em <saida>/_fonte/PR/_bloqueio-*.html. Ao retomar, rode de novo (é idempotente) e
    prefira esperar; a sonda agora é sequencial e com pausa extra.
  * Registros sem nenhum texto (ex.: codAto 322496, Lei 21.926/2024) são tratados como "ato vazio" e vão
    para _falhas.jsonl em vez de gerar um .md vazio.
"""
from __future__ import annotations

import argparse
import gzip
import html
import http.cookiejar
import json
import os
import re
import socket
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

BASE = "https://www.legislacao.pr.gov.br/legislacao/"
URL_ATO = BASE + "exibirAto.do?action=iniciarProcesso&codAto={cod}"
URL_COMPILADO = (BASE + "exibirAto.do?action=localizarAto&codTipoAto={tipo}&nroAto={nro}"
                 "&dataAto={dataato}&dataPublicacao={datapub}&tipoVisualizacao=compilado")
URL_LISTA = BASE + "pesquisarAto.do?action=listar&opt=tm&site=1"
URL_LISTA_PAG = BASE + "pesquisarAto.do?action=listar&opt=tm&indice={i}&totalRegistros={t}"
URL_LISTA_R = BASE + "pesquisarAto.do?action=listar&opt=r&site=1"  # pesquisa rápida: tipo + número + ano
UA = "leis-abertas/0.1 (coletor de legislacao; projeto aberto)"
INTERVALO_MIN = 0.5  # segundos entre inícios de requisição => no máximo 2 req/s
VERSAO_TEXTO = "compilada (portal Casa Civil PR)"

# chave da CLI -> (codTipoAto, tipo canônico, pasta, prefixo do arquivo)
TIPOS = {
    "lei": (1, "Lei Ordinária", "leis-ordinarias", "lei"),
    "lc": (3, "Lei Complementar", "leis-complementares", "lei-complementar"),
    "ec": (9, "Emenda Constitucional", "emendas-constitucionais", "emenda-constitucional"),
    "constituicao": (10, "Constituição Estadual", "constituicao", "constituicao"),
    "decreto": (11, "Decreto", "decretos", "decreto"),
}
COD2CHAVE = {v[0]: k for k, v in TIPOS.items()}
MESES = {"janeiro": 1, "fevereiro": 2, "marco": 3, "abril": 4, "maio": 5, "junho": 6, "julho": 7,
         "agosto": 8, "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12}


class Bloqueio(Exception):
    """HTTP 403/429 ou CAPTCHA: a execução deve parar (nunca contornar)."""


class ErroHTTP(Exception):
    pass


# --------------------------------------------------------------------------- utilidades
def norm(s: str) -> str:
    return re.sub(r"[\s\u00a0\u2028\u2029\u0085]+", " ", s or "").strip()


def sem_acento(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def saneia(s: str) -> str:
    s = sem_acento(s).lower()
    s = re.sub(r"[^a-z0-9.\-]+", "-", s)
    s = re.sub(r"-{2,}", "-", s).strip("-.")
    return s or "sem-nome"


def sem_tags(s: str) -> str:
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    return norm(html.unescape(s))


def yq(s) -> str:
    """Escalar YAML entre aspas duplas (JSON é YAML válido)."""
    s = norm(str(s)) if s is not None else ""
    return json.dumps(s, ensure_ascii=False)


def iso(dmy: str) -> str:
    m = re.fullmatch(r"\s*(\d{1,2})/(\d{1,2})/(\d{4})\s*", dmy or "")
    return f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}" if m else ""


def extenso_dmy(dia, mes, ano) -> str:
    n = MESES.get(sem_acento(mes).lower())
    return f"{int(dia):02d}/{n:02d}/{ano}" if n else ""


def agora_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def limpa_controle(s: str) -> str:
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", s)


# --------------------------------------------------------------------------- HTTP
class Cliente:
    """urllib + cookies + limitador global (<= 2 req/s) + retentativas."""

    def __init__(self, intervalo: float = INTERVALO_MIN, timeout: int = 60):
        self.intervalo = max(intervalo, INTERVALO_MIN)
        self.timeout = timeout
        jar = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
        self._lock = threading.Lock()
        self._prox = 0.0
        self.n = 0
        self.lat = 0.0
        self.parar = threading.Event()

    # Marcadores de desafio REAL. A palavra "captcha" sozinha não serve: o formulário de pesquisa do portal
    # a menciona em JavaScript comentado (falso positivo observado na 1ª versão do coletor).
    _DESAFIO = re.compile(rb"g-recaptcha|recaptcha/api|hcaptcha|h-captcha|cf-chl|cf-challenge|captcha-delivery|"
                          rb"px-captcha|name=\"captchaText\"|id=\"captchaText\"|are you (a )?human", re.I)
    pasta_bloqueio: Path | None = None

    def desafio(self, corpo: bytes) -> bool:
        return bool(self._DESAFIO.search(corpo))

    def salvar_bloqueio(self, corpo: bytes) -> str:
        try:
            if self.pasta_bloqueio:
                self.pasta_bloqueio.mkdir(parents=True, exist_ok=True)
                p = self.pasta_bloqueio / f"_bloqueio-{datetime.now().strftime('%Y%m%d-%H%M%S')}.html"
                p.write_bytes(corpo)
                return str(p)
        except OSError:
            pass
        return "não salvo"

    def _vez(self):
        with self._lock:
            agora = time.monotonic()
            t = max(agora, self._prox)
            self._prox = t + self.intervalo
        if t > agora:
            time.sleep(t - agora)

    def pedir(self, url: str, dados: bytes | None = None) -> bytes:
        cab = {"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,*/*;q=0.8"}
        if dados is not None:
            cab["Content-Type"] = "application/x-www-form-urlencoded"
        ultimo = "?"
        for tent in range(1, 4):
            if self.parar.is_set():
                raise Bloqueio("execução interrompida (bloqueio detectado antes)")
            self._vez()
            t0 = time.monotonic()
            try:
                req = urllib.request.Request(url, data=dados, headers=cab)
                with self.op.open(req, timeout=self.timeout) as r:
                    corpo = r.read()
                with self._lock:
                    self.n += 1
                    self.lat += time.monotonic() - t0
                if self.desafio(corpo):
                    self.parar.set()
                    raise Bloqueio(f"CAPTCHA/desafio detectado em {url} (corpo salvo em {self.salvar_bloqueio(corpo)})")
                return corpo
            except urllib.error.HTTPError as e:
                if e.code in (403, 429):
                    self.parar.set()
                    try:
                        corpo_erro = e.read()
                    except Exception:  # noqa: BLE001
                        corpo_erro = b""
                    ra = e.headers.get("Retry-After") if e.headers else None
                    raise Bloqueio(f"HTTP {e.code} em {url} (Retry-After={ra}; corpo salvo em "
                                   f"{self.salvar_bloqueio(corpo_erro)})") from None
                ultimo = f"HTTP {e.code}"
                if e.code < 500:
                    break
            except Bloqueio:
                raise
            except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, OSError) as e:
                ultimo = repr(e)
            time.sleep(2 * tent)
        raise ErroHTTP(f"{ultimo} em {url}")


# --------------------------------------------------------------------------- listagem
def corpo_lista(cod_tipo: int, ano_ini: int, ano_fim: int | None) -> bytes:
    campos = [("pesquisou", ""), ("opcaoAno", "1"), ("opcaoNro", "1"), ("optPesquisa", "3"), ("site", "1"),
              ("tema", "0"), ("anoInicialAtoTema", str(ano_ini)),
              ("anoFinalAtoTema", "" if not ano_fim or ano_fim == ano_ini else str(ano_fim)),
              ("nroInicialAtoTema", ""), ("nroFinalAtoTema", ""), ("tiposAtoTema", str(cod_tipo)),
              ("tipoOrdenacao", ""), ("ordAsc", "")]
    return urllib.parse.urlencode(campos).encode()


def parse_lista(txt: str) -> tuple[int, int, list[dict]]:
    """Retorna (total, n_paginas, linhas)."""
    m = re.search(r"Total de (\d+) registros", txt)
    total = int(m[1]) if m else 0
    m = re.search(r"P&aacute;gina (\d+) de (\d+)", txt)
    paginas = int(m[2]) if m else (1 if total else 0)
    linhas = []
    for tr in re.split(r"<tr\b", txt):
        m = re.search(r"javascript:exibir\('(\d+)'\)", tr)
        if not m:
            continue
        cod = int(m[1])
        epi = re.search(r"_epigrafeAto\">(.*?)</div>", tr, re.S)
        sum_ = re.search(r"_descricaoItemAto\">(.*?)</div>", tr, re.S)
        pub = re.search(r"_dataPublicacaoStr\">(.*?)</div>", tr, re.S)
        linhas.append({"cod": cod, "epigrafe": sem_tags(epi[1]) if epi else "",
                       "sumula": sem_tags(sum_[1]) if sum_ else "",
                       "data_pub": sem_tags(pub[1]) if pub else ""})
    return total, paginas, linhas


def dica_da_linha(linha: dict, cod_tipo: int) -> dict:
    """Deduz número e data do ato a partir da epígrafe ('Lei 22.284 - 19 de Dezembro de 2024')."""
    d = {"tipo_cod": cod_tipo, "data_pub": linha.get("data_pub", ""), "sumula": linha.get("sumula", ""),
         "epigrafe": linha.get("epigrafe", "")}
    m = re.match(r"^.+?\s+(\d[\d.]*)\s*-\s*(\d{1,2})\s+de\s+(\S+)\s+de\s+(\d{4})\s*$", linha.get("epigrafe", ""))
    if m and re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}", d["data_pub"] or ""):
        dmy = extenso_dmy(m[2], m[3], m[4])
        if dmy:
            d.update(nro=m[1].replace(".", ""), data_ato=dmy)
    return d


# --------------------------------------------------------------------------- conversão do HTML do ato
class Corpo(HTMLParser):
    """HTML do ato (a partir do <h3>) -> blocos Markdown simples.

    - rótulo (<b class="labelAto">) vira **Rótulo** (sem o ponto final);
    - conteúdo dentro de <strike> é descartado; o que vem fora (notas "(Revogado pela ...)") fica;
      se sobra só o rótulo + nota, mantém "**Art. 7º** (Revogado pela ...)"; se não sobra nada, some;
    - <div align=center> (capítulos, títulos) vira linhas em negrito; <table> vira tabela pipe.
    """

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocos: list[str] = []
        self.ementa: str | None = None
        self.titulo = ""
        self.visto = False
        self._skip = 0
        self._strike = 0
        self._h3 = False
        self._h3_txt: list[str] = []
        self._divs: list[bool] = []
        self._tab = 0
        self._rows: list[list[str]] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None
        self._novo()

    def _novo(self):
        self._modo = None
        self._tem_lab = False
        self._in_lab = False
        self._lab: list[str] = []
        self._lab_struck = False
        self._struck = False
        self._linhas: list[list[str]] = [[]]

    # -- tabelas
    def _fecha_celula(self):
        if self._cell is not None and self._row is not None:
            self._row.append(norm("".join(self._cell)))
        self._cell = None

    def _fecha_linha(self):
        self._fecha_celula()
        if self._row:
            self._rows.append(self._row)
        self._row = None

    def _fecha_tabela(self):
        self._fecha_linha()
        rows = [r for r in self._rows if any(r)]
        self._rows = []
        if not rows:
            return
        n = max(len(r) for r in rows)

        def lin(r):
            r = r + [""] * (n - len(r))
            return "| " + " | ".join(c.replace("|", "\\|") for c in r) + " |"

        out = [lin(rows[0]), "| " + " | ".join(["---"] * n) + " |"] + [lin(r) for r in rows[1:]]
        self.blocos.append("\n".join(out))

    # -- blocos
    def _flush(self):
        modo, tem_lab, lab, lab_struck = self._modo, self._tem_lab, self._lab, self._lab_struck
        struck, linhas = self._struck, self._linhas
        centro = bool(self._divs and self._divs[-1])
        self._novo()
        if modo is None and not self.visto:
            return  # texto solto antes do primeiro bloco ("Publicado no Diário Oficial ...")
        textos = [t for t in (norm("".join(l)) for l in linhas) if t]
        rotulo = norm("".join(lab))
        if not textos and (struck or lab_struck or not rotulo):
            return
        if any("Este texto não substitui" in t for t in textos):
            return
        if centro:
            self.blocos.append("  \n".join(f"**{t}**" for t in textos))
            return
        if tem_lab:
            corpo = " ".join(textos)
            rot = rotulo[:-1].rstrip() if rotulo.endswith(".") else rotulo
            if self.ementa is None and re.match(r"(s[uú]mula|ementa)\b", rot, re.I) and corpo:
                self.ementa = corpo
            self.blocos.append(f"**{rot}** {corpo}".rstrip() if rot else corpo)
        else:
            self.blocos.append("  \n".join(textos))

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style"):
            self._skip += 1
            return
        if self._skip:
            return
        if tag == "h3":
            self._h3 = True
            return
        if tag in ("strike", "s", "del"):
            self._strike += 1
            return
        if self._tab:
            if tag == "table":
                self._tab += 1
            elif tag == "tr":
                self._fecha_linha()
                self._row = []
            elif tag in ("td", "th"):
                self._fecha_celula()
                if self._row is None:
                    self._row = []
                self._cell = []
            elif tag in ("br", "p", "div") and self._cell is not None:
                self._cell.append(" ")
            return
        if tag == "table":
            self._flush()
            self.visto = True
            self._tab = 1
            self._rows, self._row, self._cell = [], None, None
        elif tag == "p":
            self._flush()
            self.visto = True
            self._modo = "p"
        elif tag == "div":
            self._flush()
            self.visto = True
            self._divs.append("center" in (a.get("align") or "").lower())
            self._modo = "div"
        elif tag == "br":
            self._linhas.append([])
        elif tag == "b" and "labelato" in (a.get("class") or "").lower():
            self._in_lab = True
            self._tem_lab = True

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._skip = max(0, self._skip - 1)
            return
        if self._skip:
            return
        if tag == "h3":
            self._h3 = False
            if not self.titulo:
                self.titulo = norm("".join(self._h3_txt))
            return
        if tag in ("strike", "s", "del"):
            self._strike = max(0, self._strike - 1)
            return
        if self._tab:
            if tag in ("td", "th"):
                self._fecha_celula()
            elif tag == "tr":
                self._fecha_linha()
            elif tag == "table":
                self._tab -= 1
                if self._tab == 0:
                    self._fecha_tabela()
            return
        if tag == "b" and self._in_lab:
            self._in_lab = False
        elif tag == "p":
            self._flush()
        elif tag == "div":
            self._flush()
            if self._divs:
                self._divs.pop()
        elif tag == "form":
            self._flush()

    def handle_data(self, d):
        if self._skip:
            return
        if self._h3:
            self._h3_txt.append(d)
            return
        if self._tab:
            if self._cell is not None and not self._strike:
                self._cell.append(d)
            return
        if self._in_lab:
            self._lab.append(d)
            if self._strike and d.strip():
                self._lab_struck = True
            return
        if self._strike:
            if d.strip():
                self._struck = True
            return
        self._linhas[-1].append(d)


def hidden_inputs(txt: str) -> dict:
    d = {}
    for m in re.finditer(r"<input\b([^>]*)>", txt, re.I):
        at = {k.lower(): v for k, v in re.findall(r'([\w-]+)\s*=\s*"([^"]*)"', m[1])}
        if at.get("type", "").lower() == "hidden" and "name" in at:
            d[at["name"]] = html.unescape(at.get("value", ""))
    return d


def parse_publicacao(pre: str) -> tuple[str, str]:
    """('DIOE n. 4425 de 11/01/1995', '1995-01-11') a partir de 'Publicado no Diário Oficial n. 4425 de 11 de Janeiro de 1995'."""
    m = re.search(r"(?:n\S{0,3}\.?\s*([0-9][\w.\-/]*)\s+)?de\s+(\d{1,2})\s+de\s+([^\W\d_]+)\s+de\s+(\d{4})", pre, re.I)
    if m:
        dmy = extenso_dmy(m[2], m[3], m[4])
        if dmy:
            return (f"DIOE n. {m[1]} de {dmy}" if m[1] else f"DIOE de {dmy}"), iso(dmy)
    return re.sub(r"^Publicado\s+no\s+", "", pre, flags=re.I).strip(), ""


def extrair(txt: str) -> dict | None:
    """Metadados + blocos do ato; None se o ato é vazio (página sem <h3>)."""
    m = re.search(r"<h3\b", txt, re.I)
    if not m:
        return None
    fim = txt.find("</form>", m.start())
    trecho = txt[m.start(): fim if fim != -1 else len(txt)]
    p = Corpo()
    p.feed(trecho)
    p.close()
    p._flush()
    pre = re.split(r"<(?:p|div|table)\b", trecho, maxsplit=1, flags=re.I)[0]
    pre = sem_tags(pre.split("</h3>", 1)[-1])
    return {"titulo": p.titulo, "ementa": p.ementa or "", "blocos": p.blocos, "pre": pre, "trecho": trecho}


# --------------------------------------------------------------------------- gravação
def front_matter(campos: list[tuple[str, str]]) -> str:
    return "---\n" + "\n".join(f"{k}: {v}" for k, v in campos) + "\n---\n"


def renderizar(cod: int, txt: str, dica: dict | None = None, hoje: str | None = None) -> dict:
    """HTML compilado -> {'md', 'tipo_cod', 'nro', 'data_ato', 'corrigenda', ...}. Levanta ValueError se vazio."""
    dica = dica or {}
    ex = extrair(txt)
    if ex is None:
        raise ValueError("ato vazio (página sem <h3>)")
    hid = hidden_inputs(txt)
    tipo_cod = int(hid.get("codTipoAto") or dica.get("tipo_cod") or 0)
    if tipo_cod not in COD2CHAVE:
        raise ValueError(f"tipo de ato não suportado: codTipoAto={tipo_cod}")
    nro = (hid.get("nroAto") or dica.get("nro") or "").strip()
    data_ato = iso(hid.get("dataAto") or dica.get("data_ato") or "")
    data_pub = iso(hid.get("dataPublicacao") or dica.get("data_pub") or "")
    publicacao, pub_iso = parse_publicacao(ex["pre"])
    data_pub = data_pub or pub_iso
    titulo = ex["titulo"] or dica.get("epigrafe", "")
    ementa = ex["ementa"] or dica.get("sumula", "")
    tipo = TIPOS[COD2CHAVE[tipo_cod]][1]
    blocos = ex["blocos"]
    if not blocos:
        raise ValueError("ato vazio (registro do portal sem texto compilado)")
    corrigenda = bool(re.search(r"corrigenda", f"{titulo} {ementa}", re.I)) or any(
        re.match(r"\W*corrigenda\b", b.replace("*", ""), re.I) for b in blocos[:3])
    corrige = None
    if corrigenda:
        for c in re.findall(r"codAto=(\d+)", ex["trecho"]):
            if int(c) != cod:
                corrige = int(c)
                break
    campos = [("titulo", yq(titulo)), ("uf", '"PR"'), ("tipo", yq(tipo)),
              ("numero", yq("" if tipo_cod == 10 or nro == "0" else nro)),
              ("data", data_ato or '""'), ("ementa", yq(ementa)), ("versao_texto", yq(VERSAO_TEXTO)),
              ("publicacao", yq(publicacao)), ("data_publicacao", data_pub or '""'),
              ("fonte", yq(URL_ATO.format(cod=cod))), ("cod_ato", str(cod)),
              ("baixado_em", hoje or date.today().isoformat())]
    if corrigenda:
        campos.append(("corrigenda", "true"))
        if corrige:
            campos.append(("corrige", str(corrige)))
    corpo = limpa_controle("\n\n".join(blocos))
    md = front_matter(campos) + f"# {norm(titulo)}\n\n" + corpo + "\n"
    return {"md": md, "tipo_cod": tipo_cod, "nro": nro, "data_ato": data_ato, "data_pub": data_pub,
            "corrigenda": corrigenda, "corrige": corrige, "titulo": titulo,
            "n_fffd": md.count("\ufffd"), "n_blocos": len(blocos)}


def escrever(path: Path, dados: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(dados)
    for i in range(5):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.2 * (i + 1))
    os.replace(tmp, path)


def cod_do_arquivo(p: Path) -> int | None:
    try:
        with open(p, "rb") as f:
            m = re.search(r"^cod_ato:\s*(\d+)\s*$", f.read(3000).decode("utf-8", "replace"), re.M)
        return int(m[1]) if m else None
    except OSError:
        return None


class Ctx:
    def __init__(self, a):
        self.cli = Cliente(a.intervalo)
        self.saida = Path(a.saida)
        self.raiz = self.saida / "estaduais" / "PR"
        self.fonte = self.saida / "_fonte" / "PR"
        self.cli.pasta_bloqueio = self.fonte
        self.forcar = a.forcar
        self.bruto = a.bruto
        self.max = a.max
        self.sem_sonda = a.sem_sonda
        self.lock = threading.Lock()
        self.existentes: dict[int, Path] = {}
        self.stats = {"gravados": 0, "pulados": 0, "falhas": 0, "corrigendas": 0, "vazios": 0}
        self.tempos: list[float] = []
        self.por_ano: dict[str, int] = {}
        self.iniciados = 0
        self.hoje = date.today().isoformat()

    def indexar(self):
        if self.raiz.exists():
            for p in self.raiz.rglob("*.md"):
                c = cod_do_arquivo(p)
                if c is not None:
                    self.existentes[c] = p

    def falha(self, cod, etapa, erro, url=""):
        reg = {"quando": agora_iso(), "cod_ato": cod, "etapa": etapa, "erro": str(erro), "url": url}
        with self.lock:
            self.stats["falhas"] += 1
            self.raiz.mkdir(parents=True, exist_ok=True)
            with open(self.raiz / "_falhas.jsonl", "a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(reg, ensure_ascii=False) + "\n")


def lista_codatos(s: str) -> list[int]:
    return [int(x) for x in re.split(r"[,\s;]+", s.strip()) if x]


def buscar_compilado(ctx: Ctx, cod: int, dica: dict) -> tuple[str, bytes, dict, int]:
    """Baixa o texto compilado. Usa a dica da listagem (1 requisição) ou a página do ato (2)."""
    nreq = 0
    d = dict(dica)
    for tentativa in (1, 2):
        if not (d.get("nro") is not None and d.get("data_ato") and d.get("data_pub") and d.get("tipo_cod")):
            bruto = ctx.cli.pedir(URL_ATO.format(cod=cod))
            nreq += 1
            txt = bruto.decode("utf-8", errors="replace")
            hid = hidden_inputs(txt)
            if not re.search(r"<h3\b", txt, re.I) or not hid.get("codTipoAto"):
                raise ValueError("ato vazio (página sem <h3>)")
            d.update(tipo_cod=int(hid["codTipoAto"]), nro=hid.get("nroAto", ""),
                     data_ato=hid.get("dataAto", ""), data_pub=hid.get("dataPublicacao", ""))
        url = URL_COMPILADO.format(tipo=d["tipo_cod"], nro=urllib.parse.quote(str(d["nro"])),
                                   dataato=urllib.parse.quote(d["data_ato"], safe="/"),
                                   datapub=urllib.parse.quote(d["data_pub"], safe="/"))
        bruto = ctx.cli.pedir(url)
        nreq += 1
        txt = bruto.decode("utf-8", errors="replace")
        if re.search(r"<h3\b", txt, re.I):
            return txt, bruto, d, nreq
        if tentativa == 1 and dica.get("data_ato"):
            d = {"tipo_cod": None}  # dica da listagem não bateu: refaz pela página do ato
            continue
        raise ValueError("texto compilado vazio (página sem <h3>)")
    raise ValueError("texto compilado vazio")


def processar(ctx: Ctx, cod: int, dica: dict | None = None) -> dict:
    dica = dica or {}
    if not ctx.forcar and cod in ctx.existentes:
        with ctx.lock:
            ctx.stats["pulados"] += 1
        return {"status": "pulado", "cod": cod}
    with ctx.lock:
        if ctx.max and ctx.iniciados >= ctx.max:
            return {"status": "limite", "cod": cod}
        ctx.iniciados += 1
    t0 = time.monotonic()
    etapa = "download"
    try:
        txt, bruto, d, nreq = buscar_compilado(ctx, cod, dica)
        etapa = "parse"
        r = renderizar(cod, txt, d, ctx.hoje)
        etapa = "escrita"
        tipo_cod = r["tipo_cod"]
        _, _, pasta, prefixo = TIPOS[COD2CHAVE[tipo_cod]]
        ano = (r["data_ato"] or r["data_pub"] or "sem-data")[:4]
        base = prefixo if tipo_cod == 10 or r["nro"] in ("", "0") else f"{prefixo}-{r['nro']}"
        nome = saneia(f"{base}-{r['data_ato'] or r['data_pub'] or 'sem-data'}")
        if r["corrigenda"]:
            nome += f"-corrigenda-{cod}"
            destino = ctx.raiz / "corrigendas" / ano
        else:
            destino = ctx.raiz / pasta / ano
        caminho = destino / f"{nome}.md"
        if caminho.exists() and cod_do_arquivo(caminho) not in (None, cod):
            caminho = destino / f"{nome}-id{cod}.md"  # mesma norma/data com outro codAto
        escrever(caminho, r["md"].encode("utf-8"))
        if ctx.bruto:
            escrever(ctx.fonte / ("corrigendas" if r["corrigenda"] else pasta) / ano / f"{cod}.html.gz",
                     gzip.compress(bruto, 6))
        dt = time.monotonic() - t0
        with ctx.lock:
            ctx.existentes[cod] = caminho
            ctx.stats["gravados"] += 1
            ctx.stats["corrigendas"] += 1 if r["corrigenda"] else 0
            ctx.tempos.append(dt)
            chave = f"{'corrigendas' if r['corrigenda'] else pasta}/{ano}"
            ctx.por_ano[chave] = ctx.por_ano.get(chave, 0) + 1
        return {"status": "ok", "cod": cod, "caminho": str(caminho), "dt": dt, "nreq": nreq,
                "n_fffd": r["n_fffd"], "corrigenda": r["corrigenda"], "corrige": r["corrige"]}
    except Bloqueio:
        raise
    except ValueError as e:
        if "vazio" in str(e):
            with ctx.lock:
                ctx.stats["vazios"] += 1
        ctx.falha(cod, etapa, e, URL_ATO.format(cod=cod))
        return {"status": "falha", "cod": cod, "erro": str(e)}
    except Exception as e:  # noqa: BLE001 - registrar e seguir
        ctx.falha(cod, etapa, f"{type(e).__name__}: {e}", URL_ATO.format(cod=cod))
        return {"status": "falha", "cod": cod, "erro": f"{type(e).__name__}: {e}"}


def busca_rapida(ctx: Ctx, cod_tipo: int, nro: int, ano: int) -> list[dict]:
    """Pesquisa rápida do portal (tipo + número + ano): devolve as linhas (cod, epígrafe, súmula, publicação)."""
    corpo = urllib.parse.urlencode([("pesquisou", ""), ("opcaoAno", "1"), ("opcaoNro", "1"), ("optPesquisa", "2"),
                                    ("site", "1"), ("tipoAto", str(cod_tipo)), ("nroAto", str(nro)),
                                    ("anoAto", str(ano))]).encode()
    return parse_lista(ctx.cli.pedir(URL_LISTA_R, corpo).decode("utf-8", errors="replace"))[2]


def sondar_lacunas(ctx: Ctx, pool: ThreadPoolExecutor, chave: str, ano: int, nums: set[int], vistos: set[int]) -> list[dict]:
    """A listagem por tema repete atos (uma linha por tema) e NÃO traz atos sem tema. Para completar, sonda pela
    pesquisa rápida cada número que falta entre o menor e o maior número visto no ano e, a partir das pontas,
    até 3 números seguidos sem resultado. Retorna os resultados de processar() dos atos achados."""
    cod_tipo = TIPOS[chave][0]
    lo, hi = min(nums), max(nums)
    achados: list[dict] = []
    sondados = [0]

    def sonda(n: int) -> bool:
        linhas = busca_rapida(ctx, cod_tipo, n, ano)
        with ctx.lock:
            sondados[0] += 1
        for ln in linhas:
            with ctx.lock:
                if ln["cod"] in vistos:
                    continue
                vistos.add(ln["cod"])
            achados.append(processar(ctx, ln["cod"], dica_da_linha(ln, cod_tipo)))
        return bool(linhas)

    # Sequencial e com pausa extra: a pesquisa rápida respondeu HTTP 403 numa rodada com 2 threads (ver relatório).
    for n in (n for n in range(lo, hi + 1) if n not in nums):
        sonda(n)
        time.sleep(0.5)
    for passo, n in ((-1, lo - 1), (+1, hi + 1)):
        sem_achado = 0
        while sem_achado < 3 and n >= 1 and not (ctx.max and ctx.iniciados >= ctx.max):
            sem_achado = 0 if sonda(n) else sem_achado + 1
            n += passo
            time.sleep(0.5)
    ctx.sondados = getattr(ctx, "sondados", 0) + sondados[0]
    return achados


def coletar_ano(ctx: Ctx, pool: ThreadPoolExecutor, chave: str, ano: int, ano_fim: int | None = None) -> dict:
    cod_tipo = TIPOS[chave][0]
    corpo = corpo_lista(cod_tipo, ano, ano_fim)
    total, paginas, pag = None, 1, 1
    vistos: set[int] = set()
    nums: set[int] = set()
    res = {"tipo": chave, "ano": ano if not ano_fim else f"{ano}-{ano_fim}", "total": 0, "enumerados": 0, "gravados": 0,
           "pulados": 0, "falhas": 0, "por_sonda": 0}
    while True:
        url = URL_LISTA if pag == 1 else URL_LISTA_PAG.format(i=pag, t=total)
        txt = ctx.cli.pedir(url, corpo).decode("utf-8", errors="replace")
        t, p, linhas = parse_lista(txt)
        if total is None:
            total, paginas = t, p
            res["total"] = total
        novas = [ln for ln in linhas if ln["cod"] not in vistos]
        vistos.update(ln["cod"] for ln in novas)
        for ln in novas:
            n_ato = dica_da_linha(ln, cod_tipo).get("nro", "")
            if n_ato.isdigit():
                nums.add(int(n_ato))
        out = list(pool.map(lambda ln: processar(ctx, ln["cod"], dica_da_linha(ln, cod_tipo)), novas))
        for o in out:
            k = {"ok": "gravados", "pulado": "pulados", "falha": "falhas"}.get(o["status"])
            if k:
                res[k] += 1
        n_ok = sum(1 for o in out if o["status"] == "ok")
        if n_ok and (res["gravados"] % 50 < n_ok or pag == paginas):
            med = sum(ctx.tempos) / max(1, len(ctx.tempos))
            print(f"  [{chave} {ano}] pág {pag}/{paginas}: gravados={res['gravados']} pulados={res['pulados']} "
                  f"falhas={res['falhas']} (média {med:.2f}s/ato)", flush=True)
        if pag >= paginas or (ctx.max and ctx.iniciados >= ctx.max) or not linhas:
            break
        pag += 1
    res["enumerados"] = len(vistos)
    if total is not None and len(vistos) != total:
        print(f"  AVISO [{chave} {ano}]: a listagem por tema informa {total} registros, mas há {len(vistos)} atos distintos "
              f"(o portal repete atos com mais de um tema e omite os sem tema).", flush=True)
    if not ano_fim and not ctx.sem_sonda and chave != "constituicao" and nums and not (ctx.max and ctx.iniciados >= ctx.max):
        achados = sondar_lacunas(ctx, pool, chave, ano, nums, vistos)
        for o in achados:
            k = {"ok": "gravados", "pulado": "pulados", "falha": "falhas"}.get(o["status"])
            if k:
                res[k] += 1
        res["por_sonda"] = len(achados)
        res["enumerados"] = len(vistos)
        print(f"  [{chave} {ano}] sonda por número: {len(achados)} ato(s) fora da listagem por tema "
              f"(números {min(nums)}-{max(nums)})", flush=True)
    return res


def contar(ctx: Ctx, chaves: list[str], de: int, ate: int, por_ano: bool):
    soma = 0
    for chave in chaves:
        cod_tipo = TIPOS[chave][0]
        if por_ano:
            sub = 0
            for ano in range(de, ate + 1):
                t, _, _ = parse_lista(ctx.cli.pedir(URL_LISTA, corpo_lista(cod_tipo, ano, None)).decode("utf-8", "replace"))
                print(f"{chave}\t{ano}\t{t}", flush=True)
                sub += t
            print(f"{chave}\t{de}-{ate}\t{sub}  (soma dos anos)", flush=True)
            soma += sub
        else:
            t, p, _ = parse_lista(ctx.cli.pedir(URL_LISTA, corpo_lista(cod_tipo, de, ate)).decode("utf-8", "replace"))
            print(f"{chave}\t{de}-{ate}\t{t}\t({p} páginas de 20)", flush=True)
            soma += t
    print(f"TOTAL\t{soma}", flush=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Coletor da legislação do Paraná (leis-abertas)")
    ap.add_argument("--tipos", default="", help="lei,lc,ec,constituicao,decreto (separados por vírgula)")
    ap.add_argument("--de", type=int, default=1989, help="ano inicial (padrão 1989)")
    ap.add_argument("--ate", type=int, default=date.today().year, help="ano final (padrão: ano corrente)")
    ap.add_argument("--codatos", default="", help="lista de codAto do portal, ex.: 9371,7352")
    ap.add_argument("--saida", default=str(Path(__file__).resolve().parents[2] / "leis-abertas-acervo"))
    ap.add_argument("--max", type=int, default=0, help="máximo de atos a baixar nesta execução (0 = sem limite)")
    ap.add_argument("--listar", action="store_true", help="só conta os registros por tipo (não baixa atos)")
    ap.add_argument("--por-ano", action="store_true", help="com --listar: contagem ano a ano")
    ap.add_argument("--forcar", action="store_true", help="regrava mesmo que o arquivo já exista")
    ap.add_argument("--bruto", action="store_true", help="guarda o HTML bruto (gzip) em <saida>/_fonte/PR/")
    ap.add_argument("--intervalo", type=float, default=INTERVALO_MIN, help="segundos entre requisições (mín. 0,5)")
    ap.add_argument("--sem-sonda", action="store_true", help="não usa a pesquisa rápida (opt=r) para achar lacunas")
    ap.add_argument("--faixa", action="store_true", help="uma única listagem por tema para todo o intervalo --de/--ate (em vez de ano a ano)")
    ap.add_argument("--trabalhadores", type=int, default=2, help="threads (o limite de 2 req/s vale para o conjunto)")
    a = ap.parse_args(argv)

    for fluxo in (sys.stdout, sys.stderr):
        try:
            fluxo.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass

    chaves = [c.strip().lower() for c in a.tipos.split(",") if c.strip()]
    ruins = [c for c in chaves if c not in TIPOS]
    if ruins:
        ap.error(f"tipo(s) desconhecido(s): {ruins}; use {list(TIPOS)}")
    if not chaves and not a.codatos:
        ap.error("informe --tipos ou --codatos")
    if a.listar and not chaves:
        ap.error("--listar precisa de --tipos")

    ctx = Ctx(a)
    t_ini = time.monotonic()
    resumo: list[dict] = []
    codigo = 0
    try:
        if a.listar:
            contar(ctx, chaves, a.de, a.ate, a.por_ano)
        else:
            if not a.forcar:
                ctx.indexar()
                print(f"Acervo existente: {len(ctx.existentes)} atos já gravados em {ctx.raiz}", flush=True)
            with ThreadPoolExecutor(max_workers=max(1, a.trabalhadores)) as pool:
                if a.codatos:
                    for cod in lista_codatos(a.codatos):
                        o = processar(ctx, cod)
                        print(f"  codAto {cod}: {o['status']}" + (f" -> {o.get('caminho')} ({o['dt']:.2f}s, {o['nreq']} req)"
                              if o["status"] == "ok" else f" {o.get('erro', '')}"), flush=True)
                for chave in chaves:
                    faixas = [(a.de, a.ate)] if (chave == "constituicao" or a.faixa) else [(y, None) for y in range(a.de, a.ate + 1)]
                    for ini, fim in faixas:
                        if a.max and ctx.iniciados >= a.max:
                            break
                        print(f"Listando {chave} {ini}{'-' + str(fim) if fim else ''} ...", flush=True)
                        resumo.append(coletar_ano(ctx, pool, chave, ini, fim))
    except Bloqueio as e:
        print(f"\nBLOQUEIO: {e}\nExecução interrompida; não foi feita nenhuma tentativa de contornar.", flush=True)
        codigo = 2
    except KeyboardInterrupt:
        print("\nInterrompido pelo usuário.", flush=True)
        codigo = 130
    dt = time.monotonic() - t_ini
    n = ctx.stats["gravados"]
    print("\n== RESUMO ==", flush=True)
    for r in resumo:
        print(f"  {r['tipo']} {r['ano']}: registros_na_listagem={r['total']} atos_distintos={r['enumerados']} "
              f"(por_sonda={r['por_sonda']}) gravados={r['gravados']} pulados={r['pulados']} falhas={r['falhas']}", flush=True)
    print(f"  stats={ctx.stats} sondas_por_numero={getattr(ctx, 'sondados', 0)}", flush=True)
    print(f"  requisições={ctx.cli.n} latência média={ctx.cli.lat / max(1, ctx.cli.n):.2f}s "
          f"tempo total={dt:.1f}s ({ctx.cli.n / max(dt, 1e-9):.2f} req/s)", flush=True)
    if n:
        print(f"  por ato: média de parede={dt / n:.2f}s; média em worker={sum(ctx.tempos) / n:.2f}s", flush=True)
    return codigo


if __name__ == "__main__":
    sys.exit(main())
