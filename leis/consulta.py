"""Consulta ao acervo: identificação de normas, extração de artigos, súmulas e buscas.

Funções puras (sem I/O de console) usadas por `leis/__main__.py` e pelos testes.
"""
from __future__ import annotations

import datetime
import os
import pathlib
import re
import sqlite3

from .indice import (DB_PADRAO, _PASTAS, _slug, caminho_em, ler_registro, lista_acervos, parse_front_matter,
                     sem_acento)

# ---------------------------------------------------------------- identificação
CF = {"tipo": "cf", "numero": "1988", "anos": [1988], "esfera": "federal", "uf": None}

_POPULARES = [  # (nomes normalizados, (tipo, número, ano))
    (["cc", "cc 2002", "cc 02", "codigo civil", "codigo civil 2002"], ("lei", "10406", 2002)),
    (["cpc", "cpc 2015", "cpc 15", "codigo de processo civil", "novo cpc"], ("lei", "13105", 2015)),
    (["cp", "codigo penal"], ("dl", "2848", 1940)),
    (["cpp", "codigo de processo penal"], ("dl", "3689", 1941)),
    (["clt", "consolidacao das leis do trabalho"], ("dl", "5452", 1943)),
    (["ctn", "codigo tributario nacional"], ("lei", "5172", 1966)),
    (["cdc", "codigo de defesa do consumidor"], ("lei", "8078", 1990)),
    (["eca", "estatuto da crianca e do adolescente"], ("lei", "8069", 1990)),
    (["lindb", "lei de introducao as normas do direito brasileiro"], ("dl", "4657", 1942)),
    (["lef", "lei de execucao fiscal"], ("lei", "6830", 1980)),
    (["lgpd"], ("lei", "13709", 2018)),
    (["lrf", "lei de responsabilidade fiscal"], ("lc", "101", 2000)),
    (["estatuto da terra"], ("lei", "4504", 1964)),
    (["codigo florestal"], ("lei", "12651", 2012)),
    (["lei de licitacoes", "nova lei de licitacoes"], ("lei", "14133", 2021)),
    (["marco civil da internet", "marco civil"], ("lei", "12965", 2014)),
]
ALIASES: dict[str, dict] = {}
for _nomes, (_t, _n, _a) in _POPULARES:
    for _nome in _nomes:
        ALIASES[_nome] = {"tipo": _t, "numero": _n, "anos": [_a], "esfera": "federal", "uf": None}
for _nome in ("cf", "cf 88", "cf 1988", "crfb", "crfb 88", "crfb 1988", "constituicao", "constituicao federal",
              "constituicao da republica", "constituicao federal de 1988", "constituicao de 1988"):
    ALIASES[_nome] = dict(CF)

_TIPOS_ID = [  # (padrão, chave) — ordem importa (mais específico primeiro)
    (r"decreto[\s-]*lei|dec[\s-]*lei|dl", "dl"),
    (r"decreto\s+legislativo|dec\s+legislativo|dlg|dleg", "dlg"),
    (r"decreto|dec", "decreto"),
    (r"lei\s+complementar|lcp|lc", "lc"),
    (r"lei\s+delegada|ld", "ld"),
    (r"lei\s+ordinaria|lei|lo", "lei"),
    (r"medida\s+provisoria|mpv|mp", "mp"),
    (r"emenda\s+constitucional|emenda|ec", "ec"),
    (r"sumula\s+vinculante|sv", "sv"),
    (r"sumula", "sumula"),
]
_PASTA_DE = {v: k for k, v in _PASTAS.items()}
_RE_NUM = re.compile(r"(\d{1,3}(?:\.\d{3})+|\d+)(?:-(\d{1,3})(?!\d))?")


def _ano_corrente() -> int:
    return datetime.date.today().year


def resolver_tipo(texto: str) -> str | None:
    """'LC' -> 'lc', 'decreto-lei' -> 'dl'... (None se não reconhecer)."""
    t = re.sub(r"[^a-z0-9]+", " ", sem_acento(texto)).strip()
    for padrao, chave in _TIPOS_ID:
        if re.fullmatch(padrao.replace(r"[\s-]*", r"\s*"), t.replace("-", " ")):
            return chave
    return None


