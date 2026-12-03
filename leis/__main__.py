"""CLI do leis-abertas (Fase 1 — consulta).

    python -m leis norma "lei 4504/1964"           (a partir da pasta do projeto)
    python -I leis artigo "lei 4504/1964" 95       (executa a pasta; funciona com -I, de qualquer lugar)

Atenção: `python -I -m leis` NÃO enxerga o pacote, porque -I tira o diretório atual de sys.path.
Use `python -m leis ...` ou `python -I leis ...` (este arquivo ajusta o sys.path sozinho).
"""
from __future__ import annotations

import argparse
import json
import os
import sys

if __package__ in (None, ""):           # `python -I leis` / `python leis/__main__.py`
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from leis import consulta, indice
else:
    from . import consulta, indice

CAMPOS_PUBLICOS = ("caminho", "titulo", "tipo", "numero", "ano", "data", "uf", "tribunal", "ementa",
                   "situacao", "revogada", "versao_texto", "fonte", "baixado_em")


class Falha(Exception):
    pass


# ---------------------------------------------------------------- formatação
def _publico(r: dict) -> dict:
    d = {k: r.get(k) for k in CAMPOS_PUBLICOS}
    if d["revogada"] is not None:
        d["revogada"] = bool(d["revogada"])
    return d


def _corta(s: str, n: int) -> str:
    s = " ".join((s or "").split())
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"


def formatar_norma(r: dict) -> str:
    ident = " ".join(x for x in (r.get("tipo"), f"{r['numero']}/{r['ano']}" if r.get("numero") and r.get("ano")
                                 else r.get("numero")) if x)
    sit = r.get("situacao") or ("revogada" if r.get("revogada") else "vigente" if r.get("revogada") == 0 else None)
    onde = r.get("tribunal") or r.get("uf") or r.get("esfera")
    linhas = [r["titulo"], "  " + " · ".join(x for x in (ident, onde, sit) if x)]
    if r.get("ementa"):
        linhas.append("  Ementa: " + _corta(r["ementa"], 400))
    linhas.append("  Arquivo: " + (r.get("arquivo") or r["caminho"]))
    linhas.append(f"  Fonte: {r.get('fonte') or '?'} · base: {r.get('baixado_em') or '?'}"
                  + (f" · texto: {r['versao_texto']}" if r.get("versao_texto") else ""))
    return "\n".join(linhas)


def rodape(r: dict) -> str:
    return f"[{r['titulo']} | fonte: {r.get('fonte') or '?'} | base: {r.get('baixado_em') or '?'}]"


# ---------------------------------------------------------------- comandos
def _db(a):
    if not hasattr(a, "_con"):
        a._con = consulta.abrir_db(a.db)
    return a._con


def _achar_norma(a, texto: str) -> tuple[dict, list[dict]]:
    ident = consulta.identificar(texto)
    if not ident:
        raise Falha(f'Não entendi a norma "{texto}". Exemplos: "lei 4504/1964", "LC 108/2005", '
                    '"decreto-lei 5452/1943", "cf", "emenda 132".')
    achados = consulta.localizar(_db(a), a.acervo, ident, a.uf)
    if not achados:
        msg = (f'Norma não encontrada: "{texto}" (interpretada como {ident["tipo"]} '
               f'{ident["numero"]}{"/" + str(ident["anos"][0]) if ident["anos"] else ""}). '
               "Confira o acervo/índice (--acervo, --db) ou use `buscar`.")
        if ident["anos"]:                       # mesmo número em outro ano? só sugere, nunca substitui
            alt = consulta.localizar(_db(a), a.acervo, dict(ident, anos=[]), a.uf)[:3]
            if alt:
                msg += " Com o mesmo número existe: " + "; ".join(f"{s['titulo']} [{s['caminho']}]" for s in alt)
        raise Falha(msg)
    return achados[0], achados[1:]


def cmd_norma(a):
    r, outras = _achar_norma(a, " ".join(a.norma))
    r = dict(r, arquivo=indice.caminho_em(a.acervo, r["caminho"]))
    dados = {"ok": True, "norma": dict(_publico(r), arquivo=r["arquivo"]), "outras": [o["caminho"] for o in outras]}
    txt = formatar_norma(r)
    if outras:
        txt += "\n  (+%d candidata(s): %s)" % (len(outras), "; ".join(o["caminho"] for o in outras[:3]))
    return dados, txt


