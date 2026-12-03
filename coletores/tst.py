#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Coletor TST: Súmulas, OJs e Precedentes Normativos a partir do livro oficial em PDF.

Uso:  python -I tst.py [--baixar] [--pdf ARQ] [--saida DIR] [--fonte DIR]

Fonte: https://www.tst.jus.br/documents/d/guest/livrointernet-12-pdf (edição 2025, até a Res. 225/2025).
NUNCA acessa jurisprudencia.tst.jus.br (robots.txt: Disallow: /). O download recusa qualquer
redirecionamento para host diferente de www.tst.jus.br e confere o robots.txt de www.tst.jus.br.

Fluxo:
  1. Baixa o PDF só se não existir em <fonte>/livro.pdf (ou com --baixar); guarda livro.meta.json
     (data do download, sha256), de modo que reexecuções gerem arquivos idênticos (idempotente).
  2. Extrai o texto por página: `pdftotext -raw` (poppler) se existir; senão `pypdf` (a extração
     pypdf insere espaços espúrios dentro de palavras; preferir pdftotext).
  3. Cada página tem cabeçalho "<título> / <código A-1..G-n> / <rótulo>": o código indica a seção
     (A súmulas, B Pleno/OE, C SDI-1, D SDI-1 Transitória, E SDI-2, F SDC, G PNs). O cabeçalho é removido.
  4. Verbetes começam em linhas "SUM-n", "OJ-SDI1-n", "OJ-SDI1T-n", "OJ-SDI2-n", "OJ-SDC-n",
     "OJ-TP/OE-n", "PN-n" (numeração estritamente crescente por seção). O cabeçalho do verbete
     (assunto + situação + resolução) é delimitado por parênteses balanceados e pela data final;
     o texto vai até "Histórico:"; o histórico (redações anteriores) vai até o verbete seguinte.
