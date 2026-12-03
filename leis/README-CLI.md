# leis — CLI de consulta (Fase 1)

Consulta o acervo de legislação em Markdown, devolvendo só o trecho necessário.
Só biblioteca padrão, Python 3.11+.

## Como rodar

A partir da pasta do projeto:

```
python -m leis <comando> ...        # cwd entra no sys.path
python -I leis <comando> ...        # modo isolado: executa a PASTA leis (funciona de qualquer diretório)
```

> `python -I -m leis` **não funciona**: `-I` remove o diretório atual do `sys.path` e o pacote não é achado.

Acervo: `--acervo CAMINHO` ou variável `LEIS_ACERVO` (padrão: a pasta de onde o índice foi construído; sem índice, `leis-abertas-acervo` ao lado do projeto).

Dois ou mais acervos: separe por `;` no Windows e `:` nos demais, em ordem de prioridade (`--acervo "acervo-proprio;base"`).
Se o mesmo arquivo existe nos dois, vale o primeiro. Um acervo pode trazer `_substitui.txt`, com uma pasta por linha:
nessas pastas ele vale sozinho, e as dos acervos seguintes são ignoradas.

Texto cancelado ou revogado sai com a linha `ATENÇÃO, NÃO VIGENTE` (campo `aviso` no `--json`).
Índice: `--db CAMINHO` ou `LEIS_DB` (padrão `dados/indice.sqlite`). `--json` em qualquer comando.

## Comandos

```
leis norma "lei 4504/1964"            # metadados + caminho (aceita "lei 4.504/64", "LC 108/2005",
leis norma "decreto-lei 5452/1943"    #  "emenda 132", "cf", "cc", "clt", "mp 2.200-2/2001"...)
leis artigo "lei 4504/1964" 95        # só o artigo 95 (95-A é outro artigo); rodapé com título, fonte e data da base
leis artigo "cf" 5
leis sumula stj 369                   # enunciado + dados essenciais (--completo = texto integral)
leis sumula stf 736
leis sumula sv 13                     # súmula vinculante
leis buscar "arrendamento rural" --limite 5 [--tipo lei|lc|dl|decreto|sumula...] [--uf PR] [--desde 1990] [--tribunal STJ]
leis texto "notificação prévia"       # busca no CORPO, com trechos (só se o índice foi feito com --com-texto)
leis indexar [--com-texto] [--so jurisprudencia] [--reconstruir] [--threads N]
```

`norma`, `artigo` e `sumula` funcionam **sem índice** (acham o arquivo pelo nome); `buscar` e `texto` exigem o índice.
Códigos de saída: 0 ok, 1 não encontrado/erro (com `--json`: `{"ok":false,"erro":"..."}`).

## Índice

- `indexar` lê só os primeiros 8 KB de cada `.md` (front matter + início), em 64 threads; é **incremental**
  (compara tamanho/mtime; relê só o que mudou e remove o que sumiu). `--reconstruir` refaz do zero.
- Tabela `normas` (caminho, titulo, tipo, numero, ano, data, uf, tribunal, ementa, revogada, fonte, baixado_em + auxiliares)
  e FTS5 `normas_fts` (título, ementa e `resumo`, o início do corpo quando não há ementa — é o que torna súmulas pesquisáveis).
- `--com-texto` acrescenta `corpo_fts`, FTS5 *contentless* (guarda só o índice invertido, sem copiar o texto; os trechos
  vêm do arquivo). Mais lento e maior; `--so PASTA` indexa só uma subárvore.
- Arquivos/pastas iniciados por `_` ou `.` são ignorados.

## Testes

```
python -I tests/test_cli.py
```
