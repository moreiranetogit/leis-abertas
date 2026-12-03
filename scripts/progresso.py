"""Mede o progresso do projeto e grava progresso.json, progresso.svg e PROGRESSO.md.

Lê progresso/plano.json (fases, tarefas e metas do acervo), conta os arquivos .md do
acervo e grava três saídas em progresso/:

- progresso.json  — lido pelo painel lateral do Claude (mod leis-progresso);
- progresso.svg   — imagem para o README do GitHub;
- PROGRESSO.md    — o mesmo em tabela.

A contagem usa `git ls-tree` quando o acervo é um repositório git (rápido, e conta o
que está no commit atual, inclusive fora de um checkout parcial); senão percorre a pasta.
Arquivos e pastas iniciados por "_" (índices, falhas, auditorias) não contam.

    python -I scripts/progresso.py
"""
import datetime as dt
import html
import json
import os
import subprocess
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA = os.path.join(RAIZ, "progresso")


def contar_md(acervo, caminhos):
    """Devolve {caminho: quantidade de .md} para cada caminho pedido."""
    contagem = {c: 0 for c in caminhos}
    if not os.path.isdir(acervo):
        return contagem, "acervo ausente"
    nomes = None
    if os.path.isdir(os.path.join(acervo, ".git")):
        try:
            saida = subprocess.run(
                ["git", "-C", acervo, "-c", "core.quotepath=false", "ls-tree", "-r", "--name-only", "HEAD", "--", *caminhos],
                capture_output=True, check=True, timeout=600,
            ).stdout.decode("utf-8", "replace")
            nomes = saida.splitlines()
            origem = "git ls-tree HEAD"
        except (subprocess.SubprocessError, OSError):
            nomes = None
    if nomes is None:
        nomes = []
        for c in caminhos:
            alvo = os.path.join(acervo, c)
            if os.path.isfile(alvo):
                nomes.append(c)
            for raiz, pastas, arquivos in os.walk(alvo):
                pastas[:] = [p for p in pastas if not p.startswith("_")]
                rel = os.path.relpath(raiz, acervo).replace(os.sep, "/")
                nomes.extend(f"{rel}/{a}" for a in arquivos)
        origem = "varredura de pasta"
    for nome in nomes:
        if not nome.endswith(".md") or any(p.startswith("_") for p in nome.split("/")):
            continue
        for c in caminhos:
            if nome == c or nome.startswith(c.rstrip("/") + "/"):
                contagem[c] += 1
                break
    return contagem, origem


def medir(plano):
    acervo = plano["acervo_dir"]
    dirs = acervo if isinstance(acervo, list) else [acervo]
    todos = [c for item in plano["acervo"] for c in item["caminhos"]]
    contagem, origens = {c: 0 for c in todos}, []
    for d in dirs:
        d = os.path.normpath(os.path.join(RAIZ, d))  # caminho relativo à pasta do projeto
        parcial, origem_d = contar_md(d, todos)
        origens.append(f"{os.path.basename(d)}: {origem_d}")
        for c in todos:
            # cada série conta no acervo que tiver mais documentos dela (evita somar cópias)
            contagem[c] = max(contagem[c], parcial[c])
    origem = "; ".join(origens)
    itens = []
    for item in plano["acervo"]:
        n = sum(contagem[c] for c in item["caminhos"])
        meta = item.get("meta")
        pct = min(100.0, 100.0 * n / meta) if meta else None
        itens.append({**item, "atual": n, "pct": pct})
    fases = []
    for f in plano["fases"]:
        feitas = sum(1 for t in f["tarefas"] if t["feito"])
        total = len(f["tarefas"])
        fases.append({**f, "feitas": feitas, "total": total, "pct": 100.0 * feitas / total if total else 0.0})
    total_t = sum(f["total"] for f in fases)
    feitas_t = sum(f["feitas"] for f in fases)
    com_meta = [i for i in itens if i["meta"]]
    return {
        "projeto": plano["projeto"],
        "gerado_em": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "acervo_dir": acervo,
        "acervo_nota": plano.get("acervo_nota", ""),
        "contagem_por": origem,
        "projeto_pct": 100.0 * feitas_t / total_t if total_t else 0.0,
        "tarefas_feitas": feitas_t,
        "tarefas_total": total_t,
        "acervo_total": sum(i["atual"] for i in itens),
        "acervo_pct_metas": (100.0 * sum(min(i["atual"], i["meta"]) for i in com_meta) / sum(i["meta"] for i in com_meta)) if com_meta else None,
        "fases": fases,
        "acervo": itens,
    }


def fmt(n):
    return f"{n:,}".replace(",", ".")


def pct_txt(p):
    return "—" if p is None else f"{p:.0f}%"


