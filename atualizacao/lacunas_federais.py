#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Lista as leis federais que existem no índice oficial e faltam no acervo local.

Compara, ano a ano, o índice do Senado Federal (API de dados abertos,
``legislacao/lista``, sem chave) com os arquivos de ``federal/`` do repositório
git do acervo (somente leitura: só roda ``git ls-files`` ou ``git ls-tree``).

Uso (biblioteca padrão apenas; Python 3.11)::

    python -I lacunas_federais.py --de 2024 --ate 2026 --tipos LEI,LCP \
        --saida lacunas-2024-2026.json --relatorio lacunas-2024-2026.md

Tipos aceitos em ``--tipos`` (siglas da API; ver ``legislacao/tiposNorma``):
LEI (lei ordinária, ``LEI-n``), LCP (lei complementar) e MPV (medida provisória).

Casamento: a chave é (tipo, número, ano). O ano do acervo vem da data no nome do
arquivo (``lei-14789-2024-12-28.md``); o da API, do ano consultado. Para os
números presentes nos dois lados, a data também é conferida.

Limites respeitados: no máximo 1 requisição por segundo, User-Agent próprio e
nenhuma escrita dentro do acervo.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

VERSAO = "0.1"
USER_AGENT = "leis-abertas/0.1 (coletor de legislacao; projeto aberto)"
API_LISTA = "https://legis.senado.leg.br/dadosabertos/legislacao/lista"
ACERVO_PADRAO = Path(os.environ.get("LEIS_ACERVO", "").split(os.pathsep)[-1] or Path(__file__).resolve().parents[2] / "leis-abertas-acervo")
INTERVALO_MINIMO = 1.0  # segundos entre inícios de requisição (limite: 1 req/s)
INTERVALO_PADRAO = 1.1

# sigla da API -> (pasta no acervo, prefixo do arquivo, rótulo)
TIPOS: dict[str, tuple[str, str, str]] = {
    "LEI": ("federal/leis-ordinarias", "lei", "Lei ordinária"),
    "LCP": ("federal/leis-complementares", "lcp", "Lei complementar"),
    "MPV": ("federal/medidas-provisorias", "mpv", "Medida provisória"),
}


class ErroApi(RuntimeError):
    """Falha ao consultar ou interpretar a API do Senado."""


class ErroAcervo(RuntimeError):
    """Falha ao listar o acervo local."""


@dataclass(frozen=True)
class NormaApi:
    id: str
    numero: int
    data: str  # AAAA-MM-DD
    ementa: str
    norma: str
    nome: str
    tipo_api: str


@dataclass(frozen=True)
class ArquivoLocal:
    caminho: str
    numero: int
    data: str  # AAAA-MM-DD


# --------------------------------------------------------------------------- API

_ultima_requisicao = 0.0


def _esperar(intervalo: float) -> None:
    """Garante o espaçamento mínimo entre duas requisições."""
    global _ultima_requisicao
    falta = _ultima_requisicao + max(intervalo, INTERVALO_MINIMO) - time.monotonic()
    if falta > 0:
        time.sleep(falta)
    _ultima_requisicao = time.monotonic()


