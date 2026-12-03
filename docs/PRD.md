# PRD — Acervo aberto de legislação e jurisprudência consolidada brasileira

> **Nome:** `leis-abertas`
> **Versão:** 0.2 · **Data:** 03/12/2026 (a seção 5 registra os testes de 22/10/2026; o que mudou depois está na seção 11)
> **Responsável:** `moreiranetogit`
> **Licença pretendida:** MIT (código). Textos normativos sem proteção autoral (Lei 9.610/98, art. 8º, IV).

---

## 1. Problema

Pesquisar o texto literal de uma norma hoje depende de portais oficiais lentos, instáveis e heterogêneos (Planalto, Senado, Casa Civil do PR, sites de tribunais). Para quem trabalha com IA, há um custo extra: cada consulta à web consome muitos tokens e, quando a página é resumida por um modelo intermediário, a redação literal pode ser alterada.

O projeto `ctresb/leis` (MIT) mostrou que é possível reunir o ordenamento em Markdown com metadados. Ele tem, porém, quatro limitações para o nosso uso:

1. **Paraná zerado** na esfera estadual (só Constituição e ECs 55–61), apesar de o portal oficial do PR ser coletável.
2. **Sem jurisprudência estadual** e sem enunciados (TJPR, Turmas Recursais, FONAJE, Jornadas do CJF).
3. **Dependência de um único mantenedor** para atualizar o acervo.
4. **Feito para macOS** (OCR pelo Vision da Apple, `textutil`), pesado (histórico de ~4 GB, pasta de scripts com 1,4 GB de manifestos JSON) e com nomes de arquivo inválidos no Windows.

## 2. Objetivos

- **O1.** Acervo local, pesquisável em milissegundos, do texto literal de normas e súmulas, com link para a fonte oficial em cada arquivo.
- **O2.** Cobertura completa da legislação do **Paraná** (leis, LCs, decretos, ECs, Constituição) e da jurisprudência consolidada estadual e superior.
- **O3.** **Atualização mensal autônoma**, feita a partir das fontes oficiais, independente de terceiros, com relatório do que mudou e alerta quando um coletor falhar.
- **O4.** Ferramenta de consulta (CLI e skill para Claude) que devolva **só o trecho necessário** (artigo, súmula), economizando tokens.
- **O5.** Projeto aberto (MIT), reproduzível em **Windows, Linux e macOS**, que outras pessoas possam clonar e usar.

## 3. Não-objetivos

- Não é fonte oficial e não substitui o Diário Oficial. Todo arquivo traz esse aviso e o link da origem.
- Não cobre jurisprudência comum (acórdãos isolados). Só a consolidada: súmulas, temas, enunciados, teses.
- Não contorna bloqueios, CAPTCHAs ou `robots.txt` (ver seção 8).
- Não cobre, na versão 1, os demais estados e municípios além do PR. A arquitetura deve permitir incluí-los depois.

## 4. Usuários

1. **Advogado com IA (uso primário):** consulta via skill do Claude; quer o texto exato de um artigo ou súmula, com link oficial, sem gastar tokens com página inteira.
2. **Profissional do Direito sem IA:** consulta via CLI ou navegando os arquivos Markdown.
3. **Desenvolvedor ou pesquisador:** usa o acervo como base de dados (Markdown com YAML, índice SQLite).

## 5. Escopo por fonte (estado verificado em 22/10/2026)

Legenda: **[T]** testado por acesso real · **[L]** apenas pesquisado · **INCERTO** a confirmar.

### 5.1 Legislação

| Conjunto | Fonte | Situação |
|---|---|---|
| Federal (leis, LCs, decretos, MPs, ECs) | Base inicial importada de `ctresb/leis` (MIT); atualização por Planalto (texto compilado) + API de dados abertos do Senado (`legis.senado.leg.br/dadosabertos/legislacao/lista`, JSON sem chave) | [T] ambos respondem |
| Atos infralegais federais (MAPA, BCB/CMN, RFB, MTE, INSS etc.) | DOU, Seção 1: `in.gov.br/leiturajornal?data=DD-MM-AAAA&secao=do1` (JSON embutido no HTML) | [T]. INLABS (XML oficial do DOU) estava em manutenção no teste: INCERTO |
| **Paraná** (Constituição, ECs, leis, LCs, decretos) | Casa Civil PR: `legislacao.pr.gov.br` | [T] viável: sem login, sem bloqueio, ~0,5 s por ato, ~400 mil atos (estimativa, INCERTO) |
| Municípios do PR | Base importada (124 municípios) | sem coletor próprio na v1 |

