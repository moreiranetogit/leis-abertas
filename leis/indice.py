#!/usr/bin/env python3
"""Construção do índice SQLite do acervo de legislação (leis-abertas, Fase 1).

Só biblioteca padrão (Python 3.11+). Execução, a partir da pasta do projeto:

    python -I leis\\indice.py                        # metadados + FTS5 (título/ementa/resumo)
    python -I leis\\indice.py --com-texto            # inclui o corpo (FTS5 sem cópia do texto)
    python -I leis\\indice.py --so jurisprudencia    # só uma subárvore
    python -I leis indexar ...                       # mesma coisa, pelo CLI

Decisões de projeto:
  * Listagem por os.scandir (≈6 s para ~277 mil arquivos). `git ls-files` não é
    usado: neste repositório (sparse index + caminho inválido no Windows) ele aborta.
  * Só os primeiros 8 KB de cada arquivo são lidos (front matter + início do texto),
    exceto com --com-texto.
  * Tabela `normas` + FTS5 de conteúdo externo (`content='normas'`): não duplica texto.
  * Corpo: FTS5 "contentless" (`content=''`): guarda só o índice invertido, sem cópia
    do texto; trechos são recuperados lendo o arquivo do acervo.
  * Incremental: compara (tamanho, mtime) e só relê o que mudou; remove o que sumiu.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
import time
import unicodedata
from collections import deque
from concurrent.futures import ThreadPoolExecutor

RAIZ_PROJETO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PADRAO = os.path.join(RAIZ_PROJETO, "dados", "indice.sqlite")


ARQ_SUBSTITUI = "_substitui.txt"


def lista_acervos(acervo: str) -> list[str]:
    """"A;B" (separador do sistema: ';' no Windows, ':' nos demais) -> [A, B], em ordem de prioridade."""
    return [os.path.abspath(p) for p in acervo.split(os.pathsep) if p.strip()]


def _substituidos(raiz: str) -> tuple[str, ...]:
    """Pastas em que este acervo vale sozinho, escondendo as dos acervos seguintes (arquivo _substitui.txt)."""
    try:
        with open(os.path.join(raiz, ARQ_SUBSTITUI), encoding="utf-8-sig") as f:
            return tuple(x.strip().strip("/") for x in f if x.strip() and not x.lstrip().startswith("#"))
    except OSError:
        return ()


def _coberto(rel: str, prefixos) -> bool:
    return any(rel == p or rel.startswith(p + "/") for p in prefixos)


def caminho_em(acervo: str, rel: str) -> str:
    """Caminho real de `rel` no acervo de maior prioridade que o tem (no 1º acervo, se nenhum tiver)."""
    raizes = lista_acervos(acervo)
    if len(raizes) == 1:
        return os.path.join(raizes[0], rel)
    for raiz in raizes:
        p = os.path.join(raiz, rel)
        if os.path.exists(p):
            return p
        if _coberto(rel, _substituidos(raiz)):
            return p
    return os.path.join(raizes[0], rel)


def acervo_padrao(db: str = DB_PADRAO) -> str:
    """Acervo usado quando não há --acervo nem $LEIS_ACERVO.

    É a pasta de onde o índice foi construído; sem índice, a pasta `leis-abertas-acervo`
    ao lado do projeto.
    """
    if os.path.isfile(db):
        try:
            con = sqlite3.connect(db)
            try:
                linha = con.execute("SELECT valor FROM meta WHERE chave = 'acervo'").fetchone()
            finally:
                con.close()
            if linha and all(os.path.isdir(p) for p in lista_acervos(linha[0])):
                return linha[0]
        except sqlite3.Error:
            pass
    return os.path.join(os.path.dirname(RAIZ_PROJETO), "leis-abertas-acervo")


ACERVO_PADRAO = acervo_padrao(os.environ.get("LEIS_DB", DB_PADRAO))
ESQUEMA = 3
RAIZES = ("federal", "estaduais", "municipais", "jurisprudencia", "tratados", "reguladores")
ARQUIVOS_RAIZ = ("constituicao.md",)
CONTENTLESS_DELETE = sqlite3.sqlite_version_info >= (3, 43, 0)

COLUNAS = (
    "id", "caminho", "titulo", "tipo", "tipo_chave", "numero", "numero_norm", "ano", "data",
    "esfera", "uf", "tribunal", "ementa", "resumo", "situacao", "revogada", "versao_texto",
    "fonte", "baixado_em", "tem_corpo", "tamanho", "mtime_ns",
)

DDL = """
CREATE TABLE normas (
    id INTEGER PRIMARY KEY,
    caminho TEXT NOT NULL UNIQUE,      -- relativo ao acervo, separador '/'
    titulo TEXT NOT NULL DEFAULT '',
    tipo TEXT,                         -- como no front matter ("Lei Ordinária", "Súmula"...)
    tipo_chave TEXT,                   -- lei, lc, dl, decreto, dlg, mp, ec, ld, sumula, sv...
    numero TEXT,
    numero_norm TEXT,                  -- número sem pontos, minúsculo ("4504", "2200-2")
    ano INTEGER,
    data TEXT,
    esfera TEXT,                       -- federal, estadual, municipal, jurisprudencia...
    uf TEXT,
    tribunal TEXT,
    ementa TEXT NOT NULL DEFAULT '',   -- do front matter
    resumo TEXT NOT NULL DEFAULT '',   -- início do corpo, quando não há ementa
    situacao TEXT,
    revogada INTEGER,                  -- 1 sim, 0 não, NULL desconhecido
    versao_texto TEXT,
    fonte TEXT,
    baixado_em TEXT,
    tem_corpo INTEGER NOT NULL DEFAULT 0,
    tamanho INTEGER,
    mtime_ns INTEGER
);
CREATE VIRTUAL TABLE normas_fts USING fts5(
    titulo, ementa, resumo,
    content='normas', content_rowid='id',
    tokenize='unicode61 remove_diacritics 2'
);
CREATE TABLE meta (chave TEXT PRIMARY KEY, valor TEXT);
"""
DDL_INDICES = """
CREATE INDEX IF NOT EXISTS ix_normas_ident ON normas(tipo_chave, numero_norm, ano);
CREATE INDEX IF NOT EXISTS ix_normas_trib ON normas(tribunal, tipo_chave, numero_norm);
CREATE INDEX IF NOT EXISTS ix_normas_ano ON normas(ano);
"""
DDL_CORPO = ("CREATE VIRTUAL TABLE IF NOT EXISTS corpo_fts USING fts5(texto, content='', "
             "{extra}tokenize='unicode61 remove_diacritics 2')")

SQL_INSERIR = "INSERT INTO normas (%s) VALUES (%s)" % (
    ", ".join(COLUNAS), ", ".join("?" * len(COLUNAS)))


# --------------------------------------------------------------------------- util
def sem_acento(s: str) -> str:
    """Minúsculas, sem acentos (NFKD) — usado em comparações e chaves."""
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)).lower()


def fmt_n(n: float) -> str:
    return f"{int(n):,}".replace(",", ".")


def fmt_t(seg: float) -> str:
    seg = int(seg)
    return f"{seg // 60}m{seg % 60:02d}s" if seg >= 60 else f"{seg}s"


# ------------------------------------------------------- parser de front matter
_RE_FIM_FM = re.compile(r"^---[ \t]*\r?$", re.M)
_RE_CHAVE = re.compile(r"^([A-Za-z_][\w-]*)[ \t]*:[ \t]*(.*?)[ \t]*$")
_BLOCOS = {"|", ">", "|-", ">-", "|+", ">+"}


def _valor(bruto: str):
    v = bruto.strip()
    if not v:
        return ""
    if v[0] == '"':
        try:
            return json.loads(v)
        except ValueError:
            return v[1:-1].replace('\\"', '"') if v.endswith('"') and len(v) > 1 else v.strip('"')
    if v[0] == "'":
        return v[1:-1].replace("''", "'") if v.endswith("'") and len(v) > 1 else v.strip("'")
    v = re.sub(r"\s+#.*$", "", v)
    baixo = v.lower()
    if baixo in ("true", "yes"):
        return True
    if baixo in ("false", "no"):
        return False
    if baixo in ("null", "~"):
        return None
    return v


def parse_front_matter(texto: str) -> tuple[dict, str]:
    """Lê o cabeçalho YAML simples (chave: valor). Tolerante: nunca levanta exceção.

    Devolve (meta, corpo). Sem cabeçalho válido: ({}, texto).
    """
    if texto.startswith("\ufeff"):
        texto = texto[1:]
    if not (texto.startswith("---\n") or texto.startswith("---\r\n")):
        return {}, texto
    fim = _RE_FIM_FM.search(texto, 3)
    if not fim:
        return {}, texto
    bloco = texto[texto.index("\n") + 1:fim.start()]
    corpo = texto[fim.end():]
    if corpo.startswith("\r\n"):
        corpo = corpo[2:]
    elif corpo.startswith("\n"):
        corpo = corpo[1:]
    meta: dict = {}
    chave = None
    for linha in bloco.splitlines():
        if not linha.strip() or linha.lstrip().startswith("#"):
            continue
        if linha[0] in " \t-" and chave is not None:          # continuação de bloco/lista
            extra = linha.strip()
            sep = " "
            if extra.startswith("- "):
                extra, sep = extra[2:].strip(), "; "
            atual = meta.get(chave)
            meta[chave] = (str(atual) + sep + extra) if atual else extra
            continue
        m = _RE_CHAVE.match(linha)
        if not m:
            continue
        chave, bruto = m.group(1), m.group(2)
        meta[chave] = "" if bruto in _BLOCOS else _valor(bruto)
    return meta, corpo


# ------------------------------------------------------------- derivação de campos
_PASTAS = {
    "leis-ordinarias": "lei", "leis-complementares": "lc", "decretos-lei": "dl",
    "decretos": "decreto", "decretos-legislativos": "dlg", "medidas-provisorias": "mp",
    "emendas-constitucionais": "ec", "leis-delegadas": "ld", "leis-constitucionais": "lcons",
    "resolucoes-senado": "res-senado", "resolucoes-camara": "res-camara",
    "resolucoes-congresso": "res-congresso", "decretos-nao-numerados": "decreto-sn",
}
_TIPOS = {
    "lei ordinaria": "lei", "lei": "lei", "lei complementar": "lc", "decreto-lei": "dl",
    "decreto lei": "dl", "decreto": "decreto", "decreto legislativo": "dlg",
    "medida provisoria": "mp", "emenda constitucional": "ec", "lei delegada": "ld",
    "sumula": "sumula", "sumula vinculante": "sv", "constituicao": "cf",
}
_RE_DATA_NOME = re.compile(r"-(\d{4})-(\d{2})-(\d{2})\.md$")
_RE_H1 = re.compile(r"^#[ \t]+(.+?)[ \t]*$", re.M)
_RE_FONTE_MD = re.compile(r"Fonte:\s*\[[^\]]*\]\((https?://[^)\s]+)\)")
_RE_OBTIDO = re.compile(r"obtido em (\d{4}-\d{2}-\d{2})")


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", sem_acento(s)).strip("-")


def tipo_chave(rel: str, tipo: str) -> str:
    partes = rel.split("/")
    if len(partes) > 1 and partes[0] == "federal" and partes[1] in _PASTAS:
        return _PASTAS[partes[1]]
    t = sem_acento(tipo or "").strip()
    return _TIPOS.get(t) or _slug(t)


def _resumo(corpo: str, limite: int = 400) -> str:
    partes, n = [], 0
    for linha in corpo.splitlines():
        s = linha.strip()
        if not s or s.startswith("#"):
            continue
        s = s.replace("**", "").lstrip("> ").strip()
        if not s:
            continue
        partes.append(s)
        n += len(s) + 1
        if n >= limite:
            break
    return " ".join(partes)[:limite]


def _txt(v) -> str:
    return "" if v is None or isinstance(v, bool) else str(v).strip()


def registro_de_texto(rel: str, texto: str) -> tuple[dict, str]:
    """Monta o registro (colunas de `normas`) a partir do caminho relativo e do texto lido."""
    meta, corpo = parse_front_matter(texto)
    h1 = _RE_H1.search(corpo)
    if rel == "constituicao.md" and not meta:
        meta = {"tipo": "Constituição", "numero": "1988", "data": "1988-10-05",
                "ementa": "Constituição da República Federativa do Brasil de 1988 (texto compilado)."}
    titulo = _txt(meta.get("titulo")) or (h1.group(1) if h1 else os.path.basename(rel)[:-3])
    tipo = _txt(meta.get("tipo"))
    data = _txt(meta.get("data")) or _txt(meta.get("data_publicacao"))
    m_nome = _RE_DATA_NOME.search(rel)
    if not data and m_nome:
        data = "-".join(m_nome.groups())
    ano = None
    for cand in (data[:4], _txt(meta.get("ano")), m_nome.group(1) if m_nome else ""):
        if cand[:4].isdigit():
            ano = int(cand[:4])
            break
    numero = _txt(meta.get("numero"))
    partes = rel.split("/")
    esfera = {"estaduais": "estadual", "municipais": "municipal"}.get(partes[0], partes[0])
    if rel == "constituicao.md":
        esfera = "federal"
    uf = _txt(meta.get("uf"))
    if not uf and partes[0] in ("estaduais", "municipais") and len(partes) > 2 and len(partes[1]) == 2:
        uf = partes[1].upper()
    fonte = _txt(meta.get("fonte"))
    baixado = _txt(meta.get("baixado_em"))
    if not fonte or not baixado:
        cab = corpo[:3000]
        m = _RE_FONTE_MD.search(cab)
        if m and not fonte:
            fonte = m.group(1)
        m = _RE_OBTIDO.search(cab)
        if m and not baixado:
            baixado = m.group(1)
    ementa = _txt(meta.get("ementa"))
    rev = meta.get("revogada")
    reg = {
        "caminho": rel, "titulo": titulo, "tipo": tipo, "tipo_chave": tipo_chave(rel, tipo),
        "numero": numero, "numero_norm": sem_acento(numero).replace(".", "").replace(" ", ""),
        "ano": ano, "data": data, "esfera": esfera, "uf": uf or None,
        "tribunal": _txt(meta.get("tribunal")) or None, "ementa": ementa,
        "resumo": "" if ementa else _resumo(corpo), "situacao": _txt(meta.get("situacao")) or None,
        "revogada": (1 if rev else 0) if isinstance(rev, bool) else None,
        "versao_texto": _txt(meta.get("versao_texto")) or None, "fonte": fonte or None,
        "baixado_em": baixado or None,
    }
    return reg, corpo


def ler_registro(acervo: str, rel: str, com_texto: bool = False) -> tuple[dict, str | None]:
    """Lê um arquivo do acervo e devolve (registro, corpo|None)."""
    caminho = caminho_em(acervo, rel)
    with open(caminho, "rb") as f:
        bruto = f.read() if com_texto else f.read(8192)
    texto = bruto.decode("utf-8", errors="replace")
    if not com_texto and texto.startswith("---") and not _RE_FIM_FM.search(texto, 3):
        with open(caminho, "rb") as f:                           # cabeçalho > 8 KB
            texto = f.read(262144).decode("utf-8", errors="replace")
    reg, corpo = registro_de_texto(rel, texto)
    return reg, (corpo if com_texto else None)


# ------------------------------------------------------------------ listagem
def listar_arquivos(acervo: str, so: str | None = None) -> dict[str, tuple[int, int]]:
    """{caminho_relativo: (tamanho, mtime_ns)} dos .md, já combinando os acervos por prioridade."""
    achados: dict[str, tuple[int, int]] = {}
    escondidos: tuple[str, ...] = ()
    for raiz in lista_acervos(acervo):
        for rel, dados in _listar_um(raiz, so).items():
            if rel not in achados and not _coberto(rel, escondidos):
                achados[rel] = dados
        escondidos += _substituidos(raiz)
    return achados


def _listar_um(acervo: str, so: str | None = None) -> dict[str, tuple[int, int]]:
    """Arquivos .md de uma só pasta de acervo (ignora nomes iniciados por _ ou .)."""
    achados: dict[str, tuple[int, int]] = {}
    so = (so or "").strip("/\\").replace("\\", "/")
    bases = [so] if so else list(ARQUIVOS_RAIZ) + list(RAIZES)
    pilha = []
    for base in bases:
        p = os.path.join(acervo, base)
        if os.path.isdir(p):
            pilha.append(base)
        elif os.path.isfile(p) and base.endswith(".md"):
            st = os.stat(p)
            achados[base] = (st.st_size, st.st_mtime_ns)
    while pilha:
        rel = pilha.pop()
        try:
            with os.scandir(os.path.join(acervo, rel)) as it:
                for e in it:
                    nome = e.name
                    if nome[0] in "_.":
                        continue
                    if e.is_dir(follow_symlinks=False):
                        pilha.append(rel + "/" + nome)
                    elif nome.endswith(".md"):
                        st = e.stat()
                        achados[rel + "/" + nome] = (st.st_size, st.st_mtime_ns)
        except OSError as exc:
            print(f"aviso: não consegui ler {rel}: {exc}", file=sys.stderr)
    return achados


# ------------------------------------------------------------------ construção
def _processar_lote(args):
    acervo, lote, com_texto = args
    saida, erros = [], []
    for rel in lote:
        try:
            saida.append((rel,) + ler_registro(acervo, rel, com_texto))
        except Exception as exc:  # arquivo ilegível não derruba o índice
            erros.append((rel, repr(exc)))
    return saida, erros


def _janela(pool, fn, itens, janela):
    """Submete com janela limitada (controla memória, sobretudo com --com-texto)."""
    fila: deque = deque()
    for x in itens:
        fila.append(pool.submit(fn, x))
        if len(fila) >= janela:
            yield fila.popleft().result()
    while fila:
        yield fila.popleft().result()


def _abrir(db_final: str, reconstruir: bool):
    os.makedirs(os.path.dirname(os.path.abspath(db_final)), exist_ok=True)
    incremental = False
    if not reconstruir and os.path.exists(db_final):
        try:
            con = sqlite3.connect(db_final)
            v = con.execute("SELECT valor FROM meta WHERE chave='esquema'").fetchone()
            if v and int(v[0]) == ESQUEMA:
                incremental = True
            else:
                con.close()
        except sqlite3.Error:
            pass
    if incremental:
        destino = db_final
    else:
        destino = db_final + ".tmp"
        for suf in ("", "-journal", "-wal", "-shm"):
            if os.path.exists(destino + suf):
                os.remove(destino + suf)
        con = sqlite3.connect(destino)
        con.executescript(DDL)
    con.execute("PRAGMA synchronous=OFF")
    con.execute("PRAGMA journal_mode=MEMORY")
    con.execute("PRAGMA temp_store=MEMORY")
    con.execute("PRAGMA cache_size=-262144")
    return con, destino, incremental


def construir(acervo: str = ACERVO_PADRAO, db: str = DB_PADRAO, com_texto: bool = False,
              so: str | None = None, reconstruir: bool = False, threads: int | None = None,
              saida=lambda m: print(m, flush=True)) -> dict:
    """Constrói/atualiza o índice. Devolve estatísticas (dict)."""
    t0 = time.perf_counter()
    raizes = lista_acervos(acervo)
    for raiz in raizes:
        if not os.path.isdir(raiz):
            raise SystemExit(f"Acervo não encontrado: {raiz}")
    acervo = os.pathsep.join(raizes)
    saida(f"Acervo: {acervo}")
    arquivos = listar_arquivos(acervo, so)
    t_lista = time.perf_counter() - t0
    mb = sum(t for t, _ in arquivos.values()) / 1e6
    saida(f"Listagem: {fmt_n(len(arquivos))} arquivos .md ({mb:,.0f} MB) em {t_lista:.1f}s".replace(",", "."))

    con, destino, incremental = _abrir(db, reconstruir)
    existentes = {}
    if incremental:
        prefixo = (so or "").strip("/\\").replace("\\", "/")
        for id_, cam, mt, tam, tc in con.execute("SELECT id, caminho, mtime_ns, tamanho, tem_corpo FROM normas"):
            if not prefixo or cam == prefixo or cam.startswith(prefixo + "/"):
                existentes[cam] = (id_, mt, tam, tc)
    tem_tab_corpo = bool(con.execute("SELECT 1 FROM sqlite_master WHERE name='corpo_fts'").fetchone())

    novos = [c for c, (tam, mt) in arquivos.items()
             if c not in existentes or existentes[c][1:3] != (mt, tam)
             or (com_texto and not existentes[c][3])]
    removidos = [c for c in existentes if c not in arquivos]
    precisa_apagar_corpo = [c for c in novos + removidos if c in existentes and existentes[c][3]]
    if precisa_apagar_corpo and not CONTENTLESS_DELETE:
        saida("SQLite < 3.43: não dá para atualizar o corpo de forma incremental; reconstruindo tudo.")
        con.close()
        return construir(acervo, db, com_texto, so, True, threads, saida)
    saida(f"Modo: {'incremental' if incremental else 'novo'}; a processar: {fmt_n(len(novos))} "
          f"(novos/alterados); a remover: {fmt_n(len(removidos))}; corpo: {'sim' if com_texto else 'não'}")

    if com_texto and not tem_tab_corpo:
        extra = "contentless_delete=1, " if CONTENTLESS_DELETE else ""
        con.execute(DDL_CORPO.format(extra=extra))
        tem_tab_corpo = True

    # remoções (incremental)
    if removidos:
        con.execute("BEGIN")
        for c in removidos:
            id_, _, _, tc = existentes[c]
            linha = con.execute("SELECT titulo, ementa, resumo FROM normas WHERE id=?", (id_,)).fetchone()
            if linha:
                con.execute("INSERT INTO normas_fts(normas_fts, rowid, titulo, ementa, resumo) "
                            "VALUES('delete', ?, ?, ?, ?)", (id_, *linha))
            con.execute("DELETE FROM normas WHERE id=?", (id_,))
            if tc and tem_tab_corpo:
                con.execute("DELETE FROM corpo_fts WHERE rowid=?", (id_,))
        con.execute("COMMIT")

    proximo_id = (con.execute("SELECT COALESCE(MAX(id), 0) FROM normas").fetchone()[0]) + 1
    n_threads = threads or (32 if com_texto else 64)   # gargalo é a latência de leitura em disco frio
    tam_lote = 128 if com_texto else 256
    lotes = [(acervo, novos[i:i + tam_lote], com_texto) for i in range(0, len(novos), tam_lote)]
    feitos, erros, com_corpo = 0, [], 0
    t1 = time.perf_counter()
    ultimo = t1
    with ThreadPoolExecutor(max_workers=n_threads) as pool:
        for regs, errs in _janela(pool, _processar_lote, lotes, n_threads * 2):
            erros.extend(errs)
            con.execute("BEGIN")
            linhas, fts, corpos, apagar_fts = [], [], [], []
            for rel, reg, corpo in regs:
                tam, mt = arquivos[rel]
                antigo = existentes.get(rel)
                if antigo:
                    id_ = antigo[0]
                    if incremental:
                        old = con.execute("SELECT titulo, ementa, resumo FROM normas WHERE id=?", (id_,)).fetchone()
                        if old:
                            con.execute("INSERT INTO normas_fts(normas_fts, rowid, titulo, ementa, resumo) "
                                        "VALUES('delete', ?, ?, ?, ?)", (id_, *old))
                        con.execute("DELETE FROM normas WHERE id=?", (id_,))
                        if antigo[3] and tem_tab_corpo:
                            con.execute("DELETE FROM corpo_fts WHERE rowid=?", (id_,))
                else:
                    id_ = proximo_id
                    proximo_id += 1
                reg.update(id=id_, tem_corpo=1 if corpo is not None else 0, tamanho=tam, mtime_ns=mt)
                linhas.append(tuple(reg[c] for c in COLUNAS))
                if incremental:
                    fts.append((id_, reg["titulo"], reg["ementa"], reg["resumo"]))
                if corpo is not None:
                    corpos.append((id_, corpo))
            con.executemany(SQL_INSERIR, linhas)
            if fts:
                con.executemany("INSERT INTO normas_fts(rowid, titulo, ementa, resumo) VALUES (?, ?, ?, ?)", fts)
            if corpos:
                con.executemany("INSERT INTO corpo_fts(rowid, texto) VALUES (?, ?)", corpos)
                com_corpo += len(corpos)
            con.execute("COMMIT")
            feitos += len(regs) + len(errs)
            agora = time.perf_counter()
            if agora - ultimo >= 5 or feitos == len(novos):
                dec = agora - t1
                taxa = feitos / dec if dec else 0
                eta = (len(novos) - feitos) / taxa if taxa else 0
                saida(f"  {fmt_n(feitos)}/{fmt_n(len(novos))} ({100 * feitos / max(1, len(novos)):.0f}%)  "
                      f"{fmt_n(taxa)} arq/s  decorrido {fmt_t(dec)}  ETA {fmt_t(eta)}")
                ultimo = agora
    t_leitura = time.perf_counter() - t1

    t2 = time.perf_counter()
    if not incremental:
        saida("Montando FTS5 de título/ementa/resumo...")
        con.execute("INSERT INTO normas_fts(normas_fts) VALUES('rebuild')")
    con.executescript(DDL_INDICES)
    total = con.execute("SELECT COUNT(*) FROM normas").fetchone()[0]
    n_corpo = con.execute("SELECT COUNT(*) FROM normas WHERE tem_corpo=1").fetchone()[0]
    meta = {"esquema": str(ESQUEMA), "acervo": acervo, "atualizado_em": time.strftime("%Y-%m-%d %H:%M:%S"),
            "total": str(total), "com_corpo": str(n_corpo), "sqlite": sqlite3.sqlite_version}
    if not incremental:
        meta["parcial"] = so or ""
    con.executemany("INSERT OR REPLACE INTO meta(chave, valor) VALUES (?, ?)", list(meta.items()))
    con.commit()
    con.close()
    if destino != db:
        for suf in ("", "-journal"):
            if os.path.exists(db + suf):
                os.remove(db + suf)
        os.replace(destino, db)
    t_fts = time.perf_counter() - t2
    total_s = time.perf_counter() - t0
    tam_db = os.path.getsize(db) / 1e6
    saida(f"Pronto: {fmt_n(total)} normas no índice ({fmt_n(n_corpo)} com corpo), {len(erros)} erros; "
          f"banco {tam_db:,.0f} MB".replace(",", ".") + f" -> {db}")
    saida(f"Tempos: listagem {t_lista:.1f}s | leitura+inserção {t_leitura:.1f}s | FTS/índices {t_fts:.1f}s "
          f"| total {total_s:.1f}s ({n_threads} threads)")
    for rel, err in erros[:5]:
        saida(f"  erro em {rel}: {err}")
    return {"total": total, "com_corpo": n_corpo, "processados": len(novos), "removidos": len(removidos),
            "erros": len(erros), "segundos": round(total_s, 1), "tamanho_mb": round(tam_db, 1),
            "segundos_listagem": round(t_lista, 1), "segundos_leitura": round(t_leitura, 1),
            "segundos_fts": round(t_fts, 1)}


def configurar_parser(p: argparse.ArgumentParser) -> argparse.ArgumentParser:
    p.add_argument("--acervo", default=os.environ.get("LEIS_ACERVO", ACERVO_PADRAO),
                   help="pasta do acervo, ou várias separadas por '%s', em ordem de prioridade" % os.pathsep)
    p.add_argument("--db", default=os.environ.get("LEIS_DB", DB_PADRAO), help="arquivo SQLite de saída")
    p.add_argument("--com-texto", action="store_true",
                   help="indexa também o corpo (FTS5 sem cópia do texto; bem mais lento e maior)")
    p.add_argument("--so", metavar="PREFIXO", help="só esta subárvore (ex.: jurisprudencia, federal/leis-ordinarias)")
    p.add_argument("--reconstruir", action="store_true", help="ignora o índice existente e refaz do zero")
    p.add_argument("--threads", type=int, help="nº de threads de leitura (padrão: 64; 32 com --com-texto)")
    return p


def main(argv=None) -> int:
    for fluxo in (sys.stdout, sys.stderr):
        try:
            fluxo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    p = configurar_parser(argparse.ArgumentParser(description="Constrói o índice SQLite do acervo."))
    a = p.parse_args(argv)
    construir(a.acervo, a.db, a.com_texto, a.so, a.reconstruir, a.threads,
              saida=lambda m: print(m, flush=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
