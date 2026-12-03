# Skill `leis-local`

Skill do Claude Code que consulta o acervo local do projeto leis-abertas pela CLI `leis` e devolve só o trecho pedido (artigo, súmula ou tema), com o link da fonte oficial e a data da base. Ela também orienta quando ir para a web e como citar sem alucinar: marcar `[CONFERIR FONTE OFICIAL]`, checar revogação e nunca inventar número de artigo.

O texto da skill está em [leis-local/SKILL.md](leis-local/SKILL.md). O acervo **não é fonte oficial**: veja o [AVISO.md](../AVISO.md).

## Pré-requisitos

1. **Python 3.11 ou superior.** A CLI usa só a biblioteca padrão. O comando da skill é `python -I "D:/Claude/leis-abertas/leis" <subcomando>`, que executa a pasta `leis` e não exige `pip install`. Atenção: `python -I -m leis` não funciona, porque o `-I` tira a pasta atual do caminho de importação.
2. **Acervo**: uma pasta ou várias, em ordem de prioridade, separadas por `;` no Windows e `:` nos demais. Informe em `indexar --acervo`; as consultas seguintes usam as mesmas.
3. **Índice** `dados/indice.sqlite`, criado com `python -I "D:/Claude/leis-abertas/leis" indexar`. Para a busca no corpo (`texto`), use `indexar --com-texto`. Sem o índice, `norma` e `artigo` (normas federais) e `sumula` continuam funcionando; `buscar` e `texto` não, e a skill recorre ao fallback por arquivos (seção 6 do SKILL.md).

Teste rápido, antes de instalar a skill:

```
python -I "D:/Claude/leis-abertas/leis" artigo "lei 4504/1964" 95
```

Deve aparecer o texto do art. 95 e, no fim, um rodapé com título, fonte e data da base.

## Instalação

Copie a pasta `leis-local` para `~/.claude/skills/`, de modo que exista `~/.claude/skills/leis-local/SKILL.md`.

PowerShell (Windows):

```powershell
New-Item -ItemType Directory -Force "$HOME\.claude\skills" | Out-Null
Copy-Item -Recurse -Force "D:\Claude\leis-abertas\skill\leis-local" "$HOME\.claude\skills\"
```

Bash (Git Bash, Linux, macOS; ajuste o caminho de origem):

```bash
mkdir -p ~/.claude/skills
cp -r /d/Claude/leis-abertas/skill/leis-local ~/.claude/skills/
```

Abra uma nova sessão do Claude Code. Para conferir, peça "o que diz o art. 95 da lei 4504/1964?" ou chame `/leis-local`. Para valer só em um projeto, copie para `<projeto>/.claude/skills/`.

## Ajustar o caminho do projeto

O SKILL.md assume o projeto em `D:/Claude/leis-abertas` e o acervo em `D:/Claude/Leis REPO`, sempre com barras normais. Se estiverem em outro lugar, abra o `SKILL.md` instalado em um editor de texto e use Localizar e Substituir nessas duas sequências, em todo o arquivo. Salve como UTF-8 sem BOM.

As frases com data sobre a cobertura (em 23/10/2026: Paraná só com a Constituição e as ECs; BCB e MAPA a partir de 2020; MCR consolidado ausente) são retratos do momento. Revise-as quando a coleta do Paraná avançar ou novos órgãos e anos entrarem no acervo.

## Permissões (opcional)

Cada consulta executa `python -I "D:/Claude/leis-abertas/leis" ...` e pode pedir confirmação a cada chamada. Para evitar isso, adicione uma regra de permissão para esse comando nas configurações do Claude Code. A decisão é do titular: a skill não altera nenhuma configuração.

## Atualizar ou remover

Para atualizar, copie a pasta de novo (sobrescreve). Para remover, apague `~/.claude/skills/leis-local`.