def identificar(texto: str) -> dict | None:
    """Reconhece variações como 'lei 4.504/64', 'LC 108/2005', 'decreto-lei 5452/1943', 'cf', 'emenda 132'.

    Devolve {'tipo', 'numero' (sem pontos), 'anos' (candidatos), 'esfera', 'uf'} ou None.
    """
    t = sem_acento(texto or "").replace("°", "o")
    t = re.sub(r"\s+", " ", t).strip(" .,;:")
    if not t:
        return None
    chave_alias = re.sub(r"[^a-z0-9]+", " ", t).strip()
    if chave_alias in ALIASES:
        return dict(ALIASES[chave_alias])
    esfera = next((e for e in ("municipal", "estadual", "federal") if re.search(rf"\b{e}\b", t)), None)
    t = re.sub(r"\b(estadual|municipal|federal)\b", " ", t)
    uf = "PR" if re.search(r"\b(pr|parana)\b", t) else None
    t = re.sub(r"\b(pr|parana)\b", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    chave, resto = None, ""
    for padrao, c in _TIPOS_ID:
        m = re.match(rf"(?:{padrao})\b", t)
        if m:
            chave, resto = c, t[m.end():]
            break
    if not chave:
        return None
    resto = re.sub(r"^[\s.,:-]*(?:n(?:o|um|umero)?\b\.?)?[\s.,:-]*", "", resto)
    m = _RE_NUM.match(resto)
    if not m:
        return None
    numero = m.group(1).replace(".", "") + (f"-{m.group(2)}" if m.group(2) else "")
    cauda = resto[m.end():]
    anos: list[int] = []
    quatro = re.findall(r"(?<!\d)(1[89]\d{2}|20\d{2})(?!\d)", cauda)
    if quatro:
        anos = [int(quatro[-1])]
    else:
        m2 = re.match(r"\s*[/-]\s*(\d{2})(?!\d)", cauda)
        if m2:
            yy = int(m2.group(1))
            anos = [a for a in (1900 + yy, 2000 + yy) if a <= _ano_corrente()]
    return {"tipo": chave, "numero": numero.lower(), "anos": anos, "esfera": esfera, "uf": uf}


# ---------------------------------------------------------------- acesso a dados
def abrir_db(db: str = DB_PADRAO) -> sqlite3.Connection | None:
    if not os.path.isfile(db):
        return None
    uri = pathlib.Path(os.path.abspath(db)).as_uri() + "?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    con.row_factory = sqlite3.Row
    return con


def _tem_tabela(con, nome: str) -> bool:
    return bool(con and con.execute("SELECT 1 FROM sqlite_master WHERE name=?", (nome,)).fetchone())


def _fs_localizar(acervo: str, ident: dict) -> list[dict]:
    """Sem índice: acha o arquivo por convenção de nomes (federal/<pasta>/<ano>/<pref>-<n>-<ano>-mm-dd.md)."""
    if ident["tipo"] == "cf":
        rel = "constituicao.md"
        return [ler_registro(acervo, rel)[0]] if os.path.isfile(caminho_em(acervo, rel)) else []
    for raiz in lista_acervos(acervo):
        achados = _fs_localizar_em(raiz, ident)
        if achados:
            return achados
    return []


def _fs_localizar_em(acervo: str, ident: dict) -> list[dict]:
    pasta = _PASTA_DE.get(ident["tipo"])
    base = os.path.join(acervo, "federal", pasta or "")
    if not pasta or not os.path.isdir(base):
        return []
    anos = [str(a) for a in ident["anos"]] or sorted(
        (e.name for e in os.scandir(base) if e.is_dir() and e.name[:1].isdigit()), reverse=True)
    achados = []
    for ano in anos:
        pasta_ano = os.path.join(base, ano)
        if not os.path.isdir(pasta_ano):
            continue
        rx = re.compile(rf"^[a-z]+-{re.escape(ident['numero'])}-{ano}-\d\d-\d\d\.md$")
        for e in os.scandir(pasta_ano):
            if rx.match(e.name):
                achados.append(ler_registro(acervo, f"federal/{pasta}/{ano}/{e.name}")[0])
    return achados


def localizar(con, acervo: str, ident: dict, uf: str | None = None) -> list[dict]:
    """Candidatos (dicts com as colunas de `normas`), melhores primeiro."""
    uf = uf or ident.get("uf")
    achados: list[dict] = []
    if con is not None:
        if ident["tipo"] == "cf":
            sql, par = "SELECT * FROM normas WHERE caminho='constituicao.md'", []
        else:
            sql = "SELECT * FROM normas WHERE tipo_chave=? AND numero_norm=?"
            par = [ident["tipo"], ident["numero"]]
            if ident["anos"]:
                sql += " AND ano IN (%s)" % ",".join("?" * len(ident["anos"]))
                par += ident["anos"]
            if uf:
                sql += " AND uf=?"
                par.append(uf)
            if ident.get("esfera"):
                sql += " AND esfera=?"
                par.append(ident["esfera"])
            sql += " ORDER BY (esfera='federal') DESC, data DESC LIMIT 20"
        achados = [dict(r) for r in con.execute(sql, par)]
    if not achados and not uf and ident.get("esfera") in (None, "federal"):
        achados = _fs_localizar(acervo, ident)
    return achados


def ler_corpo(acervo: str, rel: str) -> tuple[dict, str]:
    with open(caminho_em(acervo, rel), "rb") as f:
        texto = f.read().decode("utf-8", errors="replace")
    return parse_front_matter(texto)


# ---------------------------------------------------------------- artigos
_ART = (r"[ \t]*(?:#{{1,6}}[ \t]+)?{negrito}[ \t]*(?i:art)(?:igo)?\.?[ \t]*"
        r"(?P<num>\d{{1,3}}(?:\.\d{{3}})+|\d+)"
        r"[ \t]*(?:º|°|o(?![a-zà-ÿ]))?"
        r"(?:[-–—](?P<suf>[A-Z]{{1,2}})(?![A-Za-zÀ-ÿ])|(?P<suf2>[A-Z])(?![A-Za-zÀ-ÿ0-9]))?")
_RE_ART_ESTRITO = re.compile(_ART.format(negrito=r"(?:\*\*|__)"))
_RE_ART_RELAXADO = re.compile(_ART.format(negrito=r"(?:\*\*|__)?"))
_RE_ESTRUTURA = re.compile(
    r"[ \t]*(?:#{1,6}[ \t]+|\*\*[ \t]*(?:LIVRO|T[ÍI]TULO|CAP[ÍI]TULO|SE[ÇC][ÃA]O|SUBSE[ÇC][ÃA]O|PARTE|ANEXO)\b)")


def normalizar_artigo(valor) -> tuple[int, str] | None:
    """'95' -> (95,''); '95-A'/'95A'/'95 a' -> (95,'A'); '1º' -> (1,''); '1.045' -> (1045,'')."""
    t = sem_acento(str(valor)).strip().replace("°", "o")
    t = re.sub(r"^art(igo)?\.?\s*", "", t)
    m = re.fullmatch(r"(\d{1,3}(?:\.\d{3})+|\d+)\s*(?:o)?\s*(?:[-–—.\s]*([a-z]{1,2}))?\s*\.?", t)
    if not m:
        return None
    return int(m.group(1).replace(".", "")), (m.group(2) or "").upper()


def extrair_artigo(corpo: str, artigo) -> dict | None:
    """Texto do artigo, do marcador até o próximo artigo/título. '95' e '95-A' são distintos.

    Devolve {'texto', 'ocorrencias', 'linha'} ou None se não achar.
    """
    alvo = normalizar_artigo(artigo)
    if not alvo:
        return None
    estrito = bool(re.search(r"^[ \t]*(?:#{1,6}[ \t]+)?(?:\*\*|__)[ \t]*(?i:art)", corpo, re.M))
    rx = _RE_ART_ESTRITO if estrito else _RE_ART_RELAXADO
    linhas = corpo.splitlines()
    achados = []
    for i, linha in enumerate(linhas):
        m = rx.match(linha)
        if m and (int(m.group("num").replace(".", "")), (m.group("suf") or m.group("suf2") or "").upper()) == alvo:
            achados.append(i)
    if not achados:
        return None
    i0 = achados[0]
    fim = len(linhas)
    for j in range(i0 + 1, len(linhas)):
        if rx.match(linhas[j]) or _RE_ESTRUTURA.match(linhas[j]):
            fim = j
            break
    texto = "\n".join(linhas[i0:fim]).strip()
    return {"texto": texto, "ocorrencias": len(achados), "linha": i0 + 1}


# ---------------------------------------------------------------- súmulas
_SUMULA_PASTAS = {  # tribunal -> (pasta, prefixo do arquivo, tipo_chave, tribunal no front matter)
    "stj": ("jurisprudencia/stj/sumulas", "sumula", "sumula", "STJ"),
    "stf": ("jurisprudencia/stf/sumulas", "sumula", "sumula", "STF"),
    "sv": ("jurisprudencia/stf/sumulas-vinculantes", "sumula-vinculante", "sv", "STF"),
    "tst": ("jurisprudencia/tst/sumulas", "sumula", "sumula", "TST"),
    "tnu": ("jurisprudencia/tnu/sumulas", "sumula", "sumula", "TNU"),
    "tjpr": ("jurisprudencia/tjpr/sumulas", "sumula", "sumula", "TJPR"),
    "trf4": ("jurisprudencia/trf4/sumulas", "sumula", "sumula", "TRF4"),
}
_SUMULA_ALIAS = {"sumula vinculante": "sv", "vinculante": "sv", "stf sv": "sv", "tribunal superior do trabalho": "tst"}
_RE_CORTE_SUMULA = re.compile(
    r"^(?:Fonte(?: de Publica[çc][ãa]o)?|Refer[êe]ncias? Legislativas?|Excerto|Precedentes|Indexa[çc][ãa]o|"
    r"Legisla[çc][ãa]o)\b|^#{1,3}[ \t]*Hist[óo]rico\b|^#{1,3}[ \t]*Registro original|^```", re.I | re.M)


def localizar_sumula(con, acervo: str, tribunal: str, numero: str) -> dict | None:
    trib = sem_acento(tribunal).strip()
    trib = _SUMULA_ALIAS.get(trib, trib)
    n = re.sub(r"\D", "", str(numero)).lstrip("0")
    if trib not in _SUMULA_PASTAS or not n:
        return None
    pasta, pref, tc, nome_trib = _SUMULA_PASTAS[trib]
    rel = f"{pasta}/{pref}-{n}.md"
    if os.path.isfile(caminho_em(acervo, rel)):
        return ler_registro(acervo, rel)[0]
    if con is not None:
        r = con.execute("SELECT * FROM normas WHERE tipo_chave=? AND numero_norm=? AND upper(tribunal)=? LIMIT 1",
                        (tc, n, nome_trib)).fetchone()
        if r:
            return dict(r)
    return None


def aviso_situacao(r: dict) -> str:
    """Alerta para texto cancelado/revogado ou com redação alterada ('' se não houver o que avisar)."""
    sit = (r.get("situacao") or "").strip()
    if r.get("revogada"):
        return "ATENÇÃO, NÃO VIGENTE: " + (sit or "consta como cancelada ou revogada")
    if sit and sem_acento(sit) not in ("vigente", "em vigor", "aprovado"):
        return "Situação: " + sit
    return ""


def resumir_sumula(corpo: str) -> str:
    """Enunciado e dados essenciais (corta em Fonte/Referências/Excerto...)."""
    texto = corpo.strip()
    if texto.startswith("#"):                       # o título já é impresso à parte
        texto = texto.split("\n", 1)[1].strip() if "\n" in texto else ""
    m = _RE_CORTE_SUMULA.search(texto)
    if m:
        texto = texto[:m.start()].rstrip()
    return re.sub(r"\n{3,}", "\n\n", texto)


# ---------------------------------------------------------------- busca
_STOP = {"de", "da", "do", "das", "dos", "a", "o", "as", "os", "e", "em", "no", "na", "nos", "nas",
         "para", "por", "com", "um", "uma", "ao", "aos", "que"}


def _partes(q: str) -> list[list[str]]:
    """Consulta -> lista de frases (cada frase = lista de termos sem acento). Aspas = frase."""
    saida = []
    for frase, solto in re.findall(r'"([^"]+)"|(\S+)', q):
        termos = re.findall(r"\w+", sem_acento(frase or solto))
        if termos:
            saida.append(termos)
    return saida


def montar_fts(q: str, modo: str = "and") -> str | None:
    partes = _partes(q)
    uteis = [p for p in partes if not (len(p) == 1 and p[0] in _STOP)] or partes
    if not uteis:
        return None
    frases = ['"%s"' % " ".join(p) for p in uteis]
    return (" OR " if modo == "or" else " ").join(frases)


def buscar(con, q: str, tipo: str | None = None, uf: str | None = None, desde: int | None = None,
           tribunal: str | None = None, limite: int = 10) -> list[dict]:
    filtros, par_f = [], []
    if tipo:
        chave = resolver_tipo(tipo) or _slug(tipo)
        filtros.append("(n.tipo_chave=? OR n.tipo_chave=?)")
        par_f += [chave, _slug(tipo)]
    if uf:
        filtros.append("n.uf=?")
        par_f.append(uf.upper())
    if tribunal:
        filtros.append("upper(n.tribunal)=?")
        par_f.append(tribunal.upper())
    if desde:
        filtros.append("n.ano>=?")
        par_f.append(int(desde))
    where = "".join(" AND " + f for f in filtros)
    sql = ("SELECT n.caminho, n.titulo, n.tipo, n.numero, n.ano, n.uf, n.tribunal, n.ementa, n.resumo, "
           "n.revogada, bm25(normas_fts, 3.0, 2.0, 1.0) AS rank FROM normas_fts "
           "JOIN normas n ON n.id = normas_fts.rowid WHERE normas_fts MATCH ?" + where +
           " ORDER BY rank LIMIT ?")
    for modo in ("and", "or"):
        m = montar_fts(q, modo)
        if not m:
            return []
        linhas = [dict(r) for r in con.execute(sql, [m] + par_f + [limite])]
        if len(linhas) >= min(limite, 3) or modo == "or" or len(_partes(q)) < 2:
            return linhas
    return linhas


_BASES = {}
for _i in range(0xC0, 0x180):
    _b = sem_acento(chr(_i))
    if len(_b) == 1 and _b.isalpha():
        _BASES.setdefault(_b, []).append(chr(_i))


def regex_termo(termo: str) -> str:
    """Regex que ignora maiúsculas/acentos para um termo já sem acento."""
    out = []
    for c in termo:
        if c in _BASES:
            out.append("[" + c + "".join(_BASES[c]) + "]")
        else:
            out.append(re.escape(c))
    return "".join(out)


def trecho(texto: str, partes: list[list[str]], largura: int = 110) -> str:
    """Trecho do texto em torno da melhor ocorrência (frase inteira, senão primeiro termo)."""
    candidatos = [r"\W+".join(regex_termo(t) for t in p) for p in partes if len(p) > 1]
    candidatos += [regex_termo(t) for p in partes for t in p if t not in _STOP]
    for rx in candidatos:
        m = re.search(rx, texto, re.I)
        if m:
            ini, fim = max(0, m.start() - largura), min(len(texto), m.end() + largura)
            frag = re.sub(r"\s+", " ", texto[ini:fim]).replace("**", "").strip()
            return ("…" if ini else "") + frag + ("…" if fim < len(texto) else "")
    return ""


def buscar_texto(con, acervo: str, q: str, limite: int = 5, tipo: str | None = None,
                 uf: str | None = None, desde: int | None = None) -> list[dict]:
    filtros, par_f = [], []
    if tipo:
        filtros.append("(n.tipo_chave=? OR n.tipo_chave=?)")
        par_f += [resolver_tipo(tipo) or _slug(tipo), _slug(tipo)]
    if uf:
        filtros.append("n.uf=?")
        par_f.append(uf.upper())
    if desde:
        filtros.append("n.ano>=?")
        par_f.append(int(desde))
    where = "".join(" AND " + f for f in filtros)
    sql = ("SELECT n.caminho, n.titulo, n.tipo, n.ano, n.fonte, bm25(corpo_fts) AS rank FROM corpo_fts "
           "JOIN normas n ON n.id = corpo_fts.rowid WHERE corpo_fts MATCH ?" + where + " ORDER BY rank LIMIT ?")
    linhas = []
    for modo in ("and", "or"):
        m = montar_fts(q, modo)
        if not m:
            return []
        linhas = [dict(r) for r in con.execute(sql, [m] + par_f + [limite])]
        if linhas or len(_partes(q)) < 2:
            break
    partes = _partes(q)
    for r in linhas:
        try:
            _, corpo = ler_corpo(acervo, r["caminho"])
            r["trecho"] = trecho(corpo, partes)
        except OSError:
            r["trecho"] = ""
    return linhas