def svg(r):
    W, X0, BX, BW, NX = 900, 20, 360, 330, 700
    linhas = []
    y = 70

    def barra(y, pct, cor):
        w = 0 if pct is None else max(4 if pct > 0 else 0, BW * pct / 100)
        return (f'<rect x="{BX}" y="{y-10}" width="{BW}" height="10" rx="5" fill="#21262d"/>'
                f'<rect x="{BX}" y="{y-10}" width="{w:.1f}" height="10" rx="5" fill="{cor}"/>')

    def cor(p):
        return "#3fb950" if p is not None and p >= 100 else "#58a6ff"

    linhas.append(f'<text x="{X0}" y="32" class="h1">{html.escape(r["projeto"])} — progresso</text>')
    linhas.append(f'<text x="{X0}" y="52" class="sub">{r["tarefas_feitas"]}/{r["tarefas_total"]} tarefas · {fmt(r["acervo_total"])} documentos no acervo</text>')
    linhas.append(f'<text x="{W-20}" y="32" class="pct" text-anchor="end">{r["projeto_pct"]:.0f}%</text>')
    y = 80
    linhas.append(barra(y, r["projeto_pct"], "#58a6ff"))
    y += 30
    linhas.append(f'<text x="{X0}" y="{y}" class="h2">FASES DO PROJETO</text>')
    y += 22
    for f in r["fases"]:
        linhas.append(f'<text x="{X0}" y="{y}" class="t">{html.escape(f["nome"])}</text>')
        linhas.append(barra(y, f["pct"], cor(f["pct"])))
        linhas.append(f'<text x="{NX}" y="{y}" class="n">{f["feitas"]} / {f["total"]}</text>')
        linhas.append(f'<text x="{W-20}" y="{y}" class="n" text-anchor="end">{f["pct"]:.0f}%</text>')
        y += 22
    grupo = None
    for i in r["acervo"]:
        if i["grupo"] != grupo:
            grupo = i["grupo"]
            y += 12
            linhas.append(f'<text x="{X0}" y="{y}" class="h2">ACERVO — {html.escape(grupo.upper())}</text>')
            y += 22
        linhas.append(f'<text x="{X0}" y="{y}" class="t">{html.escape(i["nome"])}</text>')
        linhas.append(barra(y, i["pct"], cor(i["pct"])))
        meta = fmt(i["meta"]) if i["meta"] else "?"
        linhas.append(f'<text x="{NX}" y="{y}" class="n">{fmt(i["atual"])} / {meta}</text>')
        linhas.append(f'<text x="{W-20}" y="{y}" class="n" text-anchor="end">{pct_txt(i["pct"])}</text>')
        y += 22
    y += 14
    linhas.append(f'<text x="{X0}" y="{y}" class="sub">scripts/progresso.py · {r["gerado_em"][:16].replace("T", " ")} · metas "?" = universo ainda não medido</text>')
    H = y + 16
    estilo = ("<style>.h1{font:600 20px sans-serif;fill:#e6edf3}.h2{font:700 12px sans-serif;fill:#e6edf3;letter-spacing:.5px}"
              ".t{font:600 13px sans-serif;fill:#e6edf3}.n{font:12px monospace;fill:#8b949e}"
              ".sub{font:12px sans-serif;fill:#8b949e}.pct{font:600 16px monospace;fill:#58a6ff}</style>")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
            f'{estilo}<rect width="{W}" height="{H}" rx="8" fill="#0d1117"/>' + "".join(linhas) + "</svg>\n")


def markdown(r):
    out = [f"# Progresso — {r['projeto']}", "",
           f"Gerado em {r['gerado_em']} por `scripts/progresso.py`. {r['acervo_nota']}", "",
           f"**Projeto:** {r['tarefas_feitas']}/{r['tarefas_total']} tarefas ({r['projeto_pct']:.0f}%) · "
           f"**Acervo:** {fmt(r['acervo_total'])} documentos", "", "## Fases", "",
           "| Fase | Feitas | % |", "|---|---:|---:|"]
    for f in r["fases"]:
        out.append(f"| {f['nome']} | {f['feitas']}/{f['total']} | {f['pct']:.0f}% |")
    for f in r["fases"]:
        out += ["", f"### {f['nome']}", ""] + [f"- [{'x' if t['feito'] else ' '}] {t['t']}" for t in f["tarefas"]]
    out += ["", "## Acervo", "", "| Grupo | Série | Atual | Meta | % | Origem da meta |", "|---|---|---:|---:|---:|---|"]
    for i in r["acervo"]:
        out.append(f"| {i['grupo']} | {i['nome']} | {fmt(i['atual'])} | {fmt(i['meta']) if i['meta'] else '?'} | {pct_txt(i['pct'])} | {i['fonte_meta']} |")
    return "\n".join(out) + "\n"


def main():
    with open(os.path.join(PASTA, "plano.json"), encoding="utf-8") as fh:
        plano = json.load(fh)
    r = medir(plano)
    with open(os.path.join(PASTA, "progresso.json"), "w", encoding="utf-8") as fh:
        json.dump(r, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(PASTA, "progresso.svg"), "w", encoding="utf-8") as fh:
        fh.write(svg(r))
    with open(os.path.join(PASTA, "PROGRESSO.md"), "w", encoding="utf-8") as fh:
        fh.write(markdown(r))
    print(f"projeto {r['projeto_pct']:.0f}% ({r['tarefas_feitas']}/{r['tarefas_total']}) · acervo {fmt(r['acervo_total'])} docs · contagem por {r['contagem_por']}")


if __name__ == "__main__":
    sys.exit(main())
