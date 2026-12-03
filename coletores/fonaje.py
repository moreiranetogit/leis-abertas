#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Coletor FONAJE: enunciados do Forum Nacional de Juizados Especiais (site da AMB).

Uso:  python -I fonaje.py [--saida DIR] [--sem-cnj] [--salvar-html DIR]

Fontes (HTML renderizado no servidor, WordPress; verificado em 2026-10-27):
  https://fonaje.amb.com.br/enunciados                       (civeis)
  https://fonaje.amb.com.br/enunciados-criminais             (criminais)
  https://fonaje.amb.com.br/enunciados-da-fazenda-publica    (Fazenda Publica)
Cada enunciado e um <p> "ENUNCIADO N - texto (encontro)". Revogados ficam riscados (<s>/<del>) com
anotacao; cancelados/substituidos aparecem como "Cancelado..." / "Substituido pelo Enunciado X".
"Redacao anterior revogada: ..." (paragrafo seguinte) e guardada no corpo como historico.

Conferencia (opcional, --sem-cnj desliga): 3 paginas equivalentes do CNJ; so compara numeracao
(grava _conferencia_cnj.json na pasta fonaje). Divergencia nao altera o acervo.

Regras: robots.txt verificado antes de cada host; 1 requisicao por ~1,2 s; User-Agent identificado;
HTTP 401/403/429/451 interrompem a execucao (nunca contorna). Idempotente (nao reescreve arquivo igual;
preserva baixado_em quando o conteudo nao muda). Falhas em _falhas.jsonl. So biblioteca padrao.
"""
import argparse
import datetime as dt
import html
import json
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

UA = "leis-abertas/0.1 (coletor de legislacao; projeto aberto)"
SAIDA_PADRAO = str(Path(__file__).resolve().parents[2] / "leis-abertas-acervo" / "jurisprudencia" / "fonaje")
INTERVALO = 1.2
TZ = dt.timezone(dt.timedelta(hours=-3))
HOJE = dt.datetime.now(TZ).date().isoformat()

FONTES = [
    # (pasta, materia, url AMB, url CNJ)
    ("civeis", "Cível", "https://fonaje.amb.com.br/enunciados",
     "https://www.cnj.jus.br/programas-e-acoes/juizados-especiais/enunciados-fonaje/enunciados-civeis/"),
    ("criminais", "Criminal", "https://fonaje.amb.com.br/enunciados-criminais",
     "https://www.cnj.jus.br/programas-e-acoes/juizados-especiais/enunciados-fonaje/enunciados-criminais/"),
    ("fazenda-publica", "Fazenda Pública", "https://fonaje.amb.com.br/enunciados-da-fazenda-publica",
     "https://www.cnj.jus.br/programas-e-acoes/juizados-especiais/enunciados-fonaje/enunciados-da-fazenda-publica/"),
]


class Bloqueio(Exception):
    """Servidor recusou (401/403/429/451) ou robots proibe: parar, nunca contornar."""


class Cliente:
    def __init__(self):
        self.ultimo = 0.0
        self.total = 0
        self.robots = {}

    def get(self, url):
        for tentativa in range(1, 4):
            espera = INTERVALO - (time.monotonic() - self.ultimo)
            if espera > 0:
                time.sleep(espera)
            self.ultimo = time.monotonic()
            self.total += 1
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "pt-BR,pt;q=0.9"})
            try:
                with urllib.request.urlopen(req, timeout=40) as r:
                    return r.status, r.geturl(), r.read()
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 429, 451):
                    raise Bloqueio("HTTP %d em %s" % (e.code, url))
                if e.code == 404 and url.endswith("/robots.txt"):
                    return 404, url, b""
                if e.code >= 500 and tentativa < 3:
                    time.sleep(3 * tentativa)
                    continue
                raise
            except (urllib.error.URLError, TimeoutError, OSError):
                if tentativa == 3:
                    raise
                time.sleep(3 * tentativa)

    def permitido(self, url):
        p = urllib.parse.urlsplit(url)
        host = "%s://%s" % (p.scheme, p.netloc)
        if host not in self.robots:
            st, _, corpo = self.get(host + "/robots.txt")
            rp = urllib.robotparser.RobotFileParser()
            if st == 200:
                rp.parse(corpo.decode("utf-8", "replace").splitlines())
            elif st == 404:
                rp.parse([])  # sem regras
            else:
                raise Bloqueio("robots.txt indisponivel em %s (HTTP %s)" % (host, st))
            self.robots[host] = rp
        return self.robots[host].can_fetch(UA, url)

    def pagina(self, url):
        if not self.permitido(url):
            raise Bloqueio("robots.txt proibe %s" % url)
        st, final, corpo = self.get(url)
        if st != 200:
            raise Bloqueio("HTTP %s em %s" % (st, url))
        return final, corpo.decode("utf-8", "replace")


# ---------------------------------------------------------------- parsing

def limpar(t):
    t = html.unescape(t).replace("\xa0", " ").replace("\u200b", "").replace("\ufeff", "")
    return re.sub(r"\s+", " ", t).strip()


def paragrafos(pagina):
    """Lista de (texto, riscado_total) dos <p> do conteudo principal."""
    i = pagina.find('<div class="the_content_wrapper')
    if i < 0:
        i = pagina.find("<main")
    j = pagina.find("</main>", i)
    seg = pagina[i:j if j > 0 else len(pagina)]
    saida = []
    for m in re.finditer(r"<p[^>]*>(.*?)</p>", seg, re.S):
        bruto = m.group(1)
        sem_br = re.sub(r"<br\s*/?>", " ", bruto)
        texto = limpar(re.sub(r"<(?!/?(?:s|del|strike)\b)[^>]+>", "", sem_br))
        # riscado: tudo o que ha antes de uma eventual anotacao esta entre <s>/<del>
        riscado = bool(re.search(r"<(s|del|strike)\b", bruto))
        texto = limpar(re.sub(r"</?(?:s|del|strike)\b[^>]*>", "", texto))
        # alguns <p> juntam dois enunciados (ex.: criminais 107 e 108)
        for parte in re.split(r"(?<=\S)(?=ENUNCIADO\s+\d+\s*[–—-])", texto):
            parte = parte.strip()
            if parte:
                saida.append((parte, riscado))
    return saida


RE_ENUNC = re.compile(r"^ENUNCIADO\s+0*(\d+)\s*(\([^)]*\))?\s*[–—-]?\s*(.*)$", re.I | re.S)
RE_ANT = re.compile(r"^Reda[cç][aã]o anterior(?: revogada)?\s*:\s*(.*)$", re.I)
ROMANO = r"[IVXLC]+"
RE_ENC = re.compile(
    r"(?:(?:" + ROMANO + r"|\d+)\s*[.ºo°]*\s*(?:Encontro|FONAJE)|Encontro)"
    r"\s*[–—-]?\s*[A-ZÁÉÍÓÚÂÊÔÃÕÇ][\wÀ-ÿ'’ .]*?\s*[-–/ ]\s*[A-Z]{2}(?![A-Za-z])")


def encontros(texto):
    """Candidatos a encontro no texto, normalizados."""
    res = []
    for m in RE_ENC.finditer(texto):
        s = re.sub(r"\s+", " ", m.group(0)).strip()
        s = re.sub(r"^(\d+)\s*[.ºo°]+\s*", r"\1º ", s)
        s = re.sub(r"\s*[–—]\s*", " – ", s)
        s = re.sub(r"(Encontro|FONAJE)\s+(?=[A-ZÁÉÍÓÚ])", r"\1 – ", s) if "–" not in s else s
        s = s.replace("ACE", "AC") if s.endswith("ACE") else s
        res.append(s)
    return res


def classificar(texto, riscado):
    """Devolve (situacao, revogada, texto_corpo)."""
    t = texto
    m = re.match(r"^(Cancelad[oa]|Substitu[ií]d[oa]|Revogad[oa])\b(.*)$", t, re.I)
    if m:
        palavra = m.group(1).lower()
        if palavra.startswith("cancel"):
            sit = "cancelado"
        elif palavra.startswith("subst"):
            sit = "substituído"
        else:
            sit = "revogado"
        return sit, True, t
    if re.search(r"\[\s*REVOGAD[OA]\b|(?:^|[\s.)])Revogad[oa]\s*\(|\bCancelad[oa]\b\s*(?:à|por)\s", t, re.I) or riscado:
        if re.search(r"Cancelad[oa]", t, re.I) and not re.search(r"Revogad[oa]", t, re.I):
            return "cancelado", True, t
        return "revogado", True, t
    return "vigente", False, t


def anotacao_situacao(texto):
    """Anotacao de situacao (do primeiro marcador ate o fim do texto), normalizada para o campo situacao."""
    m = re.search(r"\[\s*REVOGAD[OA]|Revogad[oa]\s*\(|Cancelad[oa]|Substitu[ií]d[oa]", texto, re.I)
    if not m:
        return ""
    a = texto[m.start():].strip().strip("[]").strip()
    a = re.sub(r"\s*/\s*", "/", a)
    a = re.sub(r"/ACE", "/AC", a)  # erro de digitacao da fonte (Rio Branco/ACE)
    a = re.sub(r"\s+", " ", a).rstrip(".")
    pal = re.match(r"(Cancelad[oa]|Substitu[ií]d[oa]|Revogad[oa])[ ,]*(.*)$", a, re.I)
    if not pal:
        return a
    resto = pal.group(2).strip()
    if resto and "(" not in resto and not re.match(r"pel[oa]", resto, re.I):
        resto = "(" + resto + ")"
    return (pal.group(1).lower() + (" " + resto if resto else "")).strip()


def interpretar(pagina):
    """Lista de dicts: numero, texto, riscado, anterior(lista)."""
    itens = []
    for texto, riscado in paragrafos(pagina):
        m = RE_ENUNC.match(texto)
        if m:
            corpo = m.group(3).strip()
            pref = (m.group(2) or "").strip()
            itens.append({"numero": int(m.group(1)), "texto": corpo, "prefixo": pref,
                          "riscado": riscado, "anterior": []})
            continue
        a = RE_ANT.match(texto)
        if a and itens:
            itens[-1]["anterior"].append(a.group(1).strip())
            continue
        # texto solto: continuacao do ultimo enunciado (nao observado em 2026-10); registra como falha
        itens.append({"_solto": texto})
    return itens


def montar(item, materia, pasta, url, hoje):
    num = item["numero"]
    sit_cls, revogada, texto = classificar(item["texto"], item["riscado"])
    cand = encontros(texto)
    if sit_cls != "vigente":
        situacao = anotacao_situacao(texto) or sit_cls
        encontro = cand[0] if cand else ""
    else:
        situacao = "vigente"
        encontro = cand[-1] if cand else ""
    if item["prefixo"]:
        texto = item["prefixo"] + " " + texto
    return {"numero": num, "materia": materia, "pasta": pasta, "texto": texto, "situacao": situacao,
            "revogada": revogada, "encontro": encontro, "anterior": item["anterior"],
            "fonte": url, "riscado": item["riscado"], "sit_cls": sit_cls}


# ---------------------------------------------------------------- saida

def yq(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def corpo_md(e):
    titulo = "Enunciado %d do FONAJE (%s)" % (e["numero"], e["materia"])
    linhas = ["# " + titulo, ""]
    if e["sit_cls"] == "vigente":
        linhas.append(e["texto"])
    else:
        linhas.append("**Situação: %s.**" % e["situacao"])
        linhas += ["", "Texto conforme a página oficial:", "", e["texto"]]
    if e["anterior"]:
        linhas += ["", "## Redação anterior (revogada)", ""]
        linhas += ["- " + a for a in e["anterior"]]
    return titulo, "\n".join(linhas) + "\n"


def arquivo_md(e, hoje, baixado_em):
    titulo, corpo = corpo_md(e)
    fm = ["---",
          "titulo: " + yq(titulo),
          'tribunal: "FONAJE"',
          'tipo: "Enunciado"',
          "numero: %d" % e["numero"],
          'orgao: "Fórum Nacional de Juizados Especiais"',
          "materia: " + yq(e["materia"]),
          "encontro: " + yq(e["encontro"]),
          "revogada: " + ("true" if e["revogada"] else "false"),
          "situacao: " + yq(e["situacao"]),
          "versao_texto: " + yq("enunciados consolidados publicados pela AMB, consultados em " + hoje),
          "fonte: " + yq(e["fonte"]),
          "baixado_em: " + baixado_em,
          "---", ""]
    return "\n".join(fm) + corpo


def sem_datas(s):
    s = re.sub(r"^baixado_em: .*$", "baixado_em: X", s, flags=re.M)
    return re.sub(r"consultados em \d{4}-\d{2}-\d{2}", "consultados em X", s)


def gravar(caminho, e):
    novo = arquivo_md(e, HOJE, HOJE)
    if os.path.exists(caminho):
        with open(caminho, encoding="utf-8") as f:
            velho = f.read()
        if sem_datas(velho) == sem_datas(novo):
            return "inalterado"
        res = "atualizado"
    else:
        res = "novo"
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding="utf-8", newline="\n") as f:
        f.write(novo)
    return res


def nome(n, usados):
    base = "enunciado-%d" % n
    c = usados.get(n, 0)
    usados[n] = c + 1
    if c == 0:
        return base + ".md"
    return "%s-%s.md" % (base, chr(ord("a") + c))


def conferir_cnj(cli, saida, resultado):
    conf = {}
    for pasta, materia, _, url in FONTES:
        try:
            final, pag = cli.pagina(url)
        except Bloqueio:
            raise
        except Exception as ex:
            conf[pasta] = {"erro": str(ex)}
            continue
        # CNJ mistura <p>, <div> e <b>: usa o texto corrido do <main> sem tags
        i = max(pag.find("<main"), 0)
        plano = limpar(re.sub(r"<[^>]+>", " ", pag[i:]))
        nums = sorted({int(n) for n in re.findall(r"ENUNCIADO\s+0*(\d+)", plano)})
        amb = resultado.get(pasta, [])
        conf[pasta] = {"url": final, "maximo_cnj": max(nums) if nums else None, "total_cnj": len(nums),
                       "maximo_amb": max(amb) if amb else None, "total_amb": len(amb),
                       "so_na_amb": sorted(set(amb) - set(nums)), "so_no_cnj": sorted(set(nums) - set(amb)),
                       "conferido_em": HOJE}
    with open(os.path.join(saida, "_conferencia_cnj.json"), "w", encoding="utf-8") as f:
        json.dump(conf, f, ensure_ascii=False, indent=2)
    return conf


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--saida", default=SAIDA_PADRAO)
    ap.add_argument("--sem-cnj", action="store_true")
    ap.add_argument("--salvar-html")
    a = ap.parse_args()
    os.makedirs(a.saida, exist_ok=True)
    falhas_path = os.path.join(a.saida, "_falhas.jsonl")
    falhas = []
    cli = Cliente()
    contagem = {}
    resultado = {}
    try:
        for pasta, materia, url, _ in FONTES:
            final, pag = cli.pagina(url)
            if a.salvar_html:
                os.makedirs(a.salvar_html, exist_ok=True)
                with open(os.path.join(a.salvar_html, pasta + ".html"), "w", encoding="utf-8") as f:
                    f.write(pag)
            usados = {}
            c = {"novo": 0, "atualizado": 0, "inalterado": 0, "revogados": 0}
            nums = []
            for item in interpretar(pag):
                if "_solto" in item:
                    falhas.append({"pasta": pasta, "url": final, "erro": "paragrafo fora do padrao",
                                   "texto": item["_solto"][:300]})
                    continue
                e = montar(item, materia, pasta, final, HOJE)
                nums.append(e["numero"])
                try:
                    r = gravar(os.path.join(a.saida, pasta, nome(e["numero"], usados)), e)
                    c[r] += 1
                    c["revogados"] += 1 if e["revogada"] else 0
                except Exception as ex:
                    falhas.append({"pasta": pasta, "numero": e["numero"], "url": final, "erro": repr(ex)})
            repetidos = sorted(n for n, v in usados.items() if v > 1)
            c["maximo"] = max(nums) if nums else None
            c["total"] = len(nums)
            c["numeros_repetidos"] = repetidos
            c["lacunas"] = sorted(set(range(1, (max(nums) if nums else 0) + 1)) - set(nums))
            contagem[pasta] = c
            resultado[pasta] = nums
        if not a.sem_cnj:
            conf = conferir_cnj(cli, a.saida, resultado)
            print("CNJ:", json.dumps(conf, ensure_ascii=False))
    except Bloqueio as b:
        falhas.append({"erro": "bloqueio: %s" % b, "quando": HOJE})
        print("PARADO:", b, file=sys.stderr)
    # _falhas.jsonl reflete so a ultima execucao
    with open(falhas_path, "w", encoding="utf-8", newline="\n") as f:
        for x in falhas:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    print(json.dumps(contagem, ensure_ascii=False, indent=1))
    print("requisicoes:", cli.total, "falhas:", len(falhas))
    return 1 if any("bloqueio" in x.get("erro", "") for x in falhas) else 0


if __name__ == "__main__":
    sys.exit(main())
