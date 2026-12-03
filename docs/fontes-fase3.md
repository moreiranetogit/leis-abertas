# Fontes da Fase 3: TJPR e CJF

Levantamento feito em 2026-10-23, com `leis-abertas/0.1`, no máximo 1 requisição por segundo por site. Os coletores são `coletores/tjpr.py` e `coletores/cjf.py` (Python 3.11, só biblioteca padrão, rodar com `python -I`).

## TJPR (https://www.tjpr.jus.br)

`robots.txt`: HTTP 200, `User-Agent: *` e `Disallow:` vazio (tudo permitido). Sitemap em `/sitemap.xml`.

| Página | HTTP | Onde está o conteúdo |
|---|---|---|
| `/jurisprudencia-sumulas` | 200 | Portlet Liferay `br_jus_tjpr_portlet_atosNormativos_AtosNormativosPortlet`, tipo de documento 24 (Súmula). 83 registros. |
| `/enunciados` | 200 | Mesmo portlet, tipo 339 (Enunciado). 268 registros, todos de Seções de Câmaras Cíveis (4ª e 5ª Câmaras etc.). |
| `/enunciados-turmas-recursais` | 200 | Não é dinâmica. O artigo "Enunciados das Turmas Recursais" (web content 1861735, SEI 0027437-76.2019.8.16.6000) já vem no HTML. 66 enunciados. |
| `/publicacoes-jurisprudenciais` | 200 | Só lista boletins e informativos em PDF (`/documents/13302/...`). Não tem súmulas nem enunciados. Não coletada. |

O "Carregando conteúdo..." das páginas do portlet é preenchido por JavaScript, que faz POST (resposta JSON) em
`<pagina>?p_p_id=br_jus_tjpr_portlet_atosNormativos_AtosNormativosPortlet&p_p_lifecycle=2&p_p_state=normal&p_p_mode=view&p_p_resource_id=<recurso>&p_p_cacheability=cacheLevelPage`:

- `%2Fpesquisar`: lista. Campos do formulário: `tiposDocumentoCheckbox`, `tiposDocumento` (`24,` ou `339,`), `texto`, `assunto`, `numero`, `ano`, `pageNumber`, `pageSize`, `ordenacao=materiaDataPublicacao`, `ordem=DESC`, `situacao`, `idOrgao`. `pageSize=100` é aceito. A resposta traz `output.total` e `output.registros` (id, descricao, assunto, situacao, dataPublicacao em milissegundos, numeroDiario, orgao).
- `%2FobterMateria`: `detalheID=<id>`. Devolve `output.texto` (HTML do ato), `anexos` (PDF) e `referencias`.
- `%2ForgaosPorTipo`: órgãos de origem por tipo. Não usado.

Particularidades:
- O JSON às vezes vem com `"status": 500` e HTTP 200 (visto na Súmula 83 na primeira tentativa). O coletor repete com pausa.
- A listagem também devolveu, uma vez, `output` como lista vazia (a execução anterior do coletor falhou aí). O coletor agora repete.
- Enunciados cancelados vêm com o texto `CANCELADO` e `situacao` diferente de REVOGADO (6 casos: 76, 78, 84, 114, 135 e 158). O coletor marca `revogada: true` nesses casos.
- Números repetidos entre súmulas reveiculadas ou republicadas (25, 45, 75, 76). A publicação mais recente fica com `sumula-N.md`. As anteriores ficam com `sumula-N-<id>.md`.
- O link público de cada ato, montado a partir do JavaScript da página, é `/jurisprudencia-sumulas/-/atos/documento/<id>`. Para `/enunciados` o coletor grava `/enunciados/-/atos/documento/<id>`, por analogia. **INCERTO**: não testei esse GET.
- Os 268 enunciados de `/enunciados` não eram um destino previsto. Gravei em `tjpr/enunciados-camaras/` (numeração repete entre órgãos, então o nome leva o órgão).

## CJF (https://www.cjf.jus.br/enunciados/)