**Detalhes do portal do PR** (verificados): metadados (tipo, número, data, publicação no DIOE) em `exibirAto.do?action=iniciarProcesso&codAto=N`; versões compilada, original e alterada em `exibirAto.do?action=localizarAto&...&tipoVisualizacao=compilado|original|alterado`; listagem por tipo e ano por POST em `pesquisarAto.do?action=listar&opt=tm`. Conferido: `codAto=9371` = Lei 11.054/1995 (Lei Florestal). Pontos de atenção: (i) não há campo de situação (vigente/revogada), só marcas no texto; (ii) o texto "compilado" ainda traz dispositivos revogados marcados, que o coletor precisa tratar; (iii) uma norma pode ter vários `codAto` (corrigendas); (iv) anexos em PDF: mecanismo INCERTO.

### 5.2 Jurisprudência consolidada e enunciados

| Conjunto | Fonte | Situação |
|---|---|---|
| STF: súmulas e súmulas vinculantes | PDF oficial compilado (súmulas 1 a 736) + páginas `portal.stf.jus.br/jurisprudencia/...` | [T] PDF 200 (3,4 MB) |
| STF: repercussão geral | `sistemas.stf.jus.br/repgeral/votacao?tema=N` (JSON, não documentado) | [T] responde; estabilidade INCERTA |
| STJ: súmulas | caderno oficial em PDF (fonte usada pela base inicial) | SCON retorna 403 (bloqueio): não usar |
| STJ: repetitivos | `processo.stj.jus.br/repetitivos/temas_repetitivos/` (HTML) | [T] 200 |
| TST: súmulas, OJs, precedentes normativos | portal `jurisprudencia.tst.jus.br` | **[T] `robots.txt` proíbe tudo (`Disallow: /`)**: não raspar; buscar PDF oficial ou manter a base importada, com atualização semiautomática |
| TJPR: súmulas | `tjpr.jus.br/jurisprudencia-sumulas` (conteúdo dinâmico) | [T] 200, endpoint dos dados INCERTO |
| TJPR: enunciados das Turmas Recursais | `tjpr.jus.br/enunciados-turmas-recursais` | [T] 200, conteúdo dinâmico, INCERTO |
| FONAJE (cível, criminal, Fazenda Pública) | sem fonte oficial estável (domínio próprio fora do ar; CNJ, INCERTO) | coleta semiautomática a cada encontro |
| CJF: Jornadas (Civil, Comercial, Processual Civil etc.) | `cjf.jus.br/enunciados/` (pesquisa por formulário) | [T] 200; exportação INCERTA |
| TNU, TRF4, TCU | base importada | manter; avaliar coletor depois |

## 6. Requisitos funcionais

**RF1. Formato do acervo.** Um arquivo `.md` por norma, súmula ou enunciado, com cabeçalho YAML compatível com `ctresb/leis` (`titulo`, `tipo`, `numero`, `data`, `ementa`, `revogada`, `versao_texto`, `fonte`, `baixado_em`, mais `uf`, `tribunal` e `orgao` quando houver). Vocabulário de tipos canônico. Nomes de arquivo **saneados** (só `a-z0-9-.`), válidos em qualquer sistema.

**RF2. Coletores.** Um por fonte, idempotentes (rodar duas vezes não duplica nada), com limite de requisições por segundo, retentativas e registro de falhas em `_falhas.jsonl`. Cada coletor grava o bruto comprimido (fora do git) e o Markdown.

**RF3. Coletor do Paraná (prioridade 1).** Enumera Leis, LCs, Decretos, ECs e Constituição pela pesquisa por tipo e ano. Grava a versão compilada, limpando os dispositivos revogados, com a original disponível sob demanda. Agrupa corrigendas na norma principal. Valida a cobertura contra uma contagem por ano.

