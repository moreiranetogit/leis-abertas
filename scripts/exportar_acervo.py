#!/usr/bin/env python3
"""Exporta o snapshot inicial do acervo de dados do leis-abertas.

Le os arquivos Markdown do repositorio importado (``ctresb/leis``) direto do
banco de objetos do git, SEM tocar na arvore de trabalho nem no indice
(so ``rev-parse``, ``ls-tree`` e ``cat-file``), e grava no repositorio de dados
(``leis-abertas-acervo``) com nomes de arquivo saneados.

Regras:
  * copia so ``.md``; ignora caminhos com algum segmento iniciado por ``_``;
  * nome do arquivo: minusculas, sem acentos, qualquer caractere fora de
    ``[a-z0-9.-]`` vira ``-``, ``--`` e colapsado; hifens/pontos soltos nas
    pontas do nome sao removidos; o caminho inteiro fica com ate 200 caracteres
    (excedente: o nome e cortado e ganha um sufixo ``-<hash8>``);
  * diretorios mantem a caixa (``estaduais/PR`` etc., como no README do
    acervo); so caracteres invalidos neles sao trocados por ``-``;
  * colisao de nomes saneados: o arquivo que ja era limpo (ou o primeiro, na
    ordem do git) fica com o nome; os demais ganham ``-<hash8>`` e sao
    registrados como ``colisao``;
  * acrescenta ao front matter ``importado_de: "ctresb/leis@<commit HEAD>"`` sem
    mexer nos outros campos (sem front matter: cria um bloco so com o campo);
  * NUNCA sobrescreve: arquivo que ja existe no destino e pulado (a gravacao
    usa criacao exclusiva);
  * renomeacoes e colisoes sao acrescentadas a ``<destino>/_renomeados.jsonl``
    (nao e gravado em ``--dry-run``).

Observacao: ``git ls-files`` nao serve nesta origem (o indice tem o caminho
invalido ``estaduais/ES/.../lei-3737-1985-idES-245.".md`` e o comando falha),
por isso a listagem usa ``git ls-tree -r -z -l <commit>``, que tambem enxerga
os arquivos fora do checkout parcial.

Uso:
    python -I scripts/exportar_acervo.py --pastas jurisprudencia,tratados --dry-run
    python -I scripts/exportar_acervo.py --pastas jurisprudencia,tratados
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from typing import IO, Iterator

ORIGEM_PADRAO = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "leis")
DESTINO_PADRAO = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "leis-abertas-acervo")
REPO_ORIGEM = "ctresb/leis"
LIMITE_CAMINHO = 200
ARQUIVO_LOG = "_renomeados.jsonl"

_RE_NOME_INVALIDO = re.compile(r"[^a-z0-9.-]")
_RE_DIR_INVALIDO = re.compile(r"[^A-Za-z0-9.-]")
_RE_HIFENS = re.compile(r"-{2,}")
_RE_FECHA_FM = re.compile(rb"^(?:---|\.\.\.)[ \t]*\r?$", re.M)
_RE_CAMPO_IMPORTADO = re.compile(rb"^importado_de[ \t]*:", re.M)
_RESERVADOS_WIN = {"con", "prn", "aux", "nul"} | {f"com{i}" for i in range(1, 10)} | {
    f"lpt{i}" for i in range(1, 10)
}


# --------------------------------------------------------------------------
# Saneamento de nomes
# --------------------------------------------------------------------------
def _sem_acentos(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


def _evitar_reservado(nome: str) -> str:
    """Nomes de dispositivo do Windows (con, aux, nul...) nao podem ser arquivos."""
    return "arq-" + nome if nome.split(".")[0].lower() in _RESERVADOS_WIN else nome


def sanear_nome(nome: str) -> str:
    """Saneia o nome de um arquivo ``.md`` (a extensao sai sempre como ``.md``)."""
    stem = nome[:-3] if nome.lower().endswith(".md") else nome
    if not stem.isascii():
        stem = _sem_acentos(stem)
    s = _RE_NOME_INVALIDO.sub("-", stem.lower())
    s = _RE_HIFENS.sub("-", s).strip("-.")
    return _evitar_reservado(s or "sem-nome") + ".md"


def sanear_diretorio(segmento: str) -> str:
    """Diretorios mantem a caixa; so caracteres invalidos viram ``-``."""
    s = segmento if segmento.isascii() else _sem_acentos(segmento)
    s = _RE_HIFENS.sub("-", _RE_DIR_INVALIDO.sub("-", s)).strip("-").rstrip(".")
    if not s or not s.strip("."):
        s = "sem-nome"
    return _evitar_reservado(s)


def _hash8(texto: str) -> str:
    return hashlib.sha1(texto.encode("utf-8", "surrogateescape")).hexdigest()[:8]


def limitar_nome(dir_dest: str, nome: str, origem: str) -> tuple[str, bool]:
    """Garante ``len(dir_dest/nome) <= 200`` cortando o stem e juntando ``-<hash8>``."""
    prefixo = dir_dest + "/" if dir_dest else ""
    if len(prefixo) + len(nome) <= LIMITE_CAMINHO:
        return nome, False
    sufixo = f"-{_hash8(origem)}.md"
    maximo = max(LIMITE_CAMINHO - len(prefixo) - len(sufixo), 1)
    stem = nome[:-3][:maximo].rstrip("-.") or "x"
    return stem + sufixo, True


def _com_sufixo(dir_dest: str, base: str, origem: str, tentativa: int) -> str:
    semente = origem if tentativa == 1 else f"{origem}#{tentativa}"
    return limitar_nome(dir_dest, f"{base[:-3]}-{_hash8(semente)}.md", origem)[0]


# --------------------------------------------------------------------------
# Modelo
# --------------------------------------------------------------------------
@dataclass(slots=True)
class Item:
    origem: str
    sha: str
    tamanho: int
    pasta: str = ""
    destino: str = ""
    tipo: str = ""  # "" (igual a origem), "renomeado", "truncado", "colisao" ou "erro"
    conflita_com: str = ""
    existe: bool = False


@dataclass
class Contagem:
    entradas: int = 0
    nao_md: int = 0
    ignorados: int = 0
    md: int = 0
    bytes_md: int = 0
    por_tipo: Counter = field(default_factory=Counter)
    por_pasta: dict = field(default_factory=dict)
    ja_existem: int = 0
    a_exportar: int = 0
    bytes_a_exportar: int = 0
    gravados: int = 0
    bytes_gravados: int = 0
    fm: Counter = field(default_factory=Counter)
    erros: list = field(default_factory=list)


def atribuir_destinos(dir_origem: str, itens: list[Item]) -> None:
    """Define ``destino``/``tipo`` dos arquivos de UM diretorio de origem."""
    dir_dest = "/".join(sanear_diretorio(s) for s in dir_origem.split("/")) if dir_origem else ""
    prefixo = dir_dest + "/" if dir_dest else ""
    calculados = []
    ocupados: dict[str, str] = {}
    for it in itens:
        nome = it.origem.rpartition("/")[2]
        cand, truncado = limitar_nome(dir_dest, sanear_nome(nome), it.origem)
        calculados.append((it, cand, truncado))
        if dir_dest == dir_origem and cand == nome:  # ja estava limpo: fica com o nome
            ocupados[cand] = it.origem
    for it, cand, truncado in calculados:
        if dir_dest == dir_origem and cand == it.origem.rpartition("/")[2]:
            it.destino = it.origem
            continue
        base = cand
        it.tipo = "truncado" if truncado else "renomeado"
        tentativa = 0
        while cand.lower() in ocupados:
            it.conflita_com = it.conflita_com or ocupados[cand.lower()]
            tentativa += 1
            cand = _com_sufixo(dir_dest, base, it.origem, tentativa)
            it.tipo = "colisao"
        ocupados[cand.lower()] = it.origem
        it.destino = prefixo + cand
        if len(it.destino) > LIMITE_CAMINHO:
            it.tipo = "erro"


# --------------------------------------------------------------------------
# Git (somente leitura)
# --------------------------------------------------------------------------
def _env_git() -> dict[str, str]:
    return dict(os.environ, GIT_OPTIONAL_LOCKS="0")


def resolver_head(origem: str) -> str:
    r = subprocess.run(
        ["git", "-C", origem, "rev-parse", "HEAD"], capture_output=True, env=_env_git(), check=False
    )
    saida = r.stdout.decode().strip()
    if r.returncode != 0 or not re.fullmatch(r"[0-9a-f]{40}", saida):
        raise RuntimeError(f"nao foi possivel resolver HEAD em {origem}: {r.stderr.decode(errors='replace')}")
    return saida


def _registros_nul(fluxo: IO[bytes], bloco: int = 1 << 20) -> Iterator[bytes]:
    resto = b""
    while True:
        dados = fluxo.read(bloco)
        if not dados:
            break
        partes = (resto + dados).split(b"\0")
        resto = partes.pop()
        yield from partes
    if resto:
        yield resto


def listar_blobs(origem: str, commit: str, pastas: list[str]) -> Iterator[tuple[bytes, str, int, str]]:
    """Gera (modo, sha, tamanho, caminho) de cada arquivo sob ``pastas`` no commit."""
    cmd = ["git", "-C", origem, "ls-tree", "-r", "-z", "-l", commit, "--", *pastas]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, env=_env_git())
    terminou = False
    try:
        for rec in _registros_nul(proc.stdout):
            meta, _, caminho = rec.partition(b"\t")
            campos = meta.split()
            if len(campos) < 4 or campos[1] != b"blob":
                continue
            tam = int(campos[3]) if campos[3].isdigit() else 0
            yield campos[0], campos[2].decode(), tam, caminho.decode("utf-8", "surrogateescape")
        terminou = True
    finally:
        if proc.poll() is None:
            proc.kill()
        rc = proc.wait()
        if terminou and rc != 0:
            raise RuntimeError(f"git ls-tree falhou (codigo {rc})")


class LeitorBlobs:
    """``git cat-file --batch`` persistente (somente leitura)."""

    def __init__(self, origem: str) -> None:
        self.proc = subprocess.Popen(
            ["git", "-C", origem, "cat-file", "--batch"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            env=_env_git(),
        )

    def ler(self, sha: str) -> bytes:
        self.proc.stdin.write(sha.encode() + b"\n")
        self.proc.stdin.flush()
        cab = self.proc.stdout.readline().split()
        if len(cab) != 3 or cab[1] != b"blob":
            raise RuntimeError(f"objeto {sha} indisponivel: {b' '.join(cab).decode(errors='replace')}")
        total = int(cab[2])
        partes, falta = [], total
        while falta:
            pedaco = self.proc.stdout.read(falta)
            if not pedaco:
                raise RuntimeError(f"fim inesperado lendo {sha}")
            partes.append(pedaco)
            falta -= len(pedaco)
        self.proc.stdout.read(1)  # "\n" final
        return b"".join(partes)

    def fechar(self) -> None:
        try:
            self.proc.stdin.close()
        finally:
            self.proc.wait()


# --------------------------------------------------------------------------
# Front matter
# --------------------------------------------------------------------------
def adicionar_importado_de(dados: bytes, valor: str) -> tuple[bytes, str]:
    """Acrescenta ``importado_de`` ao front matter. Retorna (bytes, status).

    status: ``ok``, ``ja_tinha``, ``sem_frontmatter`` (bloco criado) ou
    ``malformado`` (front matter sem fechamento: conteudo copiado intacto).
    """
    bom = b"\xef\xbb\xbf" if dados.startswith(b"\xef\xbb\xbf") else b""
    corpo = dados[len(bom):]
    fim1 = corpo.find(b"\n")
    primeira = corpo if fim1 < 0 else corpo[:fim1]
    eol = b"\r\n" if primeira.endswith(b"\r") else b"\n"
    linha = b'importado_de: "' + valor.encode("utf-8") + b'"' + eol
    if primeira.rstrip(b" \t\r") != b"---":
        return bom + b"---" + eol + linha + b"---" + eol + eol + corpo, "sem_frontmatter"
    if fim1 < 0:
        return dados, "malformado"
    ini = fim1 + 1
    m = _RE_FECHA_FM.search(corpo, ini)
    if m is None:
        return dados, "malformado"
    if _RE_CAMPO_IMPORTADO.search(corpo[ini:m.start()]):
        return dados, "ja_tinha"
    return bom + corpo[: m.start()] + linha + corpo[m.start():], "ok"


# --------------------------------------------------------------------------
# Destino
# --------------------------------------------------------------------------
class CacheDestino:
    """Lista cada diretorio do destino uma vez (o NTFS ignora a caixa)."""

    def __init__(self, raiz: str) -> None:
        self.raiz = raiz
        self._dir: str | None = None
        self._nomes: set[str] = set()

    def _carregar(self, d: str) -> set[str]:
        if d != self._dir:
            try:
                self._nomes = {n.lower() for n in os.listdir(os.path.join(self.raiz, *d.split("/")) if d else self.raiz)}
            except OSError:
                self._nomes = set()
            self._dir = d
        return self._nomes

    def existe(self, rel: str) -> bool:
        d, _, nome = rel.rpartition("/")
        return nome.lower() in self._carregar(d)

    def marcar(self, rel: str) -> None:
        d, _, nome = rel.rpartition("/")
        self._carregar(d).add(nome.lower())


def gravar_exclusivo(raiz: str, rel: str, dados: bytes) -> bool:
    """Cria o arquivo so se ele nao existir. Retorna False se ja existia."""
    caminho = os.path.join(raiz, *rel.split("/"))
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    try:
        with open(caminho, "xb") as f:
            f.write(dados)
    except FileExistsError:
        return False
    return True


def _json_linha(obj: dict) -> str:
    try:
        s = json.dumps(obj, ensure_ascii=False)
        s.encode("utf-8")
        return s
    except UnicodeEncodeError:
        return json.dumps(obj, ensure_ascii=True)


class RegistroRenomeados:
    """Acrescenta a ``_renomeados.jsonl`` sem duplicar pares ja registrados."""

    def __init__(self, raiz: str) -> None:
        self.caminho = os.path.join(raiz, ARQUIVO_LOG)
        self.vistos: set[tuple[str, str]] = set()
        try:
            with open(self.caminho, encoding="utf-8", errors="replace") as f:
                for linha in f:
                    try:
                        d = json.loads(linha)
                        self.vistos.add((d["origem"], d["destino"]))
                    except (ValueError, KeyError, TypeError):
                        pass
        except FileNotFoundError:
            pass
        self.novos = 0
        self._f = None

    def registrar(self, it: Item) -> None:
        chave = (it.origem, it.destino)
        if chave in self.vistos:
            return
        self.vistos.add(chave)
        reg = {"origem": it.origem, "destino": it.destino, "tipo": it.tipo}
        if it.conflita_com:
            reg["conflita_com"] = it.conflita_com
        if self._f is None:
            self._f = open(self.caminho, "a", encoding="utf-8", newline="\n")
        self._f.write(_json_linha(reg) + "\n")
        self.novos += 1

    def fechar(self) -> None:
        if self._f is not None:
            self._f.close()


# --------------------------------------------------------------------------
# Execucao
# --------------------------------------------------------------------------
def _n(valor: int) -> str:
    return f"{valor:,}".replace(",", ".")


def _tam(valor: int) -> str:
    return f"{_n(valor)} bytes ({valor / 1024 ** 3:.2f} GiB)"


def _itens(origem: str, commit: str, pastas: list[str], cont: Contagem, limite: int | None) -> Iterator[Item]:
    listagem = listar_blobs(origem, commit, pastas)
    try:
        for modo, sha, tam, caminho in listagem:
            cont.entradas += 1
            if cont.entradas % 200000 == 0:
                print(f"  ... {_n(cont.entradas)} entradas lidas", file=sys.stderr, flush=True)
            if modo not in (b"100644", b"100755") or not caminho.lower().endswith(".md"):
                cont.nao_md += 1
                continue
            if caminho.startswith("_") or "/_" in caminho:
                cont.ignorados += 1
                continue
            cont.md += 1
            pasta = next((p for p in pastas if caminho == p or caminho.startswith(p + "/")), "?")
            yield Item(origem=caminho, sha=sha, tamanho=tam, pasta=pasta)
            if limite is not None and cont.md >= limite:
                break
    finally:
        listagem.close()


def exportar(args: argparse.Namespace) -> int:
    t0 = time.time()
    origem, destino = args.origem, args.destino
    pastas = args.pastas
    if not os.path.isdir(destino):
        print(f"ERRO: destino nao existe: {destino}", file=sys.stderr)
        return 2
    commit = resolver_head(origem)
    valor = f"{REPO_ORIGEM}@{commit}"
    real = not args.dry_run
    print(f"Origem : {origem} (HEAD {commit})")
    print(f"Destino: {destino}")
    print(f"Pastas : {', '.join(pastas)}")
    print(f"Modo   : {'EXPORTACAO REAL' if real else 'DRY-RUN (nada e gravado)'}"
          + (f" | limite {args.limite}" if args.limite else ""))

    cont = Contagem()
    cache = CacheDestino(destino)
    leitor = LeitorBlobs(origem) if real else None
    log = RegistroRenomeados(destino) if real else None
    exemplos: list[Item] = []
    try:
        for dir_origem, grupo in itertools.groupby(
            _itens(origem, commit, pastas, cont, args.limite), key=lambda i: i.origem.rpartition("/")[0]
        ):
            itens = list(grupo)
            atribuir_destinos(dir_origem, itens)
            for it in itens:
                cont.bytes_md += it.tamanho
                p = cont.por_pasta.setdefault(it.pasta, [0, 0])
                p[0] += 1
                p[1] += it.tamanho
                if it.tipo:
                    cont.por_tipo[it.tipo] += 1
                    if args.todas or len(exemplos) < args.exemplos:
                        exemplos.append(it)
                if it.tipo == "erro":
                    cont.erros.append(f"{it.origem}: caminho de destino > {LIMITE_CAMINHO} caracteres")
                    continue
                if cache.existe(it.destino):
                    it.existe = True
                    cont.ja_existem += 1
                    continue
                cont.a_exportar += 1
                cont.bytes_a_exportar += it.tamanho
                if not real:
                    continue
                try:
                    novo, status = adicionar_importado_de(leitor.ler(it.sha), valor)
                    if not gravar_exclusivo(destino, it.destino, novo):
                        cont.ja_existem += 1
                        cont.a_exportar -= 1
                        cont.bytes_a_exportar -= it.tamanho
                        continue
                except (OSError, RuntimeError) as e:
                    cont.erros.append(f"{it.origem}: {e}")
                    continue
                cache.marcar(it.destino)
                cont.fm[status] += 1
                cont.gravados += 1
                cont.bytes_gravados += len(novo)
                if it.tipo:
                    log.registrar(it)
    finally:
        if leitor:
            leitor.fechar()
        if log:
            log.fechar()

    print("\n== Resumo ==")
    print(f"Entradas na arvore (blobs)      : {_n(cont.entradas)}")
    print(f"  nao .md (ignorados)           : {_n(cont.nao_md)}")
    print(f"  .md com segmento '_' (ignorados): {_n(cont.ignorados)}")
    print(f".md considerados                : {_n(cont.md)}  -> {_tam(cont.bytes_md)}")
    for p, (qtd, tam) in sorted(cont.por_pasta.items()):
        print(f"    {p:<28}{_n(qtd):>12} arquivos  {_tam(tam)}")
    renomeados = sum(cont.por_tipo.values())
    detalhe = ", ".join(f"{k}: {_n(v)}" for k, v in sorted(cont.por_tipo.items())) or "-"
    print(f"Renomeados (destino != origem)  : {_n(renomeados)}  [{detalhe}]")
    print(f"Ja existentes no destino (pulados): {_n(cont.ja_existem)}")
    print(f"{'A exportar' if not real else 'Exportados'}                      : "
          f"{_n(cont.a_exportar)}  -> {_tam(cont.bytes_a_exportar)} (originais)")
    if real:
        print(f"Gravados                        : {_n(cont.gravados)}  -> {_tam(cont.bytes_gravados)}")
        print(f"Front matter                    : {dict(cont.fm)}")
        print(f"Linhas novas em {ARQUIVO_LOG}: {_n(log.novos)}")
    if exemplos:
        print(f"\n{'Renomeacoes' if args.todas else 'Exemplos de renomeacoes'} (origem -> destino):")
        for it in exemplos:
            extra = f"   [{it.tipo}{', com ' + it.conflita_com if it.conflita_com else ''}]"
            print(f"  {it.origem}\n    -> {it.destino}{extra}")
    if cont.erros:
        print(f"\nERROS ({len(cont.erros)}):")
        for e in cont.erros[:20]:
            print(f"  {e}")
    print(f"\nConcluido em {time.time() - t0:.1f}s")
    return 1 if cont.erros else 0


def _argumentos(argv: list[str] | None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="Exporta o snapshot inicial do acervo (somente leitura na origem; nunca sobrescreve o destino)."
    )
    ap.add_argument("--pastas", required=True,
                    help="pastas da origem separadas por virgula, ex.: federal,jurisprudencia,reguladores/mapa")
    ap.add_argument("--dry-run", action="store_true", help="so conta e lista renomeacoes; nao grava nada")
    ap.add_argument("--limite", type=int, help="processa no maximo N arquivos .md (os primeiros da listagem)")
    ap.add_argument("--origem", default=ORIGEM_PADRAO, help=f"repositorio git de origem (padrao: {ORIGEM_PADRAO})")
    ap.add_argument("--destino", default=DESTINO_PADRAO, help=f"repositorio de dados (padrao: {DESTINO_PADRAO})")
    ap.add_argument("--exemplos", type=int, default=20, help="quantas renomeacoes mostrar (padrao: 20)")
    ap.add_argument("--todas", action="store_true", help="lista TODAS as renomeacoes")
    args = ap.parse_args(argv)
    pastas: list[str] = []
    for p in args.pastas.split(","):
        p = p.strip().replace("\\", "/").strip("/")
        if not p:
            continue
        if p.startswith(".") or ".." in p.split("/") or ":" in p:
            ap.error(f"pasta invalida: {p!r}")
        if p not in pastas:
            pastas.append(p)
    if not pastas:
        ap.error("--pastas vazio")
    if args.limite is not None and args.limite < 1:
        ap.error("--limite deve ser >= 1")
    args.pastas = pastas
    return args


def main(argv: list[str] | None = None) -> int:
    for fluxo in (sys.stdout, sys.stderr):
        try:
            fluxo.reconfigure(encoding="utf-8", errors="backslashreplace")
        except (AttributeError, ValueError):
            pass
    try:
        return exportar(_argumentos(argv))
    except RuntimeError as e:
        print(f"ERRO: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