def _requisitar(url: str, intervalo: float, timeout: float, tentativas: int) -> bytes:
    ultimo = "sem tentativas"
    for n in range(1, tentativas + 1):
        _esperar(intervalo)
        req = urllib.request.Request(
            url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            ultimo = f"HTTP {e.code}"
            if e.code not in (429, 500, 502, 503, 504):
                raise ErroApi(f"{ultimo} em {url}") from e
            espera = e.headers.get("Retry-After", "")
            time.sleep(int(espera) if espera.isdigit() else 2 ** n)
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            ultimo = repr(e)
            time.sleep(2 ** n)
    raise ErroApi(f"Falha após {tentativas} tentativas ({ultimo}) em {url}")


def extrair_documentos(corpo: bytes, url: str = "") -> tuple[list[dict], str]:
    """Devolve (lista de documentos, versão do conjunto de dados) de uma resposta.

    A API devolve ``documentos`` como dict com ``documento`` (lista) quando há
    resultados e como string vazia quando não há nenhum (inclusive para sigla
    inexistente). Um único resultado pode vir como dict em vez de lista.
    """
    try:
        dados = json.loads(corpo.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ErroApi(f"Resposta não é JSON válido ({e}) em {url}") from e
    lista = dados.get("ListaDocumento") if isinstance(dados, dict) else None
    if not isinstance(lista, dict):
        raise ErroApi(f"Formato inesperado (sem ListaDocumento) em {url}")
    versao = str((lista.get("Metadados") or {}).get("Versao", ""))
    docs = lista.get("documentos")
    if docs in (None, "", [], {}):
        return [], versao
    itens = docs.get("documento") if isinstance(docs, dict) else docs
    if itens in (None, "", [], {}):
        return [], versao
    if isinstance(itens, dict):
        itens = [itens]
    if not isinstance(itens, list) or not all(isinstance(i, dict) for i in itens):
        raise ErroApi(f"Formato inesperado em 'documento' em {url}")
    return itens, versao


def _data_iso(doc: dict) -> str | None:
    m = re.fullmatch(r"\s*(\d{2})/(\d{2})/(\d{4})\s*", doc.get("dataassinatura") or "")
    if m:
        try:
            return dt.date(int(m[3]), int(m[2]), int(m[1])).isoformat()
        except ValueError:
            pass
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})\s*$", doc.get("norma") or "")
    if m:
        try:
            return dt.date(int(m[1]), int(m[2]), int(m[3])).isoformat()
        except ValueError:
            pass
    return None


def normalizar(docs: list[dict]) -> tuple[list[NormaApi], list[dict]]:
    """Converte os documentos brutos; os sem número ou data vão para ``descartados``."""
    normas: list[NormaApi] = []
    descartados: list[dict] = []
    for d in docs:
        digitos = re.sub(r"\D", "", str(d.get("numero") or ""))
        data = _data_iso(d)
        if not digitos or data is None:
            descartados.append(
                {"id": d.get("id"), "tipo": d.get("tipo"), "numero": d.get("numero"),
                 "norma": d.get("norma"), "motivo": "sem número ou sem data"}
            )
            continue
        normas.append(
            NormaApi(
                id=str(d.get("id") or ""),
                numero=int(digitos),
                data=data,
                ementa=re.sub(r"\s+", " ", d.get("ementa") or "").strip(),
                norma=str(d.get("norma") or ""),
                nome=str(d.get("normaNome") or ""),
                tipo_api=str(d.get("tipo") or ""),
            )
        )
    return normas, descartados


def consultar_api(tipo: str, ano: int, intervalo: float, timeout: float,
                  tentativas: int) -> tuple[list[dict], dict]:
    url = API_LISTA + "?" + urllib.parse.urlencode({"tipo": tipo, "ano": ano})
    corpo = _requisitar(url, intervalo, timeout, tentativas)
    docs, versao = extrair_documentos(corpo, url)
    return docs, {"tipo": tipo, "ano": ano, "url": url, "itens": len(docs), "versao_api": versao}


# ------------------------------------------------------------------------ acervo

def _git(repo: Path, args: list[str]) -> subprocess.CompletedProcess:
    exe = shutil.which("git")
    if not exe:
        raise ErroAcervo("git não encontrado no PATH")
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0")  # nunca grava no repositório
    return subprocess.run([exe, "-C", str(repo), *args], capture_output=True, env=env, timeout=300)


def listar_acervo(repo: Path, pastas: list[str], modo: str) -> tuple[list[str], str, list[str]]:
    """Lista os caminhos versionados nas ``pastas``. Devolve (caminhos, método, avisos)."""
    if not repo.is_dir():
        raise ErroAcervo(f"Acervo não encontrado: {repo}")
    avisos: list[str] = []
    metodos = {
        "ls-files": ["ls-files", "-z", "--", *pastas],
        "ls-tree": ["ls-tree", "-r", "-z", "--name-only", "HEAD", "--", *pastas],
    }
    ordem = ["ls-files", "ls-tree"] if modo == "auto" else [modo]
    for metodo in ordem:
        proc = _git(repo, metodos[metodo])
        if proc.returncode == 0 and proc.stdout:
            saida = proc.stdout.decode("utf-8", "surrogateescape")
            return [c for c in saida.split("\0") if c], metodo, avisos
        erro = proc.stderr.decode("utf-8", "replace").strip().splitlines()
        ultima = next((x for x in reversed(erro) if x.startswith(("error", "fatal"))), "")
        avisos.append(
            f"git {metodo} falhou ou veio vazio (código {proc.returncode}): {ultima or 'sem mensagem'}"
        )
    raise ErroAcervo("Não foi possível listar o acervo. " + " | ".join(avisos))