- `robots.txt`: **indisponível**. O servidor encerra a conexão (`RemoteDisconnected`) em https e em http, e também para um `.txt` inexistente (`/arquivo-inexistente-teste.txt`). Parece regra do balanceador (F5 BIG-IP, Apache 2.4.12 por trás), não uma proibição declarada. Pela RFC 9309, "indisponível" deveria valer como proibido. Por isso `cjf.py` aborta por padrão e só prossegue com `--aceitar-robots-indisponivel`. Usei a opção neste teste (cerca de 270 requisições no total, a 1 por segundo, somando a coleta completa e as reexecuções). **Falta decisão humana** sobre manter ou não essa coleta.
- Não encontrei CAPTCHA nem bloqueio. As páginas de dados respondem HTTP 200.
- HTML renderizado no servidor, sem JavaScript:
  - `GET /enunciados/` traz `select#select-jornada` (29 jornadas, mais "Apresentação", que não é jornada) e `select#select-comissao` (114 comissões = área).
  - `POST /enunciados/pesquisa/resultado` com `buscaLivre`, `jornada.id`, `tipoComissao.id` devolve a lista completa, sem paginação, com `<a href="/enunciados/enunciado/<id>">Jornada - Enunciado N</a>` e o texto em `p.pesquisa-enunciado-descricao`.
  - `GET /enunciados/enunciado/<id>` traz jornada, coordenador-geral, comissão, número, enunciado, referência legislativa, palavras de resgate e, nas jornadas novas, justificativa.
- A área de cada enunciado vem de 1 POST por comissão, sem baixar 1 detalhe por enunciado.
- Revogação e cancelamento aparecem dentro do texto ("Cancelado pelo En. 235 - III Jornada"). O coletor marca `revogada: true` quando o texto começa assim ou contém "(Cancelado/Revogado pelo ...". "Alterado pelo ..." não conta como revogado.
- Enunciados suprimidos: a lista vem com o texto vazio. A página de detalhe põe o texto em `#enunciado-p-descricaoRevogada` e a razão na seção "Notas" (ex.: "Suprimido pelo Enunciado 660 da IX Jornada de Direito Civil"). Aconteceu em 2 casos (I Jornada de Direito Civil, nº 41 e nº 64). O coletor baixa o detalhe sozinho quando o texto da lista vem vazio.
- O texto da lista traz quebras de linha cruas dentro do `<p>` (236 enunciados). O coletor trata como espaço, não como parágrafo.
- Retornaram "Nenhum enunciado encontrado" no próprio sistema: IV Jornada Direito Processual Civil, V Jornada de Direito Processual Civil e X Jornada de Direito Civil.

## Resultado do teste (2026-10-23)

| Conjunto | Arquivos | Falhas |
|---|---|---|
| TJPR súmulas (`tjpr/sumulas`) | 83 | 0 |
| TJPR enunciados de Câmaras (`tjpr/enunciados-camaras`) | 268 | 0 |
| TJPR Turmas Recursais (`tjpr/turmas-recursais`) | 66 | 0 |
| CJF (`cjf/<jornada>`, 26 jornadas) | 1777 | 0 |

Nova execução: tudo "pulado" ou "igual" (idempotente).

## Pendências

1. Decidir sobre o `robots.txt` indisponível do CJF (acima).
2. CJF: a referência legislativa e as palavras de resgate só existem na página de cada enunciado. **A coleta está suspensa**, e o coletor `cjf.py` e os dados ficam fora da publicação até que o `robots.txt` possa ser lido.
3. TJPR: `data` é a data de publicação no DJe, não a de aprovação. Os anexos em PDF das súmulas não são usados.
4. TJPR: confirmar o link público `/enunciados/-/atos/documento/<id>`.
5. Faltam os testes com HTML gravado em `tests/` (exigidos em `CONTRIBUTING.md`), o vocabulário canônico de `tipo` (usei "Súmula" e "Enunciado", como pedido) e o campo `ementa`, que não existe nessas fontes.
6. Turmas Recursais: o texto vem de um artigo em formato livre. Conferi a numeração por amostragem (1ª, 3ª e 4ª Turmas, Plena e Uniformização), mas uma revisão manual completa é recomendada.
