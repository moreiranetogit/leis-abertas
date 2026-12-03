#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Coletor TJPR: súmulas, enunciados (Câmaras/Seções) e enunciados das Turmas Recursais.

Uso:  python -I tjpr.py [--conjunto sumulas|turmas|enunciados|todos] [--max N] [--saida DIR]

Origem do conteúdo (portal Liferay do TJPR, verificado em 2026-10-23):
  * Súmulas e Enunciados: portlet br_jus_tjpr_portlet_atosNormativos_AtosNormativosPortlet.
    A página só carrega "Carregando conteúdo..." e busca os dados por POST em
      <pagina>?p_p_id=...&p_p_lifecycle=2&p_p_resource_id=%2Fpesquisar      (lista, JSON)
      <pagina>?p_p_id=...&p_p_lifecycle=2&p_p_resource_id=%2FobterMateria   (texto de 1 documento, JSON)
    Súmula = tipoDocumento 24 (página /jurisprudencia-sumulas);
    Enunciado = tipoDocumento 339 (página /enunciados).
  * Turmas Recursais: artigo estático (web content) em /enunciados-turmas-recursais.

Regras: respeita robots.txt, 1 requisição por ~1,1 s, User-Agent identificado, não contorna
bloqueio (HTTP 401/403/429 interrompem a coleta). Só biblioteca padrão. Idempotente.
"""
import argparse
import datetime as dt
import json
import math
import os
from pathlib import Path
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from html.parser import HTMLParser

UA = "leis-abertas/0.1 (coletor de legislacao; projeto aberto)"
HOST = "https://www.tjpr.jus.br"
SAIDA_PADRAO = str(Path(__file__).resolve().parents[2] / "leis-abertas-acervo" / "jurisprudencia" / "tjpr")
INTERVALO = 1.1  # segundos entre requisições (limite do projeto: <= 1 req/s)
TZ = dt.timezone(dt.timedelta(hours=-3))
HOJE = dt.datetime.now(TZ).date().isoformat()
PORTLET = ("p_p_id=br_jus_tjpr_portlet_atosNormativos_AtosNormativosPortlet&p_p_lifecycle=2"
           "&p_p_state=normal&p_p_mode=view&p_p_resource_id=%s&p_p_cacheability=cacheLevelPage")

CONJUNTOS = {
    "sumulas": dict(pagina="/jurisprudencia-sumulas", tipo_id="24", tipo="Súmula",
                    pasta="sumulas", prefixo="sumula",
                    orgao_fixo="Tribunal de Justiça do Estado do Paraná"),
    "enunciados": dict(pagina="/enunciados", tipo_id="339", tipo="Enunciado",
                       pasta="enunciados-camaras", prefixo="enunciado", orgao_fixo=None),
}
SIT_REVOGADA = {"REVOGADO", "SEMEFEITO"}


class Bloqueio(Exception):
    """Servidor recusou (401/403/429/451): parar, nunca contornar."""


class Cliente:
    def __init__(self):
        self.ultimo = 0.0
        self.total = 0

    def pedir(self, url, dados=None, extra=None):
        cab = {"User-Agent": UA, "Accept-Language": "pt-BR,pt;q=0.9"}
        if extra:
            cab.update(extra)
        corpo = None
        if dados is not None:
            corpo = urllib.parse.urlencode(dados).encode("utf-8")
            cab["Content-Type"] = "application/x-www-form-urlencoded; charset=UTF-8"
        for tentativa in range(1, 4):
            espera = INTERVALO - (time.monotonic() - self.ultimo)
            if espera > 0:
                time.sleep(espera)
            self.ultimo = time.monotonic()
            self.total += 1
            req = urllib.request.Request(url, data=corpo, headers=cab)
            try:
                with urllib.request.urlopen(req, timeout=40) as r:
                    return r.status, r.read()
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 429, 451):
                    raise Bloqueio("HTTP %s em %s" % (e.code, url))
                if e.code >= 500 and tentativa < 3:
                    time.sleep(3 * tentativa)
                    continue
                raise
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                if tentativa < 3:
                    time.sleep(3 * tentativa)
                    continue
                raise


def carregar_robots(cli):
    """Devolve o parser do robots.txt; None se o site não tem robots.txt (4xx)."""
    try:
        _, corpo = cli.pedir(HOST + "/robots.txt")
    except urllib.error.HTTPError as e:
        if 400 <= e.code < 500:
            return None
        raise
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(corpo.decode("utf-8", "replace").splitlines())
    return rp


def permitido(rp, url):
    return rp is None or rp.can_fetch(UA, url)


# ---------------------------------------------------------------- utilidades de texto
def slug(s):
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def q(v):
    """Escalar YAML entre aspas duplas (JSON é YAML válido)."""
    return json.dumps(v, ensure_ascii=False)


class _HtmlTexto(HTMLParser):
    BLOCOS = {"p", "div", "tr", "li", "table", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "blockquote"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.partes = []
        self.ignorar = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.ignorar += 1
        elif tag == "br" or tag in self.BLOCOS:
            self.partes.append("\n")
        elif tag in ("td", "th"):
            self.partes.append(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.ignorar = max(0, self.ignorar - 1)
        elif tag in self.BLOCOS:
            self.partes.append("\n")

    def handle_data(self, d):
        if not self.ignorar:
            self.partes.append(re.sub(r"\s+", " ", d))  # quebra de linha do fonte HTML não é quebra de parágrafo


def html_para_linhas(h):
    p = _HtmlTexto()
    p.feed(h)
    p.close()
    txt = "".join(p.partes).replace("\xa0", " ")
    linhas = [re.sub(r"[ \t\r\f\v]+", " ", l).strip() for l in txt.split("\n")]
    return [l for l in linhas if l]


def corpo_detalhe(texto_html):
    saida = []
    for l in html_para_linhas(texto_html):
        if re.match(r"^Di[áa]rio da Justi[çc]a Eletr[ôo]nico", l, re.I):
            continue  # cabeçalho do DJe (vira metadado)
        if re.match(r"^S[ÚU]MULA DA JURISPRUD[ÊE]NCIA PREDOMINANTE", l, re.I):
            continue  # cabeçalho genérico
        if re.match(r"^(S[ÚU]MULA|ENUNCIADO)\s+N\.?\s*[º°o]?\.?\s*\d+\s*$", l, re.I):
            continue  # título repetido
        if re.match(r"^[^\d:]{3,70}:$", l):
            l = "**%s**" % l  # rótulos (Referência:, Precedentes:, ...)
        saida.append(l)
    return "\n\n".join(saida)


def montar(meta, titulo, corpo):
    cab = ["---"] + ["%s: %s" % (k, v) for k, v in meta] + ["---", "", "# " + titulo, "", corpo.strip(), ""]
    return "\n".join(cab)


def _sem_baixado(t):
    return re.sub(r"^baixado_em:.*$", "", t, flags=re.M)


def gravar(caminho, conteudo):
    """Idempotente: não reescreve se só mudou baixado_em."""
    status = "novo"
    if os.path.exists(caminho):
        with open(caminho, encoding="utf-8") as f:
            antigo = f.read()
        if _sem_baixado(antigo) == _sem_baixado(conteudo):
            return "igual"
        status = "atualizado"
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding="utf-8", newline="\n") as f:
        f.write(conteudo)
    return status


def registrar_falha(saida, **dados):
    os.makedirs(saida, exist_ok=True)
    dados["quando"] = dt.datetime.now(TZ).isoformat(timespec="seconds")
    with open(os.path.join(saida, "_falhas.jsonl"), "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(dados, ensure_ascii=False) + "\n")


def titulo_caixa(s):
    peq = {"de", "da", "do", "das", "dos", "e", "em", "a", "o"}
    pal = s.lower().split()
    return " ".join(p if (i and p in peq) else p.capitalize() for i, p in enumerate(pal))


# ---------------------------------------------------------------- súmulas e enunciados (portlet)
def listar(cli, cfg):
    url = HOST + cfg["pagina"] + "?" + PORTLET % "%2Fpesquisar"
    regs, pagina, total = [], 1, None
    while total is None or len(regs) < total:
        form = {"formDate": str(int(time.time() * 1000)), "tiposDocumentoCheckbox": cfg["tipo_id"],
                "tiposDocumento": cfg["tipo_id"] + ",", "texto": "", "assunto": "", "numero": "", "ano": "",
                "pageNumber": str(pagina), "pageSize": "100", "ordenacao": "materiaDataPublicacao",
                "ordem": "DESC", "situacao": "", "idOrgao": ""}
        for tentativa in range(3):  # o portal às vezes devolve output vazio/lista com status 500
            _, corpo = cli.pedir(url, form, {"X-Requested-With": "XMLHttpRequest", "Accept": "application/json",
                                             "Referer": HOST + cfg["pagina"]})
            resp = json.loads(corpo.decode("utf-8"))
            out = resp.get("output")
            if isinstance(out, dict) and "registros" in out:
                break
            time.sleep(3 * (tentativa + 1))
        else:
            raise ValueError("listagem sem 'registros' (status %s)" % resp.get("status"))
        total = out["total"]
        if not out["registros"]:
            break
        regs.extend(out["registros"])
        pagina += 1
        if pagina > math.ceil(total / 100) + 1:
            break
    return regs


def parse_numero(r):
    nd = str(r.get("numeroDocumento") or "")
    m = re.search(r"n[º°o]\.?\s*(\d+)", r.get("descricao") or "", re.I)
    if m:
        return str(int(m.group(1)))
    if len(nd) > 4 and nd[4:].isdigit():
        return str(int(nd[4:]))
    return ""


def coletar_portlet(cli, rp, nome, saida, maximo):
    cfg = CONJUNTOS[nome]
    pasta = os.path.join(saida, cfg["pasta"])
    url_list = HOST + cfg["pagina"] + "?" + PORTLET % "%2Fpesquisar"
    url_det = HOST + cfg["pagina"] + "?" + PORTLET % "%2FobterMateria"
    for u in (url_list, url_det):
        if not permitido(rp, u):
            print("[%s] robots.txt proíbe %s" % (nome, u))
            return dict(erro="robots")
    regs = listar(cli, cfg)
    print("[%s] %d registros na lista" % (nome, len(regs)), flush=True)
    idx_path = os.path.join(pasta, "_indice.json")
    indice = {}
    if os.path.exists(idx_path):
        with open(idx_path, encoding="utf-8") as f:
            indice = json.load(f)
    # arquivo -> id do documento que o ocupa (numeração pode repetir: súmulas reveiculadas/republicadas).
    # A lista vem ordenada da publicação mais recente para a mais antiga: a mais recente fica com o
    # nome simples; as demais recebem o sufixo -<id>. O índice preserva a atribuição entre execuções.
    dono = {a["arquivo"]: rid_ for rid_, a in indice.items()}
    cont = dict(novo=0, atualizado=0, igual=0, pulado=0, falha=0)
    feitos = 0
    for r in regs:
        if maximo and feitos >= maximo:
            break
        rid = str(r["id"])
        ant = indice.get(rid)
        if ant and ant.get("edicao") == r.get("dataUltimaEdicao") and os.path.exists(os.path.join(pasta, ant["arquivo"])):
            cont["pulado"] += 1
            feitos += 1
            continue
        try:
            for tentativa in range(3):  # o portal às vezes devolve status 500 no JSON; repete com pausa
                _, corpo = cli.pedir(url_det, {"detalheID": rid},
                                     {"X-Requested-With": "XMLHttpRequest", "Accept": "application/json",
                                      "Referer": HOST + cfg["pagina"]})
                d = json.loads(corpo.decode("utf-8"))
                out = d.get("output") or {}
                if d.get("status") == 200 and out.get("texto"):
                    break
                time.sleep(3 * (tentativa + 1))
            else:
                raise ValueError("resposta sem texto (status %s)" % d.get("status"))
        except Bloqueio:
            raise
        except Exception as e:  # falha registrada, nunca silenciosa
            cont["falha"] += 1
            registrar_falha(saida, conjunto=nome, id=rid, descricao=r.get("descricao"), erro=repr(e))
            continue
        numero = parse_numero(r)
        orgao_nome = cfg["orgao_fixo"] or titulo_caixa(out.get("orgao") or "")
        nome_arq = "%s-%s" % (cfg["prefixo"], slug(numero) or rid)
        if nome == "enunciados":  # numeração repete entre órgãos
            nome_arq += "-" + (slug(orgao_nome) or "sem-orgao")
        arquivo = nome_arq + ".md"
        if dono.get(arquivo, rid) != rid:  # nome já ocupado por outro documento
            arquivo = "%s-%s.md" % (nome_arq, rid)
        dono[arquivo] = rid
        titulo = re.sub(r"\s+", " ", (r.get("descricao") or "").strip()).rstrip(" .")
        data_pub = ""
        if r.get("dataPublicacao"):
            data_pub = dt.datetime.fromtimestamp(r["dataPublicacao"] / 1000, TZ).date().isoformat()
        sit = r.get("situacao")
        corpo_md = corpo_detalhe(out["texto"])
        marca = re.compile(r"^\W*(cancelad[oa]|revogad[oa]|sem efeito)\W*$", re.I)  # texto/assunto só "CANCELADO"
        revogada = (sit in SIT_REVOGADA) or bool(re.search(r"revogad|cancelad|sem efeito", titulo, re.I)) \
            or bool(marca.match((r.get("assunto") or "").strip())) \
            or any(marca.match(p) for p in corpo_md.split("\n\n"))
        dje = ("DJe nº %s" % r["numeroDiario"]) if r.get("numeroDiario") else "sem número de DJe"
        meta = [("titulo", q(titulo)), ("tribunal", q("TJPR")), ("tipo", q(cfg["tipo"])), ("numero", q(numero)),
                ("orgao", q(orgao_nome))]
        if data_pub:
            meta.append(("data", data_pub))
        meta.append(("revogada", "true" if revogada else "false"))
        if sit and sit != "-1":
            meta.append(("situacao", q(sit)))
        if (r.get("assunto") or "").strip():
            meta.append(("assunto", q(re.sub(r"\s+", " ", r["assunto"]).strip())))
        meta += [("versao_texto", q("texto publicado no %s%s; obtido do portal do TJPR em %s" %
                                    (dje, (" de " + data_pub) if data_pub else "", HOJE))),
                 ("fonte", q("%s%s/-/atos/documento/%s" % (HOST, cfg["pagina"], rid))),
                 ("baixado_em", HOJE)]
        conteudo = montar(meta, titulo, corpo_md)
        st = gravar(os.path.join(pasta, arquivo), conteudo)
        cont[st] += 1
        feitos += 1
        indice[rid] = dict(arquivo=arquivo, edicao=r.get("dataUltimaEdicao"))
        if feitos % 20 == 0:
            os.makedirs(pasta, exist_ok=True)
            with open(idx_path, "w", encoding="utf-8", newline="\n") as f:
                json.dump(indice, f, ensure_ascii=False, indent=0)
            print("[%s] %d processados..." % (nome, feitos), flush=True)
    os.makedirs(pasta, exist_ok=True)
    with open(idx_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(indice, f, ensure_ascii=False, indent=0)
    cont["lista"] = len(regs)
    return cont


# ---------------------------------------------------------------- Turmas Recursais (artigo estático)
RE_NUM = r"^enunciado\s*n?\.?\s*[º°o]?\.?\s*(\d+(?:\.\d+)?)\s*[\.\-–:—]*\s*"
RE_ENUN = re.compile(RE_NUM + r"(.*)$", re.I | re.S)
RE_GRUPO = re.compile(r"^\d+\s*-\s*[A-ZÀ-Ú][A-ZÀ-Ú \-–,/]+$")


def orgao_de_cabecalho(h):
    h = re.sub(r"\s*[–-]\s*SEI\s*n.*$", "", h, flags=re.I).strip()
    h = re.sub(r"^ENUNCIADOS?\s+(DA|DO|DAS|DOS)?\s*", "", h, flags=re.I).strip()
    return titulo_caixa(h)


def slug_orgao_tr(o):
    if "uniformiza" in o.lower():
        return "turma-uniformizacao"
    return slug(o)


def coletar_turmas(cli, rp, saida, maximo):
    pagina = HOST + "/enunciados-turmas-recursais"
    if not permitido(rp, pagina):
        print("[turmas] robots.txt proíbe", pagina)
        return dict(erro="robots")
    _, corpo = cli.pedir(pagina)
    h = corpo.decode("utf-8", "replace")
    i = h.find('<div class="journal-content-article')
    if i < 0:
        registrar_falha(saida, conjunto="turmas", erro="artigo journal-content-article não encontrado")
        return dict(falha=1)
    fim = h.find("</footer>", i)
    art = h[i:fim if fim > 0 else len(h)]
    ps = [html_para_linhas(p) for p in re.findall(r"<p\b[^>]*>(.*?)</p>", art, re.S)]
    paras = [re.sub(r"\s+", " ", " ".join(x)).strip() for x in ps if x]
    sei_geral, sei_secao, orgao, grupo, itens = "", "", "", "", []
    for t in paras:
        if re.match(r"^SEI\s*n", t, re.I):
            sei_geral = t  # referência SEI do artigo (linha solta no topo)
            continue
        cab = re.sub(r"\s*[–-]\s*SEI\s*n.*$", "", t, flags=re.I)
        if re.match(r"^ENUNCIADOS\b", cab) and cab.upper() == cab:
            orgao, grupo = orgao_de_cabecalho(t), ""
            msei = re.search(r"SEI\s*n.*$", t, re.I)
            sei_secao = msei.group(0) if msei else ""  # SEI próprio da seção (ex.: 4ª Turma Recursal)
            continue
        m = RE_ENUN.match(t)
        if m and orgao:
            itens.append(dict(orgao=orgao, grupo=grupo, numero=m.group(1), texto=[t],
                              sei=sei_secao or sei_geral))
            continue
        if RE_GRUPO.match(t):
            grupo = t
            continue
        if itens and orgao and t:
            itens[-1]["texto"].append(t)  # continuação (ex.: alíneas b), c))
    pasta = os.path.join(saida, "turmas-recursais")
    vistos, cont = {}, dict(novo=0, atualizado=0, igual=0, falha=0)
    for n, it in enumerate(itens):
        if maximo and n >= maximo:
            break
        base = "enunciado-%s-%s" % (slug(it["numero"]), slug_orgao_tr(it["orgao"]))
        vistos[base] = vistos.get(base, 0) + 1
        if vistos[base] > 1:
            base += "-%d" % vistos[base]
        titulo = "Enunciado nº %s - %s" % (it["numero"], it["orgao"])
        meta = [("titulo", q(titulo)), ("tribunal", q("TJPR")), ("tipo", q("Enunciado")),
                ("numero", q(it["numero"])), ("orgao", q(it["orgao"]))]
        if it["grupo"]:
            meta.append(("materia", q(titulo_caixa(it["grupo"].split("-", 1)[1].strip()))))
        meta += [("revogada", "false"),
                 ("versao_texto", q("página oficial 'Enunciados das Turmas Recursais' (web content 1861735)%s, obtida em %s"
                                    % ((", " + it["sei"]) if it["sei"] else "", HOJE))),
                 ("fonte", q(pagina)), ("baixado_em", HOJE)]
        corpo_md = "\n\n".join(it["texto"])
        corpo_md = re.sub(RE_NUM, "", corpo_md, count=1, flags=re.I)
        cont[gravar(os.path.join(pasta, base + ".md"), montar(meta, titulo, corpo_md))] += 1
    cont["lista"] = len(itens)
    return cont


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--conjunto", choices=["sumulas", "turmas", "enunciados", "todos"], default="todos")
    ap.add_argument("--saida", default=SAIDA_PADRAO)
    ap.add_argument("--max", type=int, default=0, help="máximo de documentos por conjunto (0 = todos)")
    a = ap.parse_args()
    cli = Cliente()
    rp = carregar_robots(cli)
    print("robots.txt:", "ausente (4xx)" if rp is None else "lido")
    alvo = ["turmas", "sumulas", "enunciados"] if a.conjunto == "todos" else [a.conjunto]
    res = {}
    try:
        for c in alvo:
            res[c] = coletar_turmas(cli, rp, a.saida, a.max) if c == "turmas" else coletar_portlet(cli, rp, c, a.saida, a.max)
            print("[%s] resultado:" % c, res[c], flush=True)
    except Bloqueio as e:
        print("BLOQUEIO detectado, coleta interrompida (nada foi contornado):", e)
        registrar_falha(a.saida, conjunto="*", erro="bloqueio: %s" % e)
        return 2
    print("requisições feitas:", cli.total)
    return 0


if __name__ == "__main__":
    sys.exit(main())