def cmd_artigo(a):
    if len(a.args) < 2:
        raise Falha('Use: artigo "<norma>" <número do artigo>   (ex.: artigo "lei 4504/1964" 95)')
    artigo, norma = a.args[-1], " ".join(a.args[:-1])
    r, outras = _achar_norma(a, norma)
    _, corpo = consulta.ler_corpo(a.acervo, r["caminho"])
    ex = consulta.extrair_artigo(corpo, artigo)
    if not ex:
        n = len(consulta._RE_ART_ESTRITO.findall(corpo)) or len(consulta._RE_ART_RELAXADO.findall(corpo))
        raise Falha(f'Artigo "{artigo}" não encontrado em {r["titulo"]} ({n} marcadores de artigo no texto).')
    dados = {"ok": True, "norma": _publico(r), "artigo": str(artigo), "aviso": consulta.aviso_situacao(r), "texto": ex["texto"],
             "ocorrencias": ex["ocorrencias"], "linha": ex["linha"]}
    txt = ex["texto"]
    if ex["ocorrencias"] > 1:
        txt += f"\n(aviso: {ex['ocorrencias']} ocorrências deste número no texto; mostrada a 1ª, linha {ex['linha']})"
    if dados["aviso"]:
        txt = dados["aviso"] + "\n" + txt
    return dados, txt + "\n" + rodape(r)


def cmd_sumula(a):
    fichas = list(a.args)
    if len(fichas) < 2:
        raise Falha('Use: sumula <stj|stf|sv|tst|tnu|trf4|tjpr> <número>  (ex.: sumula stj 369; sumula sv 13)')
    numero, trib = fichas[-1], " ".join(fichas[:-1]).lower()
    if "vinculante" in trib or trib in ("sv", "stf sv"):
        trib = "sv"
    r = consulta.localizar_sumula(_db(a), a.acervo, trib, numero)
    if not r:
        raise Falha(f"Súmula não encontrada: {trib} {numero}.")
    _, corpo = consulta.ler_corpo(a.acervo, r["caminho"])
    texto = corpo.strip() if a.completo else consulta.resumir_sumula(corpo)
    aviso = consulta.aviso_situacao(r)
    dados = {"ok": True, "norma": _publico(r), "aviso": aviso, "texto": texto}
    return dados, r["titulo"] + "\n" + (aviso + "\n" if aviso else "") + texto + "\n" + rodape(r)


def cmd_buscar(a):
    con = _db(a)
    if con is None:
        raise Falha(f"Índice não encontrado em {a.db}. Crie com: python -I leis indexar")
    q = " ".join(a.consulta)
    linhas = consulta.buscar(con, q, a.tipo, a.uf, a.desde, a.tribunal, a.limite)
    dados = {"ok": True, "consulta": q, "total": len(linhas),
             "resultados": [{**{k: l[k] for k in ("caminho", "titulo", "tipo", "numero", "ano", "uf", "tribunal")},
                             "revogada": bool(l["revogada"]) if l["revogada"] is not None else None,
                             "resumo": _corta(l["ementa"] or l["resumo"], 300), "rank": round(l["rank"], 3)}
                            for l in linhas]}
    if not linhas:
        return dados, f'Nenhum resultado para "{q}".'
    out = [f'{len(linhas)} resultado(s) para "{q}" (bm25 em título/ementa):']
    for i, l in enumerate(linhas, 1):
        marca = " [REVOGADA]" if l["revogada"] else ""
        out.append(f"{i}. {l['titulo']}{marca} — {_corta(l['ementa'] or l['resumo'], 150)}")
        out.append(f"   {l['caminho']}")
    return dados, "\n".join(out)


def cmd_texto(a):
    con = _db(a)
    if con is None:
        raise Falha(f"Índice não encontrado em {a.db}. Crie com: python -I leis indexar --com-texto")
    if not consulta._tem_tabela(con, "corpo_fts"):
        raise Falha("O índice atual NÃO tem o corpo dos textos. Reconstrua com: "
                    "python -I leis indexar --com-texto  (use --so <pasta> para limitar, ex.: --so jurisprudencia)")
    q = " ".join(a.consulta)
    linhas = consulta.buscar_texto(con, a.acervo, q, a.limite, a.tipo, a.uf, a.desde)
    cobertos = con.execute("SELECT COUNT(*) FROM normas WHERE tem_corpo=1").fetchone()[0]
    total = con.execute("SELECT COUNT(*) FROM normas").fetchone()[0]
    dados = {"ok": True, "consulta": q, "corpo_indexado": cobertos, "total_normas": total,
             "resultados": [{k: l[k] for k in ("caminho", "titulo", "tipo", "ano", "trecho", "rank")} for l in linhas]}
    aviso = f" (corpo indexado em {cobertos} de {total} normas)" if cobertos < total else ""
    if not linhas:
        return dados, f'Nenhum resultado para "{q}" no corpo.{aviso}'
    out = [f'{len(linhas)} resultado(s) para "{q}" no corpo{aviso}:']
    for i, l in enumerate(linhas, 1):
        out.append(f"{i}. {l['titulo']}  [{l['caminho']}]")
        if l["trecho"]:
            out.append("   " + l["trecho"])
    return dados, "\n".join(out)