**RF4. Índice de busca.** Arquivo SQLite (FTS5, que já vem no Python) com metadados e texto. Reconstruído a partir do acervo em uma execução. Consultas em menos de 200 ms.

**RF5. CLI `leis`:**
- `leis norma "lei 4504/1964"` → metadados e caminho;
- `leis artigo "lei 4504/1964" 95` → só o artigo, com link oficial;
- `leis sumula stj 369` → texto da súmula;
- `leis buscar "arrendamento rural" [--tipo --uf --orgao --desde]` → lista ranqueada pela ementa;
- `leis texto "termos"` → busca no corpo, com trechos.

Saída em texto curto ou JSON (`--json`).

**RF6. Skill para Claude.** Usa a CLI como primeira opção para lei federal, lei do PR, ato regulatório, súmula e enunciado. Toda resposta informa a data da base e o link oficial. Vai para a web quando: a norma for posterior à última atualização, não constar da base, ou o arquivo indicar texto vazio ou OCR falho.

**RF7. Agente de atualização mensal.**
1. Lê as edições do mês do DOU e lista as normas federais novas ou alteradas.
2. Baixa de novo o texto compilado dessas normas.
3. Consulta no portal do PR os atos novos do período.
4. Roda os coletores de jurisprudência.
5. Reconstrói o índice.
6. Faz commit e push no repositório de dados.

**RF8. Relatório de mudanças.** A cada execução, um `ATUALIZACOES/AAAA-MM.md` com normas novas, alteradas e revogadas, por esfera e tema. Pode alimentar alertas (ex.: skill de radar jurídico).

**RF9. Alerta de falha.** Se um coletor falhar, ou trouxer volume muito abaixo do esperado, a execução marca o relatório como incompleto e avisa. Nunca falha em silêncio.

## 7. Requisitos não funcionais

- **RNF1. Multiplataforma:** Python 3.11+, só biblioteca padrão no núcleo. PDF e OCR por dependências opcionais e portáveis (ex.: `pypdf`, Tesseract), nunca ferramentas exclusivas do macOS.
- **RNF2. Tamanho:** o GitHub recomenda repositórios bem abaixo de 5 GB. **Decisão proposta: separar em dois repositórios:**
  - `leis-abertas` (código, CLI, skill, documentação): pequeno, MIT;
  - `leis-abertas-acervo` (dados Markdown), começando de um snapshot sem o histórico de ~4 GB do original, com commits mensais.
  O índice SQLite é gerado localmente ou publicado como anexo de Release, nunca versionado.
- **RNF3. Rastreabilidade:** cada arquivo tem `fonte` e `baixado_em`. Cada atualização tem commit próprio e relatório.
- **RNF4. Cortesia com servidores:** no máximo ~2 requisições por segundo por host, User-Agent identificado com o nome do projeto, coleta incremental (só o que mudou).
- **RNF5. Testes:** testes unitários de parsers com HTML gravado (sem rede) e um teste de fumaça por coletor.

## 8. Conformidade e riscos

| Risco | Mitigação |
|---|---|
| Texto com erro de conversão citado em peça | Aviso em todo arquivo e no README; skill exige conferir a fonte oficial antes de citar; link sempre presente |
| Defasagem (norma alterada após a coleta) | Atualização mensal (RF7) e data da base exibida em toda resposta (RF6) |
| Coletor quebra porque o site mudou | Alerta de falha (RF9) e testes com HTML gravado (RNF5) |
| Fontes com bloqueio: STJ SCON (403), TST (`robots.txt` proíbe), ALEP (reCAPTCHA), LexML (desafio anti-bot intermitente) | Política: **respeitar `robots.txt` e nunca contornar bloqueio**. Usar fonte alternativa oficial (PDF, API) ou atualização semiautomática |
| Licença | Código MIT. Textos oficiais livres (Lei 9.610/98, art. 8º, IV, conferido na base local). Manter o aviso de copyright do `ctresb/leis` sobre o que for reaproveitado do código ou da base |
| Exposição do mantenedor | Aviso claro de ausência de garantia (já embutido na MIT); nenhum dado pessoal ou de cliente nos repositórios públicos; skills e configurações internas de trabalho ficam fora do repositório público |
| Enunciados sem fonte oficial estável (FONAJE) | Marcar `fonte` com a origem exata e `versao_texto` com a edição; revisar manualmente a cada encontro |

