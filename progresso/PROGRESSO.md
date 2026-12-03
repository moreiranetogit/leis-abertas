# Progresso — leis-abertas

Gerado em 2026-12-03T18:16:18-03:00 por `scripts/progresso.py`. Conta a base importada de ctresb/leis e o acervo próprio (leis-abertas-acervo); cada série vale pelo maior dos dois.

**Projeto:** 29/45 tarefas (64%) · **Acervo:** 144.559 documentos

## Fases

| Fase | Feitas | % |
|---|---:|---:|
| Fase 0 — Fundação | 11/13 | 85% |
| Fase 1 — Consulta | 5/7 | 71% |
| Fase 2 — Paraná | 2/6 | 33% |
| Fase 3 — Jurisprudência consolidada | 7/9 | 78% |
| Fase 4 — Atualização autônoma | 4/10 | 40% |

### Fase 0 — Fundação

- [x] Instalar base inicial (ctresb/leis) em checkout parcial
- [x] Mover projeto para o disco D:
- [x] Instalar e autenticar GitHub CLI
- [x] Redigir PRD v0.1
- [x] Painel de progresso (script + mod)
- [x] Definir nome e visibilidade dos repositórios
- [x] Criar repositório de código (README, LICENSE MIT, aviso)
- [ ] Criar repositório de acervo com snapshot saneado
- [x] Clone limpo do código funcionando no Windows
- [x] Estrutura local do repositório (git init, sem publicar)
- [x] Exportador do acervo com nomes saneados
- [x] Publicar o repositório de código no GitHub
- [ ] Publicar o acervo e testar clone limpo no Windows

### Fase 1 — Consulta

- [x] Índice SQLite FTS5
- [x] CLI leis (norma, artigo, sumula, buscar, texto)
- [x] Skill de consulta para o Claude
- [x] Bateria de 10 perguntas de teste aprovada
- [x] Corrigir forma de execução da CLI no README e na skill
- [ ] Índice com corpo completo (busca no texto)
- [ ] Fazer a CLI ler também o acervo próprio (súmulas corrigidas, PR, FONAJE)

### Fase 2 — Paraná

- [x] Coletor legislacao.pr.gov.br (metadados + compilado)
- [x] Tratamento de revogados e corrigendas
- [ ] Contagem por ano conferida contra o portal
- [ ] Amostra de 30 normas conferida no texto oficial
- [ ] Coleta completa PR 1989-2026 (lenta, sem bloqueio)
- [ ] Fechar lacunas das leis de 2024 (409 de 419)

### Fase 3 — Jurisprudência consolidada

- [x] Súmulas do TJPR
- [x] Enunciados das Turmas Recursais do PR
- [x] Enunciados do FONAJE
- [x] Enunciados das Jornadas do CJF
- [ ] Atualização de STF e STJ
- [x] Súmulas STJ 650-676 (PDF VerbetesSTJ)
- [x] Coletor FONAJE (fonaje.amb.com.br)
- [x] Coletor TST (livro oficial em PDF)
- [ ] Decidir coleta do CJF (robots.txt ilegível)

### Fase 4 — Atualização autônoma

- [ ] Agente mensal via DOU + portal do PR
- [ ] Relatório mensal de mudanças
- [ ] Alerta de falha de coletor
- [ ] Dois ciclos mensais completos
- [x] Verificador de lacunas federais (API do Senado)
- [x] Monitor do DOU (script pronto; site bloqueou o teste)
- [ ] Avaliar INLABS como fonte do DOU
- [x] Incluir LC 238/2026 que falta no acervo
- [x] Programar revisões semanal e mensal
- [ ] Baixar o texto das leis federais novas (hoje a revisão só detecta)

## Acervo

| Grupo | Série | Atual | Meta | % | Origem da meta |
|---|---|---:|---:|---:|---|
| Federal | Constituição Federal | 1 | 1 | 100% | ctresb/leis plano.py |
| Federal | Emendas constitucionais | 172 | 172 | 100% | ctresb/leis plano.py |
| Federal | Leis ordinárias | 16.784 | 16.883 | 99% | ctresb/leis plano.py |
| Federal | Leis complementares | 239 | 239 | 100% | ctresb/leis plano.py |
| Federal | Decretos-leis | 12.376 | 12.378 | 100% | ctresb/leis plano.py |
| Federal | Medidas provisórias | 7.499 | 7.497 | 100% | ctresb/leis plano.py |
| Federal | Decretos (numerados e não numerados) | 98.872 | ? | — | universo a medir |
| Paraná | Constituição e emendas do PR | 61 | ? | — | a medir no portal do PR |
| Paraná | Leis e leis complementares do PR | 770 | ? | — | a medir no portal do PR |
| Paraná | Decretos do PR | 0 | ? | — | a medir no portal do PR |
| Paraná | Normas municipais do PR | 1.306 | ? | — | universo a medir |
| Jurisprudência | STF — súmulas vinculantes | 62 | 62 | 100% | ctresb/leis plano.py |
| Jurisprudência | STF — súmulas | 736 | 736 | 100% | ctresb/leis plano.py |
| Jurisprudência | STF — repercussão geral | 1.494 | 1.489 | 100% | ctresb/leis plano.py |
| Jurisprudência | STJ — súmulas | 676 | 676 | 100% | VerbetesSTJ.pdf (dez/2025) |
| Jurisprudência | STJ — repetitivos | 1.474 | 1.474 | 100% | ctresb/leis plano.py |
| Jurisprudência | TST — súmulas e OJs | 1.292 | 1.292 | 100% | livro oficial TST 2025 (súmulas, OJs e PNs) |
| Jurisprudência | TJPR — súmulas | 83 | ? | — | a medir |
| Jurisprudência | Turmas Recursais PR — enunciados | 66 | ? | — | a medir |
| Jurisprudência | FONAJE — enunciados | 328 | 328 | 100% | fonaje.amb.com.br (57º Encontro, mai/2026) |
| Jurisprudência | CJF — enunciados das Jornadas (suspenso) | 0 | ? | — | a medir |
| Jurisprudência | TJPR — enunciados das Câmaras | 268 | ? | — | a medir |
