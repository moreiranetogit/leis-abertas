# Como contribuir

Obrigado pelo interesse. Este guia explica como propor um coletor novo, como montar o cabeçalho dos arquivos e como escrever os testes.

Antes de começar, leia o [PRD](docs/PRD.md). Ele define o escopo, as fases e as regras de conformidade.

## Regras que não mudam

- Respeite o `robots.txt` do site. Se ele proibir a coleta, não colete a fonte.
- Não contorne bloqueios, CAPTCHAs, verificações anti-bot nem exigências de login.
- Só entram textos oficiais. Doutrina, comentários e materiais de terceiros ficam de fora.
- Não inclua dados pessoais nem documentos de clientes.

## Como propor um coletor novo

1. Abra uma issue com a fonte oficial, o endereço base, o volume estimado e o resultado da leitura do `robots.txt`.
2. Crie um arquivo por fonte em `coletores/`, por exemplo `coletores/parana.py`.
3. Use só a biblioteca padrão do Python 3.11 ou superior. Não adicione dependências ao núcleo.
4. Torne o coletor idempotente. Rodar duas vezes não pode duplicar arquivos nem mudar o que não mudou.
5. Respeite o limite de taxa: no máximo cerca de 2 requisições por segundo por site. Faça novas tentativas só para erros temporários.
6. Identifique-se no User-Agent, com o nome do projeto.
7. Registre cada falha em `_falhas.jsonl`, uma linha JSON por falha. Um coletor não pode falhar em silêncio.
8. Grave cada norma, súmula ou enunciado como um arquivo `.md` com o cabeçalho YAML descrito abaixo.
9. Inclua testes com HTML gravado.

## Nomes de arquivo

Os arquivos gerados no acervo usam só letras minúsculas, números, hífen e ponto (`a-z0-9-.`). Sem acento, sem espaço e sem caracteres que o Windows não aceita. Exemplo: `lei-4504-1964.md`.

## Cabeçalho YAML (front matter)

Todo arquivo começa com um bloco YAML entre duas linhas `---`.

| Campo | Conteúdo |
|---|---|
| `titulo` | Nome da norma, súmula ou enunciado |
| `tipo` | Tipo, usando só os valores do vocabulário canônico |
| `numero` | Número do ato, como texto |
| `data` | Data do ato, no formato AAAA-MM-DD |
| `ementa` | Ementa oficial |
| `revogada` | `true` ou `false` |
| `versao_texto` | Versão ou edição do texto usada na coleta |
| `fonte` | Endereço oficial de onde o texto foi obtido |
| `baixado_em` | Data da coleta, no formato AAAA-MM-DD |

Campos opcionais, só quando houver: `uf`, `tribunal` e `orgao`.

Se o vocabulário de tipos não tiver o valor de que você precisa, abra uma issue antes de criar um valor novo.

Exemplo (ilustrativo):

```yaml
---
titulo: Lei nº 4.504, de 30 de novembro de 1964
tipo: lei
numero: "4504"
data: 1964-11-30
ementa: Dispõe sobre o Estatuto da Terra, e dá outras providências.
revogada: false
versao_texto: compilado, consultado em 2026-10-23
fonte: https://www.planalto.gov.br/ccivil_03/leis/l4504.htm
baixado_em: 2026-10-23
---
```

## Testes

- Os testes dos parsers usam HTML gravado, guardado em `tests/`. Eles não podem depender da rede.
- Cada coletor tem pelo menos um teste de fumaça.
- Quando o site mudar, grave o HTML novo como caso de teste e ajuste o parser.

## Enunciados sem fonte oficial estável

Para enunciados que não têm fonte oficial estável, como os do FONAJE, informe a origem exata em `fonte` e a edição em `versao_texto`. Revise o material à mão e diga isso no pedido de alteração.

## Enviando a contribuição

Abra um pedido de alteração (pull request) com: o que mudou, a fonte usada, o resultado dos testes e a confirmação de que o `robots.txt` foi respeitado. Escreva issues e textos do projeto em português.