## 9. Fases e critérios de aceite

**Fase 0 — Fundação**
- Criar os dois repositórios na conta pessoal: README, LICENSE (MIT), aviso de não oficialidade e CONTRIBUTING.
- Importar o snapshot do acervo atual: federal, jurisprudência, tratados, reguladores selecionados e PR, com nomes saneados.
- *Aceite:* clone limpo funciona no Windows, sem erro de caminho.

**Fase 1 — Consulta**
- Índice SQLite, CLI `leis` e skill.
- *Aceite:* `leis artigo "lei 4504/1964" 95` devolve o artigo em menos de 1 s; a skill responde a 10 perguntas de teste com o texto correto e o link oficial.

**Fase 2 — Paraná**
- Coletor do PR (RF3).
- *Aceite:* Constituição, ECs, LCs e Leis do PR de 1989 a 2026 na base. Contagem por ano conferida contra a pesquisa do portal. Amostra de 30 normas conferida no texto oficial (Lei 11.054/1995 e LC 108/2005 entre elas).

**Fase 3 — Jurisprudência consolidada**
- Súmulas do TJPR, enunciados das Turmas Recursais do PR, FONAJE e Jornadas do CJF; atualização de STF e STJ.
- *Aceite:* cada conjunto com contagem e data da última edição documentadas.

**Fase 4 — Atualização autônoma**
- Agente mensal (RF7 a RF9), agendado.
- *Aceite:* dois ciclos mensais seguidos com relatório gerado, commit publicado e um teste de falha simulada que dispare o alerta.

## 10. Questões em aberto

1. ~~Nome do projeto.~~ Definido: `leis-abertas`.
2. Quando publicar o `leis-abertas-acervo`.
3. Onde roda o agente mensal: no computador do mantenedor, em agente agendado na nuvem, ou no GitHub Actions? Tempo de execução e acesso às fontes a medir.
4. INLABS (XML oficial do DOU): confirmar cadastro e termos quando sair da manutenção.
5. TJPR e CJF: localizar o endpoint de dados por trás das páginas dinâmicas.
6. TST: localizar compilação oficial em PDF que não esteja vedada pelo `robots.txt`.
7. Incluir outros estados na v1 ou só a partir da v2?

## 11. O que mudou desde a versão 0.1

- **DOU (`in.gov.br`)**: passou a responder 403 depois da primeira consulta. O script `atualizacao/dou.py` existe, mas não é fonte confiável. O INLABS passa a ser a alternativa prioritária, ainda não avaliada.
- **Leis federais novas**: a API de dados abertos do Senado funciona e é a base da checagem periódica (`atualizacao/lacunas_federais.py`).
- **Portal do Paraná**: a pesquisa rápida respondeu 403 depois de cerca de 14 consultas seguidas. A coleta segue pelas listagens, em ritmo lento (3 s ou mais entre requisições), e para no primeiro 403 ou 429.
- **FONAJE**: há fonte estável, `fonaje.amb.com.br`. Coletor pronto.
- **TST**: o livro oficial em PDF, em `www.tst.jus.br`, permite a coleta sem usar o host que proíbe robôs. Coletor pronto.
- **STJ, súmulas**: o PDF oficial de verbetes cobre as súmulas 1 a 676. Coletor pronto. A base inicial trazia como vigentes súmulas já canceladas; ver `stj-sumulas-divergencias.md`.
- **CJF**: o `robots.txt` do site não pôde ser lido. Enquanto isso não se resolve, os enunciados das Jornadas e o coletor ficam fora da publicação.
- **Frequência das revisões**: semanal para leis federais (consulta leve à API do Senado) e mensal para súmulas, enunciados e Paraná.
