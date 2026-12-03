#!/usr/bin/env python3
"""Lista os atos normativos da Seção 1 do Diário Oficial da União (DOU).

Alimenta a atualização mensal do acervo: lê a Seção 1 de um intervalo de datas
e devolve os atos dos tipos pedidos (JSON) e, opcionalmente, um relatório
Markdown agrupado por tipo e órgão.

Só biblioteca padrão (Python 3.11). Uso:

    python -I dou.py --de 2026-10-01 --ate 2026-10-22 \\
        --saida atos.json --relatorio atos.md

Fonte (HTML com um <script id="params" type="application/json">):
    https://www.in.gov.br/leiturajornal?data=DD-MM-AAAA&secao=do1
Texto integral de cada ato:
    https://www.in.gov.br/web/dou/-/<urlTitle>

Boas maneiras: no máximo 1 requisição por segundo, User-Agent identificado e
parada imediata (sem novas tentativas) se o site bloquear (HTTP 401/403/429
ou página de desafio). Códigos de saída: 0 ok; 2 argumentos; 3 bloqueio;
4 falha da fonte/estrutura inesperada.

Limite conhecido: secao=do1 lista só a edição ordinária. Se o DOU sinalizar
edição extra/suplementar no dia (typeNormDay), o script avisa; essas edições
NÃO são lidas (e é nelas que costumam sair MPs e decretos urgentes).
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import html
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

BASE = "https://www.in.gov.br"
URL_LISTA = BASE + "/leiturajornal?data={dia}&secao=do1"
URL_ATO = BASE + "/web/dou/-/{url_title}"
USER_AGENT = "leis-abertas/0.1 (coletor de legislacao; projeto aberto)"
INTERVALO_MIN_S = 1.0  # folga mínima entre o fim de uma requisição e o início da próxima
TENTATIVAS = 3  # só para erro transitório (rede/5xx); bloqueio nunca é repetido
TIPOS_PADRAO = (
    "lei,lei complementar,decreto,medida provisória,emenda constitucional,"
    "resolução,instrução normativa,portaria"
)

# Tipos cujo texto compilado precisa ser rebaixado do Planalto (ordem do relatório).
TIPOS_PLANALTO = ["emenda constitucional", "lei complementar", "lei", "medida provisória", "decreto"]

# Órgãos monitorados: sigla -> trechos (sem acento, minúsculos) buscados na hierarquia.
ORGAOS_MONITORADOS = {
    "MAPA": ("ministerio da agricultura",),
    "BCB/CMN": ("banco central do brasil", "conselho monetario nacional"),
    "RFB": ("receita federal",),
    "MTE": ("ministerio do trabalho",),
    "INSS": ("instituto nacional do seguro social",),
    "CONFAZ": ("conselho nacional de politica fazendaria",),
}

# artType do DOU -> tipo canônico (ordem importa: o mais específico primeiro).
# O DOU usa, p. ex., "Decreto numerado"/"Decreto não numerado" para decretos.
_CANON = [
    (r"lei complementar", "lei complementar"),
    (r"lei delegada", "lei delegada"),
    (r"lei", "lei"),
    (r"medida provisoria", "medida provisória"),
    (r"emenda constitucional", "emenda constitucional"),
    (r"decreto legislativo", "decreto legislativo"),
    (r"decreto", "decreto"),
    (r"instrucao normativa", "instrução normativa"),
    (r"resolucao", "resolução"),
    (r"portaria", "portaria"),
]

_RE_PARAMS = re.compile(r'<script[^>]*\bid="params"[^>]*>(.*?)</script>', re.S)
_SINAIS_BLOQUEIO = (
    "captcha", "access denied", "acesso negado", "request blocked",
    "too many requests", "azion", "cloudflare", "incapsula", "unusual traffic",
)


class Bloqueio(RuntimeError):
    """O site recusou ou limitou o acesso. Não se insiste."""


class ErroFonte(RuntimeError):
    """Falha não transitória da fonte ou estrutura inesperada."""


# --------------------------------------------------------------------------
# Utilitários de texto
# --------------------------------------------------------------------------
def norm(s: str) -> str:
    """Minúsculas, sem acento e com espaços colapsados (para comparar)."""
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s).strip().lower()


def limpar(s) -> str:
    """Tira tags/entidades HTML e colapsa espaços."""
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    return re.sub(r"\s+", " ", s.replace("\xa0", " ")).strip()


def canonico(art_type: str) -> str:
    """Rótulo canônico do tipo (com acento, para exibir); compare sempre via norm()."""
    n = norm(art_type)
    for pref, canon in _CANON:
        if re.match(pref + r"\b", n):
            return canon
    return limpar(art_type).lower()


def cortar(s: str, n: int) -> str:
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


# --------------------------------------------------------------------------
# Acesso à fonte
# --------------------------------------------------------------------------
class Cliente:
    def __init__(self) -> None:
        self._fim = 0.0

    def get(self, url: str) -> str:
        ultimo = "erro desconhecido"
        for tentativa in range(1, TENTATIVAS + 1):
            falta = INTERVALO_MIN_S - (time.monotonic() - self._fim)
            if falta > 0:
                time.sleep(falta)
            req = urllib.request.Request(url, headers={
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml",
                "Accept-Encoding": "gzip",
            })
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    bruto = r.read()
                    if (r.headers.get("Content-Encoding") or "").lower() == "gzip":
                        bruto = gzip.decompress(bruto)
                    return bruto.decode(r.headers.get_content_charset() or "utf-8", errors="replace")
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 407, 429):
                    raise Bloqueio(f"HTTP {e.code} em {url}") from None
                ultimo = f"HTTP {e.code}"
                if e.code < 500:
                    break
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
                ultimo = f"{type(e).__name__}: {e}"
            finally:
                self._fim = time.monotonic()
            if tentativa < TENTATIVAS:
                time.sleep(3 * tentativa)
        raise ErroFonte(f"falha ao baixar {url}: {ultimo}")


def extrair_params(pagina: str, url: str) -> dict:
    m = _RE_PARAMS.search(pagina)
    if not m:
        if any(s in pagina[:20000].lower() for s in _SINAIS_BLOQUEIO):
            raise Bloqueio(f"página de bloqueio/desafio em {url}")
        raise ErroFonte(f'página sem <script id="params"> em {url} (a estrutura mudou?)')
    try:
        dados = json.loads(m.group(1))
    except json.JSONDecodeError as e:
        raise ErroFonte(f"JSON de params inválido em {url}: {e}") from None
    if not isinstance(dados, dict) or not isinstance(dados.get("jsonArray"), list):
        raise ErroFonte(f"params sem jsonArray em {url}")
    return dados


def obter_dia(cliente: Cliente, dia: dt.date, cache: Path | None) -> tuple[dict, str]:
    """Devolve (params, origem). Com --cache, dias já baixados não são pedidos de novo."""
    arq = cache / f"do1-{dia.isoformat()}.json" if cache else None
    if arq and arq.is_file():
        return json.loads(arq.read_text(encoding="utf-8")), "cache"
    url = URL_LISTA.format(dia=dia.strftime("%d-%m-%Y"))
    dados = extrair_params(cliente.get(url), url)
    if arq:
        arq.parent.mkdir(parents=True, exist_ok=True)
        arq.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8", newline="\n")
    return dados, "rede"


# --------------------------------------------------------------------------
# Coleta e filtros
# --------------------------------------------------------------------------
def montar_ato(x: dict) -> dict | None:
    try:
        data = dt.datetime.strptime(x["pubDate"], "%d/%m/%Y").date()
        slug = x["urlTitle"]
        art_type = x["artType"]
    except (KeyError, ValueError, TypeError):
        return None
    titulo = limpar(x.get("title") or x.get("titulo"))
    resumo = limpar(x.get("content"))
    # O "content" repete subtítulo + título antes da ementa; tira o prefixo.
    for pref in (limpar(x.get("subTitulo")), titulo):
        if pref and resumo.lower().startswith(pref.lower()):
            resumo = resumo[len(pref):].lstrip(" -–—:")
    return {
        "data": data.isoformat(),
        "tipo": art_type,
        "titulo": titulo,
        "orgao": limpar(x.get("hierarchyStr") or "/".join(x.get("hierarchyList") or [])),
        "url": URL_ATO.format(url_title=slug),
        "resumo": resumo,
    }


def coletar(de: dt.date, ate: dt.date, cache: Path | None) -> dict:
    cliente = Cliente()
    atos: dict[str, dict] = {}
    dias = (ate - de).days + 1
    info = {"dias": dias, "dias_vazios": [], "avisos": [], "descartados": 0}
    for i in range(dias):
        dia = de + dt.timedelta(days=i)
        dados, origem = obter_dia(cliente, dia, cache)
        brutos = dados["jsonArray"]
        print(f"[{i + 1}/{dias}] {dia} ({origem}): {len(brutos)} matérias", file=sys.stderr, flush=True)
        if not brutos:
            info["dias_vazios"].append(dia.isoformat())
        esperado = dia.strftime("%d-%m-%Y")
        if dados.get("dateUrl") and dados["dateUrl"] != esperado:
            info["avisos"].append(f"{dia}: o site devolveu a data {dados['dateUrl']} em vez de {esperado}.")
        extras = [k for k in ("DO1E", "DO1A", "DO1ESP") if (dados.get("typeNormDay") or {}).get(k)]
        if extras:
            info["avisos"].append(
                f"{dia}: o DOU indica edição extra/suplementar da Seção 1 ({', '.join(extras)}) que "
                "NÃO foi lida (secao=do1 traz só a edição ordinária); confira à mão leis, MPs e decretos."
            )
        for x in brutos:
            ato = montar_ato(x)
            if ato is None:
                info["descartados"] += 1
            elif not (de <= dt.date.fromisoformat(ato["data"]) <= ate):
                info["descartados"] += 1
            else:
                atos.setdefault(x["urlTitle"], ato)
    info["atos"] = list(atos.values())
    return info


def filtrar(atos: list[dict], tipos: list[str] | None, orgaos: list[str] | None) -> list[dict]:
    pedidos = {norm(canonico(t)) for t in tipos} if tipos else None
    trechos = [norm(o) for o in orgaos] if orgaos else None
    return [
        a for a in atos
        if (pedidos is None or norm(canonico(a["tipo"])) in pedidos)
        and (trechos is None or any(t in norm(a["orgao"]) for t in trechos))
    ]


def monitorados(ato: dict) -> list[str]:
    o = norm(ato["orgao"])
    return [sigla for sigla, ts in ORGAOS_MONITORADOS.items() if any(t in o for t in ts)]


# --------------------------------------------------------------------------
# Relatório Markdown
# --------------------------------------------------------------------------
def _cel(s: str) -> str:
    return s.replace("|", "\\|")


def _linha(a: dict, resumo_max: int = 220, mostrar_orgao: bool = True) -> str:
    titulo = (a["titulo"] or a["tipo"]).replace("[", "(").replace("]", ")")
    partes = [f"{a['data']} · [{titulo}]({a['url']})"]
    if mostrar_orgao:
        partes.append(a["orgao"])
    txt = " · ".join(partes)
    if a["resumo"]:
        txt += f" — {cortar(a['resumo'], resumo_max)}"
    return f"- {txt}"


def relatorio_md(de, ate, todos, filtrados, info, tipos, orgaos) -> str:
    agora = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    por_tipo: dict[str, list[dict]] = defaultdict(list)
    for a in filtrados:
        por_tipo[canonico(a["tipo"])].append(a)
    dias_com = info["dias"] - len(info["dias_vazios"])

    L = [f"# Atos do DOU (Seção 1) de {de} a {ate}", ""]
    L += [
        f"Gerado por `atualizacao/dou.py` em {agora}. Fonte: Diário Oficial da União, Seção 1 "
        "(<https://www.in.gov.br/leiturajornal>). É uma lista de triagem a partir do resumo do DOU: "
        "abra o texto integral antes de alterar o acervo.",
        "",
        "## Resumo", "",
        f"- Dias consultados: {info['dias']} ({dias_com} com publicação, {len(info['dias_vazios'])} sem).",
        f"- Matérias da Seção 1 no período (todos os tipos): {len(todos)}.",
        f"- Atos que passaram nos filtros: {len(filtrados)}.",
        f"- Filtro de tipos: {', '.join(tipos) if tipos else 'todos'}."
        + (f" Filtro de órgãos: {', '.join(orgaos)}." if orgaos else ""),
        "",
        "| Tipo | Atos |", "| --- | ---: |",
    ]
    for t, lst in sorted(por_tipo.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        L.append(f"| {_cel(t)} | {len(lst)} |")
    L.append(f"| **Total** | **{len(filtrados)}** |")

    # --- Rebaixar do Planalto ------------------------------------------------
    n_plan = sum(len(por_tipo.get(t, [])) for t in TIPOS_PLANALTO)
    L += ["", f"## Rebaixar o texto compilado do Planalto ({n_plan})", "",
          "Emendas Constitucionais, Leis Complementares, Leis, Medidas Provisórias e Decretos.", ""]
    if n_plan == 0:
        L.append("Nenhum ato desses tipos na Seção 1 ordinária do período.")
    for t in TIPOS_PLANALTO:
        lst = por_tipo.get(t, [])
        if lst:
            L += [f"### {t.capitalize()} ({len(lst)})", ""]
            L += [_linha(a, resumo_max=300) for a in lst] + [""]

    # --- Órgãos monitorados ---------------------------------------------------
    L += ["", "## Órgãos monitorados", ""]
    por_org: dict[str, list[dict]] = defaultdict(list)
    for a in filtrados:
        for s in monitorados(a):
            por_org[s].append(a)
    L += ["| Órgão | Atos |", "| --- | ---: |"]
    L += [f"| {s} | {len(por_org.get(s, []))} |" for s in ORGAOS_MONITORADOS]
    for s in ORGAOS_MONITORADOS:
        lst = por_org.get(s, [])
        if not lst:
            continue
        cont = Counter(canonico(a["tipo"]) for a in lst)
        L += ["", f"### {s} ({len(lst)})", "",
              "Por tipo: " + ", ".join(f"{t} {n}" for t, n in cont.most_common()) + ".", ""]
        L += [_linha(a, resumo_max=160) for a in lst]
    # Atos de órgãos monitorados que o filtro de tipos deixou de fora.
    ids = {a["url"] for a in filtrados}
    fora = Counter((s, a["tipo"]) for a in todos if a["url"] not in ids for s in monitorados(a))
    if fora:
        L += ["", "### Fora do filtro de tipos", "",
              "Atos dos órgãos acima que não entraram porque o tipo não está em `--tipos` "
              "(rode com `--tipos todos` para listá-los):", ""]
        L += [f"- {s}: {t} ({n})" for (s, t), n in sorted(fora.items())]

    # --- Por tipo e órgão -----------------------------------------------------
    L += ["", "## Contagens por tipo e órgão", "",
          "Órgão = primeiro nível da hierarquia publicada no DOU.", ""]
    for t, lst in sorted(por_tipo.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        cont = Counter((a["orgao"].split("/")[0] or "(sem órgão)") for a in lst)
        L += [f"### {t.capitalize()} ({len(lst)})", "", "| Órgão | Atos |", "| --- | ---: |"]
        L += [f"| {_cel(o)} | {n} |" for o, n in sorted(cont.items(), key=lambda kv: (-kv[1], kv[0]))]
        L.append("")

    # --- Avisos ---------------------------------------------------------------
    avisos = list(info["avisos"])
    if info["dias_vazios"]:
        avisos.append("Dias sem matérias na Seção 1: " + ", ".join(info["dias_vazios"]) + ".")
    if info["descartados"]:
        avisos.append(f"{info['descartados']} matérias descartadas (data fora do intervalo ou registro incompleto).")
    if avisos:
        L += ["## Avisos", ""] + [f"- {a}" for a in avisos] + [""]
    return "\n".join(L).rstrip() + "\n"


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def _data(s: str) -> dt.date:
    try:
        return dt.date.fromisoformat(s)
    except ValueError:
        raise argparse.ArgumentTypeError(f"data inválida (use AAAA-MM-DD): {s!r}") from None


def _lista(s: str) -> list[str]:
    return [p.strip() for p in s.split(",") if p.strip()]


def main(argv: list[str] | None = None) -> int:
    for fluxo in (sys.stdout, sys.stderr):  # -I ignora PYTHONIOENCODING; o console do Windows não é UTF-8
        fluxo.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        description="Lista os atos normativos da Seção 1 do DOU num intervalo de datas.")
    ap.add_argument("--de", required=True, type=_data, metavar="AAAA-MM-DD", help="primeiro dia (inclusive)")
    ap.add_argument("--ate", required=True, type=_data, metavar="AAAA-MM-DD", help="último dia (inclusive)")
    ap.add_argument("--tipos", default=TIPOS_PADRAO,
                    help="tipos separados por vírgula, ou 'todos' (padrão: %(default)s)")
    ap.add_argument("--orgaos", help="só atos cuja hierarquia contenha um destes textos (vírgula; sem acento/caixa)")
    ap.add_argument("--saida", required=True, type=Path, help="arquivo JSON de saída")
    ap.add_argument("--relatorio", type=Path, help="arquivo Markdown do relatório (opcional)")
    ap.add_argument("--cache", type=Path,
                    help="pasta para guardar a resposta de cada dia; dias já guardados não são pedidos de novo")
    args = ap.parse_args(argv)
    if args.ate < args.de:
        ap.error("--ate não pode ser anterior a --de")
    tipos = None if norm(args.tipos) in ("todos", "*") else _lista(args.tipos)
    orgaos = _lista(args.orgaos) if args.orgaos else None

    t0 = time.monotonic()
    try:
        info = coletar(args.de, args.ate, args.cache)
    except Bloqueio as e:
        print(f"\nBLOQUEIO: {e}. Parei sem novas requisições; nenhum arquivo foi gravado.\n"
              "Com --cache, os dias já baixados ficam guardados; retome mais tarde.", file=sys.stderr)
        return 3
    except ErroFonte as e:
        print(f"\nERRO DA FONTE: {e}. Nenhum arquivo foi gravado.", file=sys.stderr)
        return 4

    todos = info["atos"]
    filtrados = filtrar(todos, tipos, orgaos)
    args.saida.parent.mkdir(parents=True, exist_ok=True)
    args.saida.write_text(json.dumps(filtrados, ensure_ascii=False, indent=1) + "\n",
                          encoding="utf-8", newline="\n")
    if args.relatorio:
        args.relatorio.parent.mkdir(parents=True, exist_ok=True)
        args.relatorio.write_text(relatorio_md(args.de, args.ate, todos, filtrados, info, tipos, orgaos),
                                  encoding="utf-8", newline="\n")
    cont = Counter(a["tipo"] for a in filtrados)
    print(f"{len(filtrados)} atos de {len(todos)} matérias em {info['dias']} dias "
          f"({time.monotonic() - t0:.0f} s) -> {args.saida}")
    for t, n in cont.most_common():
        print(f"  {t}: {n}")
    for a in info["avisos"]:
        print(f"aviso: {a}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
