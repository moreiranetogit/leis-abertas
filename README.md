# leis-abertas

Acervo aberto de legislação e de jurisprudência consolidada brasileira, em Markdown. A versão inicial cobre a legislação federal e a do Paraná.

> **AVISO: este projeto NÃO é fonte oficial e não substitui o Diário Oficial.**
> Os textos são conversões automáticas e podem conter erros, omissões ou versões desatualizadas.
> Antes de citar qualquer norma ou súmula, confira o texto no campo `fonte` de cada arquivo, que aponta para a publicação oficial, e a data `baixado_em`.

## Para que serve

- Ter o texto literal de normas, súmulas e enunciados em arquivos locais, com busca rápida.
- Cada arquivo traz um cabeçalho com título, tipo, número, data, ementa, situação (revogada ou não), link oficial e data da coleta.
- A ferramenta de linha de comando devolve só o trecho pedido, como um artigo ou uma súmula. Com IA, isso gasta bem menos tokens do que abrir a página inteira.

## Escopo da versão inicial

- **Federal:** leis, leis complementares, decretos, medidas provisórias, emendas constitucionais e atos infralegais selecionados.
- **Paraná:** Constituição, emendas, leis, leis complementares e decretos.
- **Jurisprudência consolidada:** súmulas e temas dos tribunais superiores, súmulas do TJPR, enunciados das Turmas Recursais do PR e FONAJE. As Jornadas do CJF estão em avaliação.

Ficam de fora os acórdãos isolados e os demais estados. Os municípios do PR entram como base importada, sem coletor próprio nesta versão. A estrutura permite incluir outros estados depois.

## Situação

Projeto em desenvolvimento. O plano completo está em [docs/PRD.md](docs/PRD.md).

- **Pronto:** CLI e índice de busca; coletores do Paraná, TJPR, FONAJE, TST e súmulas do STJ; verificador de leis federais novas.
- **Em andamento:** coleta da legislação do Paraná e publicação do repositório de dados `leis-abertas-acervo`, que **ainda não está disponível**.
- **Enquanto isso:** a CLI funciona com um clone do [ctresb/leis](https://github.com/ctresb/leis), indicado em `LEIS_ACERVO` ou `--acervo`.

> **Atenção às súmulas do STJ:** a base do `ctresb/leis` examinada em outubro de 2026 trazia como vigentes súmulas já canceladas ou alteradas. A lista está em [docs/stj-sumulas-divergencias.md](docs/stj-sumulas-divergencias.md). O acervo próprio já traz a correção. Confira sempre no site do tribunal.

## Estrutura de pastas

Código, neste repositório:

```
leis/          pacote Python: CLI e leitura do acervo
coletores/     um arquivo por fonte oficial
scripts/       rotinas de manutenção e de atualização
tests/         testes com HTML gravado, sem acesso à rede
docs/          PRD e documentação do projeto
progresso/     painel de progresso das fases
```

Dados, no repositório `leis-abertas-acervo`:

```
federal/          leis, LCs, decretos, ECs e atos infralegais federais
estaduais/PR/     Constituição, ECs, leis, LCs e decretos do Paraná
jurisprudencia/   súmulas, temas, enunciados e teses
reguladores/      atos de reguladores federais (BCB/CMN, RFB, MAPA, MTE, INSS etc.)
tratados/         tratados e convenções
municipais/PR/    municípios do Paraná
```

Pastas ignoradas pelo git: `dados/` (saídas locais, como o índice SQLite) e `_fonte/` (cópias brutas das fontes).

## Instalação

Requisito: Python 3.11 ou superior. O núcleo usa só a biblioteca padrão, sem dependências externas.

```
python -m venv .venv
.venv\Scripts\activate          (Windows)
source .venv/bin/activate       (Linux e macOS)
pip install .
```

Para desenvolver, use `pip install -e .`. Os comandos abaixo usam `python -I`, que não inclui a pasta atual no caminho de importação, por isso o pacote precisa estar instalado. Para consultar, também é preciso um acervo (veja "Situação") e o índice, construído uma vez:

```
python -I -m leis indexar --acervo caminho/para/o/acervo
```

Depois disso, a CLI usa esse mesmo acervo sem precisar repetir o caminho.

## Como usar a CLI

```
python -I -m leis artigo "lei 4504/1964" 95
python -I -m leis sumula stj 369
python -I -m leis buscar "arrendamento rural"
```

Sem instalar o pacote, execute a pasta `leis` diretamente (funciona de qualquer diretório):

```
python -I caminho/para/leis-abertas/leis artigo "lei 4504/1964" 95
```

Ou, de dentro da pasta do projeto, `python -m leis ...` (sem `-I`).

Depois da instalação, o comando `leis` também funciona, com os mesmos argumentos.

- `artigo`: mostra só o artigo pedido, com o link oficial da norma.
- `sumula`: mostra o texto da súmula.
- `buscar`: lista as normas cuja ementa contém os termos informados.

Use `--json` para saída em JSON. Também estão previstos `norma` (metadados e caminho do arquivo) e `texto` (busca no corpo das normas).

## Progresso

![progresso](progresso/progresso.svg)

O andamento de cada fase está em [progresso/PROGRESSO.md](progresso/PROGRESSO.md).

## Origem e agradecimento

O projeto parte do formato e da base inicial do [ctresb/leis](https://github.com/ctresb/leis), de João Davi, distribuído sob licença MIT (Copyright (c) 2026 João Davi). O cabeçalho YAML dos arquivos é compatível com o desse projeto. Agradecemos ao João Davi pelo trabalho que tornou possível começar este acervo. O aviso de copyright do material reaproveitado está em [LICENSE](LICENSE), na seção "Avisos de terceiros".

## Política de coleta

- Os coletores respeitam o `robots.txt` de cada site.
- Não contornam bloqueios, CAPTCHAs, verificações anti-bot nem exigências de login.
- Limitam as requisições (no máximo cerca de 2 por segundo por site) e coletam só o que mudou.
- Identificam-se no User-Agent, com o nome do projeto.
- Se um site proibir a coleta, a fonte é trocada por outra oficial (PDF, API ou exportação) ou fica pendente.

## Como contribuir

Veja o [CONTRIBUTING.md](CONTRIBUTING.md) para propor um coletor novo ou uma correção.

## Licença

O código é distribuído sob a [licença MIT](LICENSE). Os textos oficiais de leis, decretos, tratados e decisões judiciais não têm proteção autoral (Lei 9.610/98, art. 8º, IV). Veja também o [AVISO.md](AVISO.md).