Falhas (verbetes ausentes na sequência, sem texto, cabeçalho suspeito) vão para _falhas.jsonl.
Só biblioteca padrão (+ pypdf apenas no fallback).
"""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser

UA = "leis-abertas/0.1 (coletor de legislacao; projeto aberto)"
HOST = "www.tst.jus.br"
URL_PDF = "https://www.tst.jus.br/documents/d/guest/livrointernet-12-pdf"
FONTE_PADRAO = str(Path(__file__).resolve().parents[2] / "leis-abertas-acervo" / "_fonte" / "TST")
SAIDA_PADRAO = str(Path(__file__).resolve().parents[2] / "leis-abertas-acervo" / "jurisprudencia" / "tst")
VERSAO = "livro oficial de súmulas, OJs e PNs do TST, edição 2025"
TZ = dt.timezone(dt.timedelta(hours=-3))
HOJE = dt.datetime.now(TZ).date().isoformat()

# código da seção (letra do cabeçalho de página) -> configuração
SECOES = {
    "A": dict(pref="SUM", dir="sumulas", arq="sumula", tipo="Súmula", orgao="Tribunal Superior do Trabalho",
              titulo="Súmula nº {n} do TST", esperado=463),
    "B": dict(pref="OJ-TP/OE", dir="oj-pleno", arq="oj", tipo="Orientação Jurisprudencial",
              orgao="Tribunal Pleno/Órgão Especial", titulo="OJ nº {n} do Tribunal Pleno/Órgão Especial do TST",
              esperado=None),
    "C": dict(pref="OJ-SDI1", dir="oj-sdi1", arq="oj", tipo="Orientação Jurisprudencial", orgao="SDI-1",
              titulo="OJ nº {n} da SDI-1 do TST", esperado=421),
    "D": dict(pref="OJ-SDI1T", dir="oj-sdi1-transitoria", arq="oj", tipo="Orientação Jurisprudencial",
              orgao="SDI-1 Transitória", titulo="OJ nº {n} da SDI-1 Transitória do TST", esperado=79),
    "E": dict(pref="OJ-SDI2", dir="oj-sdi2", arq="oj", tipo="Orientação Jurisprudencial", orgao="SDI-2",
              titulo="OJ nº {n} da SDI-2 do TST", esperado=158),
    "F": dict(pref="OJ-SDC", dir="oj-sdc", arq="oj", tipo="Orientação Jurisprudencial", orgao="SDC",
              titulo="OJ nº {n} da SDC do TST", esperado=38),
    "G": dict(pref="PN", dir="precedentes-normativos", arq="pn", tipo="Precedente Normativo", orgao="SDC",
              titulo="Precedente Normativo nº {n} do TST", esperado=120),
}
PREF2SEC = {c["pref"]: k for k, c in SECOES.items()}
RE_INICIO = re.compile(r"^(SUM|OJ-SDI1T|OJ-SDI1|OJ-SDI2|OJ-SDC|OJ-TP/OE|PN)-(\d+)(?!\d)\s*")
RE_CODIGO_PAG = re.compile(r"^([A-H])-(\d+)$")
ROTULOS = {"SÚMULAS", "TRIBUNAL PLENO /", "TRIBUNAL PLENO", "ÓRGÃO ESPECIAL", "SBDI - I", "SBDI – I", "SBDI - II",
           "SBDI – II", "SBDI-I", "SBDI-II", "Transitória", "SDC", "PRECEDENTES", "NORMATIVOS", "SBDI"}
# palavras que não devem ser coladas na hifenização de fim de linha ("atividade-\nmeio")
PREFIXOS_HIFEN = {"ex", "pré", "pós", "vice", "atividade", "sócio", "bem", "mal"}
VOCAB = set()  # palavras (minúsculas) vistas inteiras no livro; usado para decidir hífens de fim de linha


class Bloqueio(Exception):
    pass


# ----------------------------------------------------------------------------- download
class SoMesmoHost(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlparse(newurl).hostname != HOST:
            raise Bloqueio(f"redirecionamento para outro host recusado: {newurl}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def baixar_pdf(destino, meta_path):
    opener = urllib.request.build_opener(SoMesmoHost)
    opener.addheaders = [("User-Agent", UA)]
    rp = urllib.robotparser.RobotFileParser()
    req = urllib.request.Request(f"https://{HOST}/robots.txt", headers={"User-Agent": UA})
    with opener.open(req, timeout=60) as r:
        rp.parse(r.read().decode("utf-8", "replace").splitlines())
    if not rp.can_fetch(UA, URL_PDF):
        raise Bloqueio("robots.txt de www.tst.jus.br não permite o PDF")
    time.sleep(1.1)
    req = urllib.request.Request(URL_PDF, headers={"User-Agent": UA})
    with opener.open(req, timeout=180) as r:
        dados = r.read()
        final = r.geturl()
    if urllib.parse.urlparse(final).hostname != HOST or not dados.startswith(b"%PDF"):
        raise Bloqueio(f"resposta inesperada de {final}")
    tmp = destino + ".part"
    with open(tmp, "wb") as f:
        f.write(dados)
    os.replace(tmp, destino)
    meta = {"url": URL_PDF, "baixado_em": HOJE, "bytes": len(dados),
            "sha256": hashlib.sha256(dados).hexdigest()}
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    return meta


# ----------------------------------------------------------------------------- texto
def paginas_do_pdf(pdf):
    exe = shutil.which("pdftotext")
    if exe:
        out = subprocess.run([exe, "-raw", "-enc", "UTF-8", pdf, "-"], capture_output=True, check=True).stdout
        pags = out.decode("utf-8", "replace").split("\f")
        if pags and not pags[-1].strip():
            pags.pop()
        return pags
    import pypdf
    r = pypdf.PdfReader(pdf)
    return [p.extract_text() or "" for p in r.pages]


def linhas_por_secao(paginas):
    """Remove cabeçalhos de página e devolve {letra: [linhas]} na ordem do livro."""
    secoes = {}
    for pag in paginas:
        ls = [l.rstrip().replace("\u00a0", " ") for l in pag.replace("\r", "").split("\n")]
        pos = None
        for i, l in enumerate(ls[:6]):
            if RE_CODIGO_PAG.match(l.strip()):
                pos = i
                break
        if pos is None:
            continue  # capa, separadores, índices
        letra = RE_CODIGO_PAG.match(ls[pos].strip()).group(1)
        if letra not in SECOES:
            continue  # H = índice remissivo
        resto = ls[pos + 1:]
        while resto and (resto[0].strip() in ROTULOS or not resto[0].strip()):
            resto.pop(0)
        secoes.setdefault(letra, []).extend(resto)
    return secoes


def juntar(linhas):
    """Junta linhas de um mesmo parágrafo, desfazendo hifenização de fim de linha."""
    out = ""
    for l in linhas:
        l = l.strip()
        if not l:
            continue
        if not out:
            out = l
        elif re.search(r"[A-Za-zÀ-ÿ]-$", out) and re.match(r"\d", l):
            out += l
        elif re.search(r"[A-Za-zÀ-ÿ]-$", out) and re.match(r"[A-Za-zÀ-ÿ]", l):
            ant = re.search(r"([A-Za-zÀ-ÿ]+)-$", out).group(1)
            dep = re.match(r"[A-Za-zÀ-ÿ]+", l).group(0)
            if (ant + "-" + dep).lower() in VOCAB:
                out += l            # hífen legítimo (ex.: atividade-meio), atestado em outro ponto do livro
            elif (ant + dep).lower() in VOCAB:
                out = out[:-1] + l  # quebra silábica
            elif l[0].islower() and ant.lower() not in PREFIXOS_HIFEN:
                out = out[:-1] + l
            else:
                out += l
        else:
            out += " " + l
    return re.sub(r"[ \t]+", " ", out).strip()


RE_ITEM = re.compile(r"^(?:[IVX]{1,5}\s*[-–—.)]|[a-z]\)|\d{1,2}\s*[-–—)]|§)")


RE_ROMANO = re.compile(r"^(?:I{1,3}|IV|VI{0,3}|IX|X{1,2}I{0,3})\s*[-–—]\s+\S")
RE_HIST = re.compile(r"^(?:Reda[çc][ãa]o original|Nova reda[çc][ãa]o|Reda[çc][ãa]o alterada|S[úu]mula (?:alterada|mantida|cancelada|revisada|convertida)|"
                     r"Inserid[oa]|Alterad[oa]|Cancelad[oa]|T[ií]tulo|Item|Itens|Convertid[oa]|Revis[ãa]o|Republicad|Res\.)")


RE_IRR = re.compile(r"^(?:IRR|IncJulg[A-Za-z]*|RRAg)-?[\w-]*\s")


def paragrafos(linhas, historico=False):
    """Agrupa linhas em parágrafos (itens 'I -', 'II -', 'a)' iniciam novo parágrafo)."""
    grupos, atual = [], []
    for l in linhas:
        s = l.strip()
        if not s:
            continue
        if atual and ((RE_ITEM.match(s) and re.search(r"[.;:!?)”\"]$", atual[-1].strip()))
                      or RE_ROMANO.match(s) or RE_IRR.match(s) or (historico and RE_HIST.match(s))):
            grupos.append(atual)
            atual = []
        atual.append(s)
    if atual:
        grupos.append(atual)
    return [juntar(g) for g in grupos]


# ----------------------------------------------------------------------------- cabeçalho
def _depth(s):
    return s.count("(") - s.count(")")


def _quase_maiuscula(l):
    sem = re.sub(r"\([^)]*\)?", "", l)
    letras = [c for c in sem if c.isalpha() and c not in "ºª"]
    if len(letras) < 3:
        return "(" in l  # ex.: "CF/1988 (ANTERIOR À ... )" -- o conteúdo do parêntese foi descartado acima
    return sum(c.islower() for c in letras) / len(letras) < 0.12


def _termina_data(s):
    return bool(re.search(r"\d{4}\)?\s*[.)]?\s*$", s))


def _incompleto(acc):
    """True se a cauda (depois do último parêntese) cita Res./DJ/DEJT mas ainda não terminou numa data completa."""
    seg = acc[acc.rfind(")") + 1:] if ")" in acc else acc
    if not re.search(r"(?:^\s*|[-–—]\s*)(?:Res|RES|DJ|DEJT|Republicada)\b", seg):
        return bool(re.search(r"[-–—]\s*$", seg))
    ult = list(re.finditer(r"(?:Res|RES|DJ|DEJT|Republicada)", seg))[-1]
    return not re.search(r"\d{1,2}[./]\d{1,2}[./]\d{4}", seg[ult.start():])


RE_DATAS_INI = re.compile(r"^((?:\d{1,2}(?:\.\d{1,2})?(?:,\s*|\s+e\s+))*\d{1,2}\.\d{1,2}\.\d{4})")


def separar_cabecalho(linhas):
    """linhas[0] já sem o código. Devolve (cabecalho, indice_da_primeira_linha_do_corpo)."""
    acc = linhas[0].strip()
    usadas = [acc]
    i = 1
    while i < len(linhas):
        prox = linhas[i].strip()
        if not prox:
            i += 1
            continue
        if re.match(r"^Hist[óo]rico", prox):
            break
        if _depth(acc) > 0 and re.search(r"\d{1,2}\.\d{4}\s*$", acc):
            break  # parêntese não fechado no livro, mas a data final já foi lida
        if _depth(acc) > 0:
            acc = juntar(usadas + [prox]); usadas.append(prox)
            i += 1
            continue
        if _incompleto(acc):
            md = RE_DATAS_INI.match(prox)
            if md:
                # a data final divide a linha com o início do texto: separar
                acc = juntar(usadas + [md.group(1)]); usadas.append(md.group(1))
                resto = prox[md.end():].strip()
                if resto:
                    linhas[i] = resto
                else:
                    i += 1
                continue
            acc = juntar(usadas + [prox]); usadas.append(prox)
            i += 1
            continue
        if re.search(r"(?:DJ|DEJT)\s*$|[-–—]\s*$", acc):
            md = RE_DATAS_INI.match(prox)
            if md and re.search(r"(?:DJ|DEJT)\s*$", acc):
                # a data final divide a linha com o início do texto: separar
                acc = juntar(usadas + [md.group(1)]); usadas.append(md.group(1))
                resto = prox[md.end():].strip()
                if resto:
                    linhas[i] = resto
                else:
                    i += 1
                continue
            acc = juntar(usadas + [prox]); usadas.append(prox)
            i += 1
            continue
        if not RE_STATUS.search(acc):
            if (prox.startswith("(") or RE_STATUS.search(prox) or _quase_maiuscula(prox)
                    or re.search(r"\s[-–—]\s*(?:Res|RES|DJ|DEJT)\b", prox)):
                acc = juntar(usadas + [prox]); usadas.append(prox)
                i += 1
                continue
            break
        cauda = acc[acc.rfind(")") + 1:]
        if re.search(r"[-–—]\s*Entendimento", cauda) and not re.search(r"IRR\s*n?[ºo°.]*\s*\d+\s*\.?\s*$", cauda):
            acc = juntar(usadas + [prox]); usadas.append(prox)
            i += 1
            continue
        if re.search(r"(?:,|\bem|\be)\s*$", cauda) and re.search(r"Res|DJ|DEJT", cauda):
            acc = juntar(usadas + [prox]); usadas.append(prox)
            i += 1
            continue
        if re.search(r"[-–—]\s*(?:Res|RES|DJ|DEJT|RA|DO|Republic)", cauda) or re.search(r"[-–—]\s*$", cauda):
            if not _termina_data(acc) or re.search(r"(?:DJ|DEJT)\s*$", acc):
                acc = juntar(usadas + [prox]); usadas.append(prox)
                i += 1
                continue
        elif cauda.strip() == "" and _quase_maiuscula(prox) and not re.match(r"^[IVX]+\s*[-–]", prox):
            acc = juntar(usadas + [prox]); usadas.append(prox)
            i += 1
            continue
        break
    return acc, i


RE_STATUS = re.compile(r"\((?:[a-zà-ÿ]|DJ|DEJT|INSERID|Res)")
RE_DATA = re.compile(r"(\d{1,2})[./](\d{1,2})[./](\d{4})")


def _iso(m):
    return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"


def analisar_cabecalho(h):
    h = juntar([h])
    m = RE_STATUS.search(h)
    if m:
        assunto, obs = h[:m.start()].strip(), h[m.start():].strip()
    else:
        m2 = re.search(r"\s[-–—]\s*(?:Res\.|DJ|DEJT)", h)
        assunto, obs = (h[:m2.start()].strip(), h[m2.start():].strip(" -–—")) if m2 else (h.strip(), "")
    assunto = assunto.rstrip(" -–—")
    obs_l = obs.lower()
    natureza = None
    mn = re.search(r"\((positivo|negativo)\)", obs_l)
    if mn:
        natureza = mn.group(1)
    situacao, revogada = "vigente", False
    if re.search(r"(?:item|itens|inciso|incisos|parte)[^)]*cancelad", obs_l) and not re.match(r"\(cancelad", obs_l):
        situacao = "parcialmente-cancelada"
    elif re.search(r"cancelad[ao]|cancelamento", obs_l):
        revogada = True
        if re.search(r"convers[ãa]o", obs_l):
            situacao = "convertida"
        elif re.search(r"incorpora[çc][ãa]o", obs_l):
            situacao = "incorporada"
        else:
            situacao = "cancelada"
    elif re.search(r"nova reda[çc][ãa]o|reda[çc][ãa]o alterada|t[ií]tulo alterado|alterad[ao]|inserido dispositivo|inserid[ao]s? (?:item|itens|inciso|par)", obs_l):
        situacao = "alterada"
    res = None
    mr = re.search(r"Res\.?\s*(?:n[ºo.]?\s*)?(\d+/\d{4})", obs, re.I)
    if mr:
        res = mr.group(1)
    data = None
    mm = re.search(r"\b(?:DJ|DEJT|DO-GB|DO)\b", obs)
    if mm:
        md = RE_DATA.search(obs[mm.start():])
    else:
        mi = re.search(r"inserid[ao]s? em|sess[ãa]o de", obs, re.I)
        md = RE_DATA.search(obs[mi.start():]) if mi else RE_DATA.search(obs)
    if md:
        data = _iso(md)
    return dict(assunto=assunto, obs=obs, situacao=situacao, revogada=revogada, resolucao=res, data=data,
                natureza=natureza)


# ----------------------------------------------------------------------------- verbetes
def extrair_verbetes(linhas, letra, falhas):
    cfg = SECOES[letra]
    marcas, ultimo = [], 0
    for i, l in enumerate(linhas):
        m = RE_INICIO.match(l.strip())
        if m and PREF2SEC[m.group(1)] == letra and int(m.group(2)) > ultimo:
            n = int(m.group(2))
            marcas.append((i, n))
            ultimo = n
    verbetes = []
    for k, (i, n) in enumerate(marcas):
        fim = marcas[k + 1][0] if k + 1 < len(marcas) else len(linhas)
        bloco = list(linhas[i:fim])
        bloco[0] = RE_INICIO.sub("", bloco[0].strip(), count=1)
        bloco = [b for b in bloco if not re.match(r"^\s*N[ºo]\s*\d+\s*\(\.\.\.\)\s*$", b)]
        if not bloco[0].strip():
            bloco = bloco[1:]
        if not bloco:
            falhas.append(dict(secao=cfg["dir"], numero=n, erro="verbete vazio"))
            continue
        cab, ini = separar_cabecalho(bloco)
        corpo, hist, em_hist = [], [], False
        for l in bloco[ini:]:
            if not em_hist and re.match(r"^\s*Hist[óo]rico\s*:?", l):
                em_hist = True
                l = re.sub(r"^\s*Hist[óo]rico\s*:?\s*", "", l)
                if l.strip():
                    hist.append(l)
                continue
            (hist if em_hist else corpo).append(l)
        verbetes.append(dict(letra=letra, n=n, cab=cab, info=analisar_cabecalho(cab),
                             corpo=paragrafos(corpo), hist=paragrafos(hist, True)))
    return verbetes


def yq(s):
    return json.dumps(s, ensure_ascii=False)


def montar_md(v, meta):
    cfg = SECOES[v["letra"]]
    info = v["info"]
    titulo = cfg["titulo"].format(n=v["n"])
    fm = ["---",
          f"titulo: {yq(titulo)}",
          'tribunal: "TST"',
          f"tipo: {yq(cfg['tipo'])}",
          f"numero: {yq(str(v['n']))}",
          f"orgao: {yq(cfg['orgao'])}"]
    if info["data"]:
        fm.append(f"data: {info['data']}")
    fm.append(f"revogada: {'true' if info['revogada'] else 'false'}")
    fm.append(f"situacao: {yq(info['situacao'])}")
    if info["natureza"]:
        fm.append(f"natureza: {yq(info['natureza'])}")
    if info["resolucao"]:
        fm.append(f"resolucao: {yq(info['resolucao'])}")
    fm += [f"versao_texto: {yq(VERSAO)}", f"fonte: {yq(meta['url'])}", f"baixado_em: {meta['baixado_em']}", "---"]
    corpo = [f"# {titulo}", ""]
    if info["assunto"]:
        corpo += [f"**{info['assunto']}**", ""]
    if info["obs"]:
        corpo += [f"*{info['obs']}*", ""]
    corpo += [p + "\n" for p in v["corpo"]] if v["corpo"] else ["(o livro não reproduz o texto deste verbete cancelado)", ""]
    if v["hist"]:
        corpo += ["## Histórico", ""] + [p + "\n" for p in v["hist"]]
    return "\n".join(fm) + "\n" + "\n".join(corpo).rstrip() + "\n"


def escrever(caminho, conteudo):
    if os.path.exists(caminho):
        with open(caminho, encoding="utf-8", newline="") as f:
            if f.read() == conteudo:
                return False
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding="utf-8", newline="\n") as f:
        f.write(conteudo)
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--baixar", action="store_true", help="força novo download do PDF")
    ap.add_argument("--pdf", help="usar este PDF local (não baixa)")
    ap.add_argument("--saida", default=SAIDA_PADRAO)
    ap.add_argument("--fonte", default=FONTE_PADRAO)
    a = ap.parse_args()

    os.makedirs(a.fonte, exist_ok=True)
    pdf = a.pdf or os.path.join(a.fonte, "livro.pdf")
    meta_path = os.path.join(a.fonte, "livro.meta.json")
    if not a.pdf and (a.baixar or not os.path.exists(pdf)):
        try:
            baixar_pdf(pdf, meta_path)
        except (Bloqueio, urllib.error.URLError) as e:
            print("ERRO no download:", e, file=sys.stderr)
            return 2
    if os.path.exists(meta_path):
        with open(meta_path, encoding="utf-8") as f:
            meta = json.load(f)
    else:
        with open(pdf, "rb") as f:
            h = hashlib.sha256(f.read()).hexdigest()
        meta = {"url": URL_PDF, "baixado_em": dt.date.fromtimestamp(os.path.getmtime(pdf)).isoformat(), "sha256": h}
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=1)

    paginas = paginas_do_pdf(pdf)
    VOCAB.update(w.lower() for w in re.findall(r"[A-Za-zÀ-ÿ]+(?:-[A-Za-zÀ-ÿ]+)*", chr(10).join(paginas)))
    secoes = linhas_por_secao(paginas)
    falhas, contagem, novos = [], {}, 0
    for letra, cfg in SECOES.items():
        if letra not in secoes:
            falhas.append(dict(secao=cfg["dir"], erro="seção não encontrada no PDF"))
            continue
        vs = extrair_verbetes(secoes[letra], letra, falhas)
        contagem[cfg["dir"]] = len(vs)
        nums = {v["n"] for v in vs}
        if cfg["esperado"]:
            for n in sorted(set(range(1, cfg["esperado"] + 1)) - nums):
                falhas.append(dict(secao=cfg["dir"], numero=n, erro="verbete ausente na sequência"))
        for v in vs:
            if not v["corpo"] and not v["info"]["revogada"]:
                falhas.append(dict(secao=cfg["dir"], numero=v["n"], erro="sem texto (verificar)"))
            if len(v["cab"]) > 600:
                falhas.append(dict(secao=cfg["dir"], numero=v["n"], erro="cabeçalho longo demais (verificar)"))
            nome = f"{cfg['arq']}-{v['n']}.md"
            if escrever(os.path.join(a.saida, cfg["dir"], nome), montar_md(v, meta)):
                novos += 1
    os.makedirs(a.saida, exist_ok=True)
    with open(os.path.join(a.saida, "_falhas.jsonl"), "w", encoding="utf-8", newline="\n") as f:
        for x in falhas:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    print(json.dumps({"contagem": contagem, "escritos_ou_alterados": novos, "falhas": len(falhas)},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
