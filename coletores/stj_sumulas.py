#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Coletor das Súmulas do STJ a partir do PDF oficial de verbetes.

Fonte: https://scon.stj.jus.br/docs_internet/jurisprudencia/tematica/download/SU/Verbetes/VerbetesSTJ.pdf
(não usa a pesquisa SCON, que responde 403).

Uso:  python -I stj_sumulas.py [--pdf ARQUIVO.pdf] [--saida DIR] [--relatorio ARQ.md] [--dry-run]

Política: grava apenas súmulas que NÃO existem em --saida; para as existentes não sobrescreve e
lista diferenças (texto, órgão, data, situação) em --relatorio.
Requer pypdf. Máx. 1 req/s; User-Agent identificado.
"""
import argparse, datetime, re, sys, textwrap, time, unicodedata, urllib.request
from pathlib import Path

URL = "https://scon.stj.jus.br/docs_internet/jurisprudencia/tematica/download/SU/Verbetes/VerbetesSTJ.pdf"
UA = "leis-abertas/0.1 (coletor de legislacao; projeto aberto)"
SAIDA = Path(__file__).resolve().parents[2] / "leis-abertas-acervo" / "jurisprudencia" / "stj" / "sumulas"
RELATORIO = Path(__file__).resolve().parents[1] / "docs" / "stj-sumulas-divergencias.md"
VERSAO = "verbetes oficiais do STJ (PDF de dez/2025)"


def robots_bloqueia():
    """True se robots.txt proíbe o caminho (404 = sem restrições)."""
    try:
        req = urllib.request.Request("https://scon.stj.jus.br/robots.txt", headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=30) as r:
            txt = r.read().decode("utf-8", "replace")
    except Exception:
        return False
    if "<html" in txt.lower():
        return False
    ativo = False
    for ln in txt.splitlines():
        ln = ln.split("#")[0].strip()
        if ln.lower().startswith("user-agent:"):
            ativo = ln.split(":", 1)[1].strip() == "*"
        elif ativo and ln.lower().startswith("disallow:"):
            p = ln.split(":", 1)[1].strip()
            if p and "/docs_internet/jurisprudencia/tematica/download/SU/Verbetes/".startswith(p):
                return True
    return False


def baixar():
    if robots_bloqueia():
        sys.exit("robots.txt bloqueia o caminho; abortando")
    time.sleep(1)
    req = urllib.request.Request(URL, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def texto_pdf(caminho):
    from pypdf import PdfReader
    return "\n".join((p.extract_text() or "") for p in PdfReader(str(caminho)).pages)


CAB = re.compile(r"^●SÚMULA (\d+)(?: \(SÚMULA (CANCELADA|ALTERADA|REVOGADA)\))? VEJA MAIS\s*$", re.M)
RODAPE = re.compile(r"^(Enunciados das|Súmulas do STJ|scon\.stj\.jus\.br/SCON/sumstj/ \d+)\s*$", re.M)
DEC = re.compile(r"\((?:SÚMULA \d+, )?([A-ZÇÃÉÍÓÚ ]+?),? (?:julgado em (\d{1,2}/\d{1,2}/\d{4}),?\s*)?((?:DJ|DJe|DJEN|REPDJ)[^)]*?)?\)")
SESSAO = re.compile(r"sess[ãa]o\s+(?:ordin[áa]ria\s+)?de\s+(\d{1,2}/\d{1,2}/\d{4})")


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


def iso(d):
    dd, mm, aa = d.split("/")
    return f"{aa}-{int(mm):02d}-{int(dd):02d}"


def parse(texto):
    texto = RODAPE.sub("", texto)
    ms = list(CAB.finditer(texto))
    out = {}
    for i, m in enumerate(ms):
        fim = ms[i + 1].start() if i + 1 < len(ms) else len(texto)
        corpo = norm(texto[m.end():fim])
        n = int(m.group(1))
        d = DEC.search(corpo)
        if not d:
            out[n] = {"erro": corpo[:200]}
            continue
        out[n] = {
            "numero": n,
            "enunciado": norm(corpo[:d.start()]),
            "orgao": norm(d.group(1)),
            "data": d.group(2) or "",
            "publicacao": norm(d.group(3)),
            "situacao": {"CANCELADA": "cancelada", "REVOGADA": "cancelada", "ALTERADA": "alterada"}.get(m.group(2), "vigente"),
            "nota": norm(corpo[d.end():]),
        }
        r = out[n]
        if not r["data"]:  # sem data de julgamento no PDF: usa a data da sessão que cancelou
            sm = SESSAO.search(r["nota"])
            r["data"] = sm.group(1) if sm else ""
            r["data_inferida"] = True
    return out


def wrap(s, w=72):
    return "\n".join(textwrap.wrap(s, w, break_long_words=False, break_on_hyphens=False))


def render(s, hoje):
    n = s["numero"]
    rev = "true" if s["situacao"] == "cancelada" else "false"
    fm = (f'---\ntitulo: "Súmula nº {n} do STJ"\ntribunal: "STJ"\ntipo: "Súmula"\nnumero: "{n}"\n'
          f'data: {iso(s["data"])}\nrevogada: {rev}\nversao_texto: "{VERSAO}"\nfonte: "{URL}"\n'
          f'baixado_em: {hoje}\n---\n')
    corpo = f"# Súmula nº {n} do STJ\n\nSúmula {n}\n\nEnunciado\n{wrap(s['enunciado'])}\n\n"
    corpo += f"Órgão Julgador\n{s['orgao']}\n\nData da Decisão\n{s['data']}\n\n"
    if s["publicacao"]:
        corpo += f"Fonte\n{s['publicacao']}\n\n"
    if s["situacao"] != "vigente":
        corpo += f"Situação\n{s['situacao'].capitalize()}\n\n"
    if s["nota"]:
        corpo += f"Observação\n{wrap(s['nota'])}\n"
    return fm + corpo.rstrip() + "\n"


def le_existente(path):
    t = path.read_text(encoding="utf-8")
    fm = re.search(r"^revogada:\s*(\w+)", t, re.M)
    en = re.search(r"^Enunciado\s*\n(.*?)\n\s*\nÓrgão Julgador\s*\n(.*?)\n\s*\nData da Decisão\s*\n(\S+)", t, re.M | re.S)
    if not en:
        return None
    return {"revogada": fm.group(1) if fm else "?", "enunciado": norm(en.group(1)),
            "orgao": norm(en.group(2)), "data": en.group(3)}


def chave(s):
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[\W_]+", "", s).lower()


def mesmo_texto(ex, novo):
    a, b = chave(ex), chave(novo)
    return a == b or b in a or a in b


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf")
    ap.add_argument("--saida", default=str(SAIDA))
    ap.add_argument("--relatorio", default=str(RELATORIO))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    saida = Path(a.saida)
    if a.pdf:
        pdf = Path(a.pdf)
    else:
        import tempfile
        pdf = Path(tempfile.mkdtemp()) / "VerbetesSTJ.pdf"
        pdf.write_bytes(baixar())
    suma = parse(texto_pdf(pdf))
    erros = sorted(n for n, v in suma.items() if "erro" in v)
    suma = {n: v for n, v in suma.items() if "erro" not in v}
    hoje = datetime.date.today().isoformat()
    novas, div, iguais = [], [], 0
    for n in sorted(suma):
        s = suma[n]
        p = saida / f"sumula-{n}.md"
        if not p.exists():
            novas.append(n)
            if not a.dry_run:
                saida.mkdir(parents=True, exist_ok=True)
                p.write_text(render(s, hoje), encoding="utf-8", newline="\n")
            continue
        ex = le_existente(p)
        if ex is None:
            div.append((n, ["arquivo existente em formato não reconhecido"], s, None))
            continue
        d = []
        if not mesmo_texto(ex["enunciado"], s["enunciado"]):
            d.append("texto")
        if chave(ex["orgao"]) != chave(s["orgao"]):
            d.append(f'órgão: existente "{ex["orgao"]}" x PDF "{s["orgao"]}"')
        if ex["data"] != s["data"] and not (s["situacao"] == "cancelada" and ex["data"] == (SESSAO.search(s["nota"]) or [None, ""])[1]):
            d.append(f'data: existente {ex["data"]} x PDF {s["data"]}')
        if (ex["revogada"] == "true") != (s["situacao"] == "cancelada"):
            d.append(f'situação: existente revogada={ex["revogada"]} x PDF {s["situacao"]}')
        elif s["situacao"] == "alterada":
            d.append("situação: PDF indica súmula ALTERADA (revisada)")
        if d:
            div.append((n, d, s, ex))
        else:
            iguais += 1
    rel = ["# Divergências das Súmulas do STJ: PDF novo x acervo", "",
           f"Gerado por `coletores/stj_sumulas.py` em {hoje}. Fonte nova: {URL}", "",
           f"- Súmulas no PDF: {len(suma)} (maior número: {max(suma)}); falhas de leitura: {len(erros)}",
           f"- Já existentes sem divergência: {iguais}",
           f"- Existentes com divergência: {len(div)}",
           f"- Novas gravadas: {len(novas)}" + (f" ({novas[0]} a {novas[-1]})" if novas else ""), ""]
    for n, d, s, ex in div:
        rel.append(f"## Súmula {n}")
        for x in d:
            rel.append(f"- {x}")
        if "texto" in d and ex:
            rel.append(f"  - existente: {ex['enunciado']}")
            rel.append(f"  - PDF novo: {s['enunciado']}")
        if s["nota"]:
            rel.append(f"  - nota do PDF: {s['nota']}")
        rel.append("")
    if not a.dry_run:
        Path(a.relatorio).write_text("\n".join(rel), encoding="utf-8", newline="\n")
    print(f"PDF: {len(suma)} súmulas; novas: {len(novas)}; iguais: {iguais}; divergentes: {len(div)}; erros: {erros}")


if __name__ == "__main__":
    sys.exit(main())