def cmd_indexar(a):
    est = indice.construir(a.acervo, a.db, a.com_texto, a.so, a.reconstruir, a.threads,
                           saida=lambda m: print(m, file=sys.stderr if a.json else sys.stdout, flush=True))
    return {"ok": True, **est}, f"Índice atualizado: {est['total']} normas, {est['segundos']}s."


# ---------------------------------------------------------------- argparse
def montar_parser() -> argparse.ArgumentParser:
    def comuns(p, suprimir):
        d = argparse.SUPPRESS if suprimir else None
        p.add_argument("--acervo", default=d or os.environ.get("LEIS_ACERVO", indice.ACERVO_PADRAO),
                       help="pasta do acervo, ou várias separadas por '%s', em ordem de prioridade (padrão: %s)"
                       % (os.pathsep, indice.ACERVO_PADRAO))
        p.add_argument("--db", default=d or os.environ.get("LEIS_DB", indice.DB_PADRAO), help="índice SQLite")
        p.add_argument("--json", action="store_true", default=d or False, help="saída estruturada em JSON")
        p.add_argument("--uf", default=d, help="restringe à UF (ex.: PR)")

    p = argparse.ArgumentParser(prog="leis", description="Consulta ao acervo de legislação (texto literal).")
    comuns(p, False)
    sub = p.add_subparsers(dest="cmd", required=True, metavar="comando")

    s = sub.add_parser("norma", help='metadados e caminho: norma "lei 4504/1964"')
    s.add_argument("norma", nargs="+"); comuns(s, True); s.set_defaults(fn=cmd_norma)
    s = sub.add_parser("artigo", help='texto de um artigo: artigo "lei 4504/1964" 95')
    s.add_argument("args", nargs="+", metavar="norma artigo"); comuns(s, True); s.set_defaults(fn=cmd_artigo)
    s = sub.add_parser("sumula", help="sumula stj 369 | sumula stf 736 | sumula sv 13")
    s.add_argument("args", nargs="+", metavar="tribunal número")
    s.add_argument("--completo", action="store_true", help="texto integral (com precedentes)")
    comuns(s, True); s.set_defaults(fn=cmd_sumula)
    for nome, fn, ajuda in (("buscar", cmd_buscar, "busca por título/ementa (bm25)"),
                            ("texto", cmd_texto, "busca no corpo, com trechos (exige --com-texto no índice)")):
        s = sub.add_parser(nome, help=ajuda)
        s.add_argument("consulta", nargs="+")
        s.add_argument("--tipo"); s.add_argument("--desde", type=int, metavar="ANO")
        s.add_argument("--limite", type=int, default=10 if nome == "buscar" else 5)
        if nome == "buscar":
            s.add_argument("--tribunal")
        comuns(s, True); s.set_defaults(fn=fn)
    s = sub.add_parser("indexar", help="constrói/atualiza dados/indice.sqlite")
    s.add_argument("--com-texto", action="store_true"); s.add_argument("--so", metavar="PREFIXO")
    s.add_argument("--reconstruir", action="store_true"); s.add_argument("--threads", type=int)
    comuns(s, True); s.set_defaults(fn=cmd_indexar)
    return p


def main(argv=None) -> int:
    for fluxo in (sys.stdout, sys.stderr):
        try:
            fluxo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    a = montar_parser().parse_args(argv)
    for padrao in ("uf", "tipo", "desde", "tribunal"):
        if not hasattr(a, padrao):
            setattr(a, padrao, None)
    a.acervo = os.pathsep.join(indice.lista_acervos(a.acervo))
    try:
        dados, texto = a.fn(a)
    except Falha as exc:
        if a.json:
            print(json.dumps({"ok": False, "erro": str(exc)}, ensure_ascii=False, separators=(",", ":")))
        else:
            print(str(exc), file=sys.stderr)
        return 1
    finally:
        if getattr(a, "_con", None) is not None:
            a._con.close()
    if a.json:
        print(json.dumps(dados, ensure_ascii=False, separators=(",", ":")))
    else:
        print(texto)
    return 0


if __name__ == "__main__":
    sys.exit(main())