def indexar_acervo(caminhos: list[str], tipos: list[str]) -> tuple[dict, dict]:
    """Agrupa os arquivos por tipo e ano. Devolve (índice, estatísticas)."""
    indice: dict[str, dict[int, dict[int, list[ArquivoLocal]]]] = {t: {} for t in tipos}
    estat = {t: {"sem_numero": {}, "fora_do_padrao": []} for t in tipos}
    for t in tipos:
        pasta, prefixo, _ = TIPOS[t]
        reg = re.compile(
            rf"^{re.escape(pasta)}/(\d{{4}})/{re.escape(prefixo)}-(\d+)-(\d{{4}})-(\d{{2}})-(\d{{2}})\.md$"
        )
        reg_sn = re.compile(rf"^{re.escape(pasta)}/(\d{{4}})/{re.escape(prefixo)}-sn-")
        for c in caminhos:
            if not c.startswith(pasta + "/"):
                continue
            m = reg.match(c)
            if m:
                try:
                    data = dt.date(int(m[3]), int(m[4]), int(m[5])).isoformat()
                except ValueError:
                    estat[t]["fora_do_padrao"].append(c)
                    continue
                ano = int(m[3])
                indice[t].setdefault(ano, {}).setdefault(int(m[2]), []).append(
                    ArquivoLocal(c, int(m[2]), data)
                )
            elif (msn := reg_sn.match(c)):
                a = int(msn[1])
                estat[t]["sem_numero"][a] = estat[t]["sem_numero"].get(a, 0) + 1
            else:
                estat[t]["fora_do_padrao"].append(c)
    return indice, estat


# ---------------------------------------------------------------------- comparação

def comparar(tipo: str, ano: int, normas: list[NormaApi], descartados: list[dict],
             local_ano: dict[int, list[ArquivoLocal]], sem_numero_local: int) -> dict:
    pasta, prefixo, _ = TIPOS[tipo]
    api: dict[int, NormaApi] = {}
    repetidos: list[int] = []
    for n in normas:
        if n.numero in api:
            repetidos.append(n.numero)
        else:
            api[n.numero] = n
    faltantes = [api[n] for n in sorted(api) if n not in local_ano]
    comuns = [n for n in sorted(api) if n in local_ano]
    extras = [
        {"numero": n, "datas": sorted({a.data for a in local_ano[n]}),
         "arquivos": [a.caminho for a in local_ano[n]]}
        for n in sorted(local_ano) if n not in api
    ]
    divergencias = []
    for n in comuns:
        datas = {a.data for a in local_ano[n]}
        if api[n].data not in datas:
            divergencias.append({"numero": n, "data_api": api[n].data, "datas_acervo": sorted(datas),
                                 "arquivos": [a.caminho for a in local_ano[n]]})
    return {
        "tipo": tipo,
        "ano": ano,
        "api_total": len(normas) + len(descartados),
        "api_numeros_unicos": len(api),
        "api_sem_numero_ou_data": descartados,
        "api_numeros_repetidos": sorted(set(repetidos)),
        "acervo_total": sum(len(v) for v in local_ano.values()),
        "acervo_numeros_unicos": len(local_ano),
        "acervo_numeros_repetidos": sorted(n for n, v in local_ano.items() if len(v) > 1),
        "acervo_sem_numero": sem_numero_local,
        "presentes": len(comuns),
        "faltantes_qtd": len(faltantes),
        "extras_qtd": len(extras),
        "faltantes": [
            {"numero": n.numero, "data": n.data, "ementa": n.ementa, "id": n.id,
             "norma": n.norma, "nome": n.nome, "tipo_api": n.tipo_api,
             "arquivo_esperado": f"{pasta}/{ano}/{prefixo}-{n.numero}-{n.data}.md"}
            for n in faltantes
        ],
        "extras_no_acervo": extras,
        "divergencias_data": divergencias,
    }


# ----------------------------------------------------------------------- relatório

def _num(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _br(iso: str) -> str:
    a, m, d = iso.split("-")
    return f"{d}/{m}/{a}"


def _cel(texto: str, limite: int | None = None) -> str:
    t = re.sub(r"\s+", " ", texto or "").strip().replace("\\", "\\\\").replace("|", "\\|")
    if limite and len(t) > limite:
        t = t[: limite - 1].rstrip() + "…"
    return t


def _chave_versao(v: str) -> tuple[int, str]:
    """Ordena 'dd/mm/aaaa hh:mm:ss' cronologicamente; o que não casar vai para o fim."""
    try:
        return 0, dt.datetime.strptime(v, "%d/%m/%Y %H:%M:%S").isoformat()
    except ValueError:
        return 1, v


def gerar_relatorio(res: dict) -> str:
    p = res["parametros"]
    rot = {t: TIPOS[t][2] for t in p["tipos"]}
    L: list[str] = []
    L.append(f"# Lacunas do acervo federal, {p['de']} a {p['ate']}")
    L.append("")
    L.append(f"Gerado em {res['gerado_em']} por `lacunas_federais.py` v{VERSAO}. "
             f"Tipos: {', '.join(f'{t} ({rot[t].lower()})' for t in p['tipos'])}.")
    L.append("")
    L.append("Compara o índice oficial do Senado Federal (API de dados abertos, "
             "`legislacao/lista`) com os arquivos de `federal/` do acervo local, que foi "
             "apenas lido. A chave de comparação é tipo, número e ano.")
    L.append("")
    L.append("## Resumo por ano")
    L.append("")
    L.append("| Tipo | Ano | Na API | No acervo | Presentes | Faltantes | Só no acervo | Data divergente |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    tot: dict[str, list[int]] = {t: [0] * 6 for t in p["tipos"]}
    for a in res["anos"]:
        L.append(f"| {a['tipo']} | {a['ano']} | {a['api_numeros_unicos']} | {a['acervo_numeros_unicos']} | "
                 f"{a['presentes']} | {a['faltantes_qtd']} | {a['extras_qtd']} | {len(a['divergencias_data'])} |")
        v = tot[a["tipo"]]
        for i, k in enumerate(("api_numeros_unicos", "acervo_numeros_unicos", "presentes",
                               "faltantes_qtd", "extras_qtd")):
            v[i] += a[k]
        v[5] += len(a["divergencias_data"])
    for t, v in tot.items():
        L.append(f"| **{t}** | **total** | **{v[0]}** | **{v[1]}** | **{v[2]}** | **{v[3]}** | **{v[4]}** | **{v[5]}** |")
    L.append("")
    rec = res["faltantes_mais_recentes"]
    L.append("## Faltantes mais recentes")
    L.append("")
    if not rec:
        L.append("Nenhuma norma do índice deixou de constar no acervo.")
    else:
        L.append("| Tipo | Número | Data | Ementa |")
        L.append("|---|---:|---|---|")
        for f in rec:
            L.append(f"| {f['tipo']} | {_num(f['numero'])} | {_br(f['data'])} | {_cel(f['ementa'], 400)} |")
    L.append("")
    L.append("## Faltantes por tipo e ano")
    for a in res["anos"]:
        L.append("")
        titulo = f"### {rot[a['tipo']]} ({a['tipo']}), {a['ano']}"
        if not a["faltantes"]:
            L.append(f"{titulo}: nenhuma faltante ({a['api_numeros_unicos']} na API, "
                     f"{a['presentes']} presentes no acervo).")
            continue
        L.append(f"{titulo}: {a['faltantes_qtd']} faltante(s) de {a['api_numeros_unicos']} na API")
        L.append("")
        L.append("| Número | Data | Ementa |")
        L.append("|---:|---|---|")
        for f in a["faltantes"]:
            L.append(f"| {_num(f['numero'])} | {_br(f['data'])} | {_cel(f['ementa'], 400)} |")
    extras = [a for a in res["anos"] if a["extras_no_acervo"]]
    diverg = [a for a in res["anos"] if a["divergencias_data"]]
    if extras:
        L += ["", "## No acervo, mas ausentes do índice consultado", ""]
        for a in extras:
            lista = ", ".join(f"{_num(e['numero'])} ({_br(e['datas'][0])})" for e in a["extras_no_acervo"])
            L.append(f"- {a['tipo']} {a['ano']}: {lista}")
    if diverg:
        L += ["", "## Mesmo número, data diferente entre API e acervo", ""]
        for a in diverg:
            for d in a["divergencias_data"]:
                L.append(f"- {a['tipo']} {_num(d['numero'])}/{a['ano']}: API {_br(d['data_api'])}, "
                         f"acervo {', '.join(_br(x) for x in d['datas_acervo'])}")
    L += ["", "## Notas", ""]
    L.append(f"- Listagem do acervo: `git {res['acervo']['listagem_git']}` em `{res['acervo']['caminho']}`"
             + (f" ({res['acervo']['commit_head'][:12]})" if res['acervo'].get('commit_head') else "")
             + ".")
    for av in res["avisos"]:
        L.append(f"- Aviso: {av}")
    vers = sorted({c["versao_api"] for c in res["consultas"] if c["versao_api"]}, key=_chave_versao)
    if vers:
        L.append(f"- Versão do conjunto de dados da API nas consultas: {vers[0]} a {vers[-1]} "
                 "(a API guarda respostas em cache por cerca de 5 minutos).")
    L.append("- A API pode demorar a refletir normas recentes; a ausência do acervo não prova "
             "que o texto não exista em outra pasta.")
    return "\n".join(L) + "\n"


# --------------------------------------------------------------------------- CLI

def _gravar(caminho: Path, texto: str) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    tmp = caminho.with_name(caminho.name + ".tmp")
    tmp.write_text(texto, encoding="utf-8", newline="\n")
    os.replace(tmp, caminho)


def _dentro(filho: Path, pai: Path) -> bool:
    try:
        filho.resolve().relative_to(pai.resolve())
        return True
    except ValueError:
        return False


def _args(argv: list[str] | None) -> argparse.Namespace:
    aqui = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(
        prog="lacunas_federais.py",
        description="Lista as normas federais do índice do Senado que faltam no acervo local.",
    )
    ap.add_argument("--de", type=int, required=True, metavar="ANO", help="primeiro ano")
    ap.add_argument("--ate", type=int, required=True, metavar="ANO", help="último ano")
    ap.add_argument("--tipos", default="LEI,LCP",
                    help=f"siglas separadas por vírgula; válidas: {', '.join(TIPOS)} (padrão: LEI,LCP)")
    ap.add_argument("--saida", type=Path, metavar="JSON", help="arquivo JSON de saída")
    ap.add_argument("--relatorio", type=Path, metavar="MD", help="relatório em Markdown")
    ap.add_argument("--acervo", type=Path, default=ACERVO_PADRAO, help=f"repositório git (padrão: {ACERVO_PADRAO})")
    ap.add_argument("--listagem", choices=("auto", "ls-files", "ls-tree"), default="auto",
                    help="como listar o acervo; auto tenta ls-files e cai para ls-tree (HEAD)")
    ap.add_argument("--intervalo", type=float, default=INTERVALO_PADRAO,
                    help="segundos entre requisições (mínimo 1,0)")
    ap.add_argument("--timeout", type=float, default=60.0, help="tempo limite por requisição, em segundos")
    ap.add_argument("--tentativas", type=int, default=3, help="tentativas por requisição")
    a = ap.parse_args(argv)
    if not (1500 <= a.de <= 2200 and 1500 <= a.ate <= 2200) or a.de > a.ate:
        ap.error("--de e --ate devem ser anos de 4 dígitos com --de <= --ate")
    a.tipos = list(dict.fromkeys(t.strip().upper() for t in a.tipos.split(",") if t.strip()))
    ruins = [t for t in a.tipos if t not in TIPOS]
    if not a.tipos or ruins:
        ap.error(f"tipo(s) inválido(s): {', '.join(ruins) or '(vazio)'}; válidos: {', '.join(TIPOS)}")
    if a.tentativas < 1:
        ap.error("--tentativas deve ser >= 1")
    nome = f"lacunas-{a.de}-{a.ate}"
    a.saida = a.saida or aqui / f"{nome}.json"
    a.relatorio = a.relatorio or aqui / f"{nome}.md"
    for destino in (a.saida, a.relatorio):
        if _dentro(destino, a.acervo):
            ap.error(f"{destino} fica dentro do acervo, que é somente leitura")
    return a


def main(argv: list[str] | None = None) -> int:
    for fluxo in (sys.stdout, sys.stderr):
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8", errors="replace")
    a = _args(argv)
    avisos: list[str] = []
    try:
        pastas = [TIPOS[t][0] for t in a.tipos]
        caminhos, metodo, av = listar_acervo(a.acervo, pastas, a.listagem)
        avisos += av
        indice, estat = indexar_acervo(caminhos, a.tipos)
        head = _git(a.acervo, ["rev-parse", "HEAD"])
        commit = head.stdout.decode().strip() if head.returncode == 0 else ""
        print(f"Acervo: {len(caminhos)} arquivos em {', '.join(pastas)} (git {metodo}).")

        anos: list[dict] = []
        consultas: list[dict] = []
        for tipo in a.tipos:
            for ano in range(a.de, a.ate + 1):
                docs, info = consultar_api(tipo, ano, a.intervalo, a.timeout, a.tentativas)
                consultas.append(info)
                normas, descartados = normalizar(docs)
                fora = [n for n in normas if n.data[:4] != str(ano)]
                if fora:
                    avisos.append(f"{tipo} {ano}: {len(fora)} norma(s) da API com data de outro ano "
                                  f"({', '.join(str(n.numero) for n in fora[:5])}); comparadas pelo ano consultado.")
                r = comparar(tipo, ano, normas, descartados,
                             indice[tipo].get(ano, {}), estat[tipo]["sem_numero"].get(ano, 0))
                anos.append(r)
                print(f"{tipo} {ano}: API {r['api_numeros_unicos']} | acervo {r['acervo_numeros_unicos']} | "
                      f"faltantes {r['faltantes_qtd']} | só no acervo {r['extras_qtd']} | "
                      f"data divergente {len(r['divergencias_data'])}")
        for tipo in a.tipos:
            f = estat[tipo]["fora_do_padrao"]
            if f:
                avisos.append(f"{tipo}: {len(f)} arquivo(s) do acervo fora do padrão de nome "
                              f"(ex.: {f[0]}); não entram na comparação.")
        for r in anos:
            if r["api_numeros_repetidos"]:
                avisos.append(f"{r['tipo']} {r['ano']}: números repetidos na API: {r['api_numeros_repetidos']}.")
            if r["acervo_numeros_repetidos"]:
                avisos.append(f"{r['tipo']} {r['ano']}: números com mais de um arquivo no acervo: "
                              f"{r['acervo_numeros_repetidos']}.")
            if r["api_sem_numero_ou_data"]:
                avisos.append(f"{r['tipo']} {r['ano']}: {len(r['api_sem_numero_ou_data'])} item(ns) da API "
                              "sem número ou data, não comparados.")
        todas = [dict(f, tipo=r["tipo"], ano=r["ano"]) for r in anos for f in r["faltantes"]]
        todas.sort(key=lambda f: (f["data"], f["numero"]), reverse=True)

        resumo: dict[str, dict[str, int]] = {}
        for t in a.tipos:
            rs = [r for r in anos if r["tipo"] == t]
            resumo[t] = {k: sum(r[k] for r in rs) for k in
                         ("api_numeros_unicos", "acervo_numeros_unicos", "presentes", "faltantes_qtd", "extras_qtd")}
        res = {
            "gerado_em": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "ferramenta": f"lacunas_federais.py {VERSAO}",
            "fonte_api": API_LISTA,
            "parametros": {"de": a.de, "ate": a.ate, "tipos": a.tipos, "intervalo_s": max(a.intervalo, INTERVALO_MINIMO)},
            "acervo": {"caminho": str(a.acervo), "listagem_git": metodo, "commit_head": commit,
                       "arquivos_listados": len(caminhos)},
            "resumo": resumo,
            "anos": anos,
            "faltantes_mais_recentes": todas[:10],
            "avisos": avisos,
            "consultas": consultas,
        }
        _gravar(a.saida, json.dumps(res, ensure_ascii=False, indent=2) + "\n")
        _gravar(a.relatorio, gerar_relatorio(res))
    except (ErroApi, ErroAcervo, subprocess.TimeoutExpired) as e:
        print(f"ERRO: {e}", file=sys.stderr)
        return 1
    print(f"Gravado: {a.saida}")
    print(f"Gravado: {a.relatorio}")
    for av in avisos:
        print(f"Aviso: {av}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
