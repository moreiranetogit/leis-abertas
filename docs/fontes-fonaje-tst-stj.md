# Fontes para FONAJE, TST e STJ

> **Pesquisa de:** 23/10/2026 · **Projeto:** `leis-abertas` (acervo aberto, MIT)
> **Método:** `User-Agent` descritivo (`leis-abertas-research/0.1 (+MIT open archive)`); `robots.txt` consultado antes de cada host; poucas requisições (cerca de 75 no total, incluindo a leitura de 4 PDFs e de páginas HTML para inspeção); nenhum bloqueio, CAPTCHA ou `robots.txt` foi contornado.
> **Legenda:** **[T]** testado por acesso real (HTTP verificado nesta pesquisa) · **[L]** apenas lido em resultado de busca ou página, sem teste próprio · **INCERTO** a confirmar.

---

## Resumo

| Item | Melhor fonte hoje | Estado |
|---|---|---|
| **FONAJE** | Site do próprio Fórum, `fonaje.amb.com.br` (3 páginas HTML), conferido com as 3 páginas do CNJ | Último encontro realizado: **57º, Rio Branco/AC, 27 a 29/05/2026**. Próximo: 58º, João Pessoa/PB, 17 a 19/11/2026. Último enunciado: **Cíveis 178** (177 no CNJ), **Criminais 133**, **Fazenda Pública 17**. |
| **TST** | `www.tst.jus.br/documents/d/guest/livrointernet-12-pdf` (Livro de Súmulas, OJs e PNs, edição 2025) | PDF de 3,2 MB, atualizado até a **Res. 225/2025** (DEJT 30/06 a 02/07/2025). `www.tst.jus.br` permite robôs; só `jurisprudencia.tst.jus.br` proíbe. |
| **STJ** | `scon.stj.jus.br/docs_internet/.../VerbetesSTJ.pdf` (enunciados, dez/2025) | Última súmula: **676** (11/12/2024). O caderno `SumulasSTJ.pdf` ainda responde 200, mas **parou na Súmula 649 (maio/2021)**. |

---

## 1. FONAJE

### 1.1 Encontros (calendário)

| Encontro | Local | Datas | Teste | Base |
|---|---|---|---|---|
| 54º | Cuiabá/MT | 27 a 29/11/2024 | local [T], datas [L] | Anotação "LIV FONAJE, Cuiabá-MT" nos enunciados cíveis 174 e 175 (AMB); datas em resultado de busca (TJMA) |
| 55º | Fortaleza/CE | 28 a 30/05/2025 | [T] | Anotação nos enunciados cíveis 102, 103 e 177 (AMB) |
| 56º | Porto Alegre/RS | 12 a 14/11/2025 | [T] | `fonaje.amb.com.br/proximos-eventos/` |
| **57º** | **Rio Branco/AC** | **27 a 29/05/2026** | [T] | Idem; anotação nos enunciados cível 178 e FP 3 e 6 (AMB e CNJ) |
| 58º | João Pessoa/PB | 17 a 19/11/2026 | [T] (agendado, ainda não ocorreu em 23/10/2026) | `fonaje.amb.com.br/proximos-eventos/` |

Também consta na mesma página o Congresso Brasileiro de Juizados Especiais (Foz do Iguaçu/PR, 17 a 19/09/2025, 30 anos da Lei 9.099). Não é encontro ordinário e nenhuma lista cita enunciado dele (INCERTO se produziu algum).

### 1.2 Último enunciado por matéria

| Matéria | Faixa | Último (AMB) | Último (CNJ) | Mudanças recentes (conforme anotações das listas) |
|---|---|---|---|---|
| **Cíveis** | 1 a 178 | **178** (57º): "Não se conhece de Incidente de Uniformização de Jurisprudência que implique reexame de matéria de fato" | 177 (mesmo texto; o CNJ **não traz** o 177 da AMB) | 55º: revogados o 102 e o 103; criados o 176 (relator só dá provimento nas hipóteses do art. 932, V, do CPC) e o 177 (relator nega seguimento ou nega provimento nas hipóteses do art. 932, III e IV). 56º: nova redação do 15 e do 121 (nota "LVI FONAJE" na AMB). 57º: criado o 178. |
| **Criminais** | 1 a 133 | **133** (56º, Porto Alegre): cautelares do art. 319 do CPP cabíveis no JECrim | 133 | 55º: criados o 131 (termo inicial da restrição do art. 76, §4º, da Lei 9.099) e o 132 (diligências do MP na fase de investigação). 56º: criado o 133. |
| **Fazenda Pública** | 1 a 17 | **17** (55º, Fortaleza): execução invertida cabível | 17 | 57º: **revogados o 3 e o 6**. O 4 está cancelado desde o XXIX encontro. |

### 1.3 Fontes testadas

| # | URL exata | Teste | HTTP | Formato | Oficial? | robots permite? | Data / última edição | Observações |
|---|---|---|---|---|---|---|---|---|
| F1 | `https://fonaje.amb.com.br/enunciados/` | [T] | 200 | HTML (WordPress) | Sim: site do próprio Fórum, hospedado pela AMB. O CNJ ("Para mais informações acesse") e o TJRS (56ª edição, "Site do Fonaje") apontam para ele. Não é órgão do Judiciário. | Sim. `fonaje.amb.com.br/robots.txt` (200): `User-agent: *`, só `/wp-admin/` vedado | `Last-Modified` 06/10/2026. Cíveis 1 a 178 | **Fonte primária recomendada.** Mantém o texto original dos revogados, com a anotação ao final. |
| F2 | `https://fonaje.amb.com.br/enunciados-criminais/` | [T] | 200 | HTML | Sim (idem) | Sim (idem) | `Last-Modified` 05/10/2026. Criminais 1 a 133 | Idem. |
| F3 | `https://fonaje.amb.com.br/enunciados-da-fazenda-publica/` | [T] | 200 | HTML | Sim (idem) | Sim (idem) | `Last-Modified` 05/10/2026. FP 1 a 17 | Idem. |
| F4 | `https://www.cnj.jus.br/programas-e-acoes/juizados-especiais/enunciados-fonaje/enunciados-civeis/` | [T] | 200 | HTML | Sim: CNJ (republicação institucional, não fonte primária) | Sim. `www.cnj.jus.br/robots.txt`: grupo `*` com `Allow: /` (as vedações listadas são só do Googlebot) | `Last-Modified` 23/10/2026 (pode ser regeneração de cache: INCERTO). Cíveis 1 a 177 | **Omite o enunciado 177 da AMB** (55º), o que desloca a numeração: o IUJ do 57º é 177 no CNJ e 178 na AMB. Revogados aparecem só como "Revogado/Cancelado", sem o texto. |
| F5 | `https://www.cnj.jus.br/programas-e-acoes/juizados-especiais/enunciados-fonaje/enunciados-criminais/` | [T] | 200 | HTML | Sim (CNJ) | Sim (idem) | `Last-Modified` 21/10/2026. Criminais 1 a 133 | Coincide com a AMB nos números. Os revogados 98 e 120 aparecem sem texto. |
| F6 | `https://www.cnj.jus.br/programas-e-acoes/juizados-especiais/enunciados-fonaje/enunciados-da-fazenda-publica/` | [T] | 200 | HTML | Sim (CNJ) | Sim (idem) | `Last-Modified` 23/10/2026. FP 1 a 17 | O 3 e o 6 aparecem só como "Revogado (57º Encontro)". |
| F7 | `https://www.cnj.jus.br/programas-e-acoes/juizados-especiais/enunciados-fonaje/` | [T] | 200 | HTML | Sim (CNJ) | Sim | `Last-Modified` 21/10/2026 | Página de apresentação (história e objetivos do Fórum), com os 3 links acima. A listagem `https://www.cnj.jus.br/category/acoes-e-programas/programas-de-a-a-z/juizados-especiais/` [T] (200) também aponta para as 4 páginas. |
| F8 | `https://fonaje.amb.com.br/proximos-eventos/` | [T] | 200 | HTML | Sim | Sim | `Last-Modified` 22/10/2026 | Calendário (56º, 57º e 58º). Sinal de que a AMB já listou o 58º. |
| F9 | `https://amb.com.br/wp-content/uploads/2025/06/55o-FONAJE.pdf` | [T] | 200 | PDF, 76.820 bytes | Sim (AMB, organizadora) | `amb.com.br/robots.txt` = 404 (sem regras declaradas) | `Last-Modified` 13/06/2025 | Só os enunciados e a moção aprovados no 55º, em texto parcial (as propostas 3 e 4 vêm só com a justificativa). **Não é lista consolidada.** |
| F10 | `https://fonaje.amb.com.br/wp-content/uploads/2026/06/CARTA-DE-RIO-BRANCO.pdf` | [T] só HEAD | 200 | PDF, 153.406 bytes | Sim | Sim | `Last-Modified` 03/06/2026 | Carta do 57º. Conteúdo não lido por inteiro: [L] pelo resumo da busca (não traz a lista de enunciados). |
| F11 | `https://fonaje.amb.com.br/wp-content/uploads/2025/07/EbookEnunciadosFonaje_Fev2020.pdf` | [T] só HEAD | 200 | PDF, 1.492.239 bytes | Sim | Sim | `Last-Modified` 21/07/2025 (conteúdo: "Fev2020") | Enunciados comentados com posição de fev/2020. **Desatualizado.** |
| F12 | `https://www.tjrs.jus.br/novo/institucional/1o-grau/juizados-especiais/fonaje/fonaje-enunciados-civeis/` (e `-criminais/`, `-da-fazenda-publica/`) | [T] | 200 (as 3) | HTML | Republicação do TJRS (não é o Fórum) | Sim. `tjrs.jus.br/robots.txt`, grupo `*`: `Allow: /novo/` | Cíveis até 173 (50º, Foz do Iguaçu); Criminais até 130 (49º); FP até 16 (49º) | **Desatualizado** (antes do 54º). |
| F13 | `https://www.tjpr.jus.br/documents/14797/10781721/Enunciados+C%C3%ADveis+do+FONAJE/fefb72ac-aae6-c407-d799-d0dff0d5475f?version=1.0` | [T] só HEAD | 200 | PDF, 368.412 bytes | Republicação do TJPR | Sim (`Disallow:` vazio) | `Last-Modified` 09/05/2017 | **Desatualizado** (só cíveis). |
| F14 | `https://www.tjsc.jus.br/documents/10181/190775/Enunciados+Fonaje+-+at%C3%A9+43/25c8f2b6-9b6c-409a-9dba-ea2b488e1e42` | [T] só HEAD | 200 | PDF, 129.612 bytes | Republicação do TJSC | Sim (`Disallow: /pesquisa`) | `Last-Modified` 10/09/2018; "atualizados até o 43º FONAJE" | **Desatualizado.** |
| F15 | `https://www.fonaje.com.br/`, `https://fonaje.com.br/`, `https://fonaje.cnj.jus.br/` | [T] | **sem resposta** (curl: HTTP 000, saída 6 = nome não resolve) | n/a | n/a | n/a | n/a | **Esses domínios não existem (DNS).** Explica a falha do teste anterior. Não usar. |
| F16 | TJSP (`tjsp.jus.br`), TJCE (`portal.tjce.jus.br/uploads/2015/07/consolidacao_enunciados_civeis_criminais.pdf`) | [L] | não testado | n/d | n/d | não verificado | TJCE: 2015 | Nenhuma lista atual do TJSP localizada (só notícias antigas): INCERTO. A consolidação do TJCE é de 2015: desatualizada. |
| F17 | `https://fonaje.tjac.jus.br/` (site do 57º) | [L] | não testado | n/d | n/d | não verificado | Regimento Interno do 57º em `fonaje.tjac.jus.br/wp-content/uploads/2026/02/Regimento_Interno_do_57_FONAJE.pdf` | Útil só para o evento; INCERTO se publica a lista de enunciados. |

### 1.4 Divergências entre AMB e CNJ

1. **Cíveis:** o CNJ não tem o enunciado 177 da AMB (o do relator que nega seguimento, 55º). Por isso o IUJ do 57º é **177 no CNJ** e **178 na AMB**. Pelo PDF do 55º (F9), as propostas 3 e 4 revogam o 102 e o 103 e pedem novos enunciados; a AMB tem os dois substitutos (176 e 177), o CNJ só o 176. Logo, a AMB parece correta e o CNJ incompleto (INCERTO: não há terceira fonte oficial).
2. **Revogados e cancelados:** a AMB mantém o texto original e anexa a anotação; o CNJ troca o texto por "Revogado" ou "Cancelado". Isso afeta os cíveis 102, 103, 86 e 165, os criminais 98 e 120 e os FP 3 e 6.
3. **Grafia e anotações:** diferenças pequenas ("Lei n. 9.099" × "Lei 9.099", presença da nota "Nova redação aprovada pelo LVI FONAJE") nos cíveis 15, 123, 135 e 162 a 164, nos criminais 8, 17, 32, 51, 52, 63, 65 e 122 e nos FP 12 e 14.
4. **Regra sugerida para o coletor:** AMB como fonte primária; CNJ só para conferência; qualquer divergência de **numeração** vai para o relatório mensal, não para o acervo.

### 1.5 Recomendação

- Coletar as 3 páginas da AMB (F1 a F3), com as 3 do CNJ (F4 a F6) para conferência: 6 requisições por rodada.
- Recoletar depois de cada encontro. O próximo é o **58º (17 a 19/11/2026)**. A defasagem entre o encontro e a atualização das páginas é INCERTA: em 23/10/2026 a AMB já trazia o 178, quase cinco meses depois do 57º, mas o `Last-Modified` da página (06/10/2026) não diz quando ele entrou.
- Monitorar por `HEAD` o `Last-Modified` da AMB (confiável) e do CNJ (pode ser dinâmico) e por hash do texto extraído.
- Não usar tribunais (F12 a F14) nem PDFs de 2017 a 2020.
- Os enunciados dos Juizados **Federais** (FONAJEF) são outro conjunto e não entram aqui.

---

## 2. TST

O portal `jurisprudencia.tst.jus.br` proíbe robôs. O `robots.txt` do host principal `www.tst.jus.br` é aberto, e nele está o livro oficial em PDF.

### 2.1 Fontes testadas

| # | URL exata | Teste | HTTP | Formato | Oficial? | robots permite? | Data / última edição | Observações |
|---|---|---|---|---|---|---|---|---|
| T1 | `https://www.tst.jus.br/livro-de-sumulas-ojs-e-pns` | [T] | 200 | HTML | Sim (TST) | **Sim.** `https://www.tst.jus.br/robots.txt` (200): `User-agent: *` com `Allow: /` | Mostra a versão vigente: "**Res. 225/2025 – DEJT divulgado em 30/6, 1º e 2/7/2025**", com links "Versão PDF" e "Versão RTF" | Página-mãe do livro. Serve para detectar nova edição (procurar uma nova linha "Res. N/AAAA"). |
| T2 | `https://www.tst.jus.br/documents/d/guest/livrointernet-12-pdf` | [T] | 200 | **PDF**, 3.248.661 bytes, texto extraível (cerca de 24 mil linhas) | Sim (TST, Coordenadoria de Jurisprudência) | Sim (idem) | `Last-Modified` 26/09/2025. Capa: "Brasília 2025". A Res. 225/2025 é a mais recente citada (42 menções); as seguintes na ordem de data são as Res. 219 e 220/2017 | **Fonte recomendada.** Códigos no texto: `SUM-1` a `SUM-463` (463 códigos distintos, sem lacuna); `OJ-SDI1-1` a `421`; `OJ-SDI1T-1` a `79`; `OJ-SDI2-1` a `158`; `OJ-SDC-1` a `38`; `OJ-TP/OE-n` (Pleno e Órgão Especial, 13 códigos distintos); `PN-1` a `120`. Traz também verbetes cancelados e o histórico de redação ("Cancelada", "Histórico:"), então o parser precisa tratar o status. A ficha catalográfica ainda diz "2016" e "Livro-Internet.pdf" (herdada de edição antiga). |
| T3 | `https://www.tst.jus.br/documents/d/guest/livrointernet-12-rtf` | [T] só HEAD | 200 | RTF, 23.151.902 bytes | Sim | Sim | `Last-Modified` 26/09/2025 | Mesma edição; maior e menos prático que o PDF. |
| T4 | `https://www.tst.jus.br/cancelamento-de-sumulas-ojs-e-precedentes-normativos` | [T] | 200 | HTML | Sim | Sim | Cita a "Resolução nº 225, de 30 de Junho de 2025" | Justificativas dos cancelamentos. [L] pela busca: a Res. 225/2025 cancelou 36 súmulas e OJs após a reforma trabalhista e decisões do STF (INCERTO: número não conferido na página). Útil para conferir vigência. |
| T5 | `https://www.tst.jus.br/sumulas` | [T] | 200, mas **só após redirecionar** para `https://jurisprudencia.tst.jus.br/?tipoJuris=SUM&orgao=TST&pesquisar=1` | HTML (casca de aplicação) | n/a | **NÃO.** O destino está vedado (T6) | n/a | **Não usar.** Atenção: o link do menu do TST leva ao portal vedado. Meu `curl -L` seguiu o redirecionamento e fez **1 GET inadvertido** ao host vedado (resposta de 1 KB, descartada e não usada). Evitar `-L` nessa URL. |
| T6 | `https://jurisprudencia.tst.jus.br/robots.txt` | [T] | 200 | texto | n/a | **Proíbe tudo:** `User-agent: *`, `Disallow: /` | n/a | Confirmado. |
| T7 | `https://www3.tst.jus.br/robots.txt` | [T] | 404 | HTML (erro Apache) | Sim (host do TST) | Sem regras declaradas | n/a | As páginas antigas `www3.tst.jus.br/jurisprudencia/...` não foram testadas; INCERTO se ainda existem. O banner do servidor cita `www3.rede.tst`, nome interno. Não recomendado como base. |
| T8 | `https://dejt.jt.jus.br/` (Diário Eletrônico da Justiça do Trabalho) | [T] só `robots.txt` | o `robots.txt` devolveu a página da aplicação (não há arquivo de regras); status HTTP não registrado | HTML (JSF com sessão) | Sim | INCERTO (sem `robots.txt` real) | n/a | Publica as resoluções que alteram verbetes (por exemplo a 225/2025). [L] Só serve para **monitorar mudanças**, não para carga. |
| T9 | `https://juslaboris.tst.jus.br/bitstream/handle/20.500.12178/251919/2025_res0225.pdf` | [L] | não testado | PDF | Sim (repositório institucional do TST) | não verificado | n/d | Texto da Res. 225/2025. Aparece em busca. Não testado. |
| T10 | `https://www.tst.jus.br/documents/10157/63003/Livro-Internet.pdf` | [L] | não testado | PDF (554 p.) | Sim | Sim (mesmo host) | Edição de 2016 | **Desatualizada**; só para histórico. |

### 2.2 Recomendação

- Carga: T2 (PDF), extraído com `pdftotext -layout -enc UTF-8` (sem `-enc`, a saída deste ambiente Windows vem em cp1252).
- Monitoramento mensal: `HEAD` em T2 (`Last-Modified`, `Content-Length`) e leitura de T1 para ver se surgiu uma nova linha "Res. N/AAAA". Em 23/10/2026 T1 ainda anunciava a Res. 225/2025.
- **INCERTO:** resoluções posteriores a 02/07/2025 podem ter alterado verbetes sem que o livro tenha sido reeditado (o PDF é de 26/09/2025). Conferir pelo DEJT (T8) ou pela página de cancelamentos (T4) quando houver dúvida.
- O livro cobre: súmulas, OJs (SBDI-I, SBDI-I Transitória, SBDI-II, SDC, Pleno e Órgão Especial) e precedentes normativos. Os três itens pedidos estão num único arquivo.

---

## 3. STJ

### 3.1 Fontes testadas

| # | URL exata | Teste | HTTP | Formato | Oficial? | robots permite? | Data / última edição | Observações |
|---|---|---|---|---|---|---|---|---|
| S1 | `https://www.stj.jus.br/docs_internet/SumulasSTJ.pdf` | [T] | **200** | PDF, 7.814.927 bytes, 2.847 páginas, texto extraível | Sim (STJ) | **Sim.** `https://www.stj.jus.br/robots.txt` (200) veda `/SCON/`, `/repetitivos`, `dj.stj.jus.br`, `/processo/dj/edital/`, `/portal_stj/teste/`, `/grucobranca/` e `sti.stj.jus.br`; `/docs_internet/` não está vedado | `Last-Modified` **04/05/2021**. Última: **Súmula 649** (1ª Seção, julgada em 28/04/2021, DJe de 03/05/2021) | **A URL antiga continua no ar, mas está parada há mais de 5 anos.** Tem 649 súmulas (1 a 649, sem lacunas). Caderno anotado: enunciado, órgão julgador, data, fonte, referências legislativas, excerto e lista de precedentes. **Faltam as 650 a 676 (27 súmulas).** |
| S2 | `https://scon.stj.jus.br/docs_internet/jurisprudencia/tematica/download/SU/Verbetes/VerbetesSTJ.pdf` | [T] | 200 | PDF, 417.628 bytes, 93 páginas | Sim (STJ) | Sim. O host `scon.stj.jus.br` não tem `robots.txt` (404). A vedação a `/SCON/` está no robots de **outro host** (`www.stj.jus.br`) e este caminho é `/docs_internet/`. Risco: o host pode passar a bloquear | `Last-Modified` **05/12/2025**. Última: **Súmula 676** (3ª Seção, julgada em 11/12/2024, DJe de 17/12/2024) | **Fonte recomendada para o texto vigente.** Traz as 676 súmulas (1 a 676, sem lacunas), com enunciado, órgão, data e DJe, **sem** precedentes. Marcas no cabeçalho: 29 "SÚMULA CANCELADA", 5 "SÚMULA ALTERADA" (com as redações antiga e atual) e 1 "SÚMULA REVOGADA"; o parser precisa tratar esses status. É a impressão da página `scon.stj.jus.br/SCON/sumstj/` (o rodapé mostra essa URL). |
| S3 | `https://scon.stj.jus.br/SCON/sumstj/` | [T] | **403** | HTML | Sim | O robots do `www.stj.jus.br` veda `/SCON/`; o host `scon` não tem regras | n/a | Bloqueio confirmado. **Não usar nem tentar contornar.** |
| S4 | `https://bdjur.stj.jus.br/` (Biblioteca Digital Jurídica, onde fica o "Livro de Súmulas") | [T] | `robots.txt` devolveu a página de desafio do Cloudflare ("Verificação automática em andamento") | HTML | Sim | **Bloqueio anti-bot.** Não contornado | [L] Notícia do STJ de 22/07/2024: nova edição do Livro de Súmulas com 671 súmulas | O livro oficial mais completo está atrás do desafio. **Não usar.** |
| S5 | `https://www.stj.jus.br/sites/portalp/Jurisprudencia/Sumulas` | [T] | 404 | n/a | n/a | n/a | n/a | URL inexistente (era palpite). |
| S6 | `https://dadosabertos.web.stj.jus.br/` | [T] | 504 (Gateway Timeout); `robots.txt` sem resposta (HTTP 000) | n/a | Sim | INCERTO | n/a | [L] Portal de dados abertos do STJ, com 13 conjuntos (íntegras, movimentação, precedentes qualificados), sem menção a súmulas nos resultados lidos. Reavaliar mais tarde; fora do ar na hora do teste. |
| S7 | Edição comercial: Márcio André Lopes Cavalcante, *Súmulas do STF e do STJ anotadas e organizadas por assuntos*, JusPodivm, 17ª ed., 2026 | [L] | n/a | n/a | **Não** | n/a | "Atualizada até a Súmula 676 do STJ" | Fonte secundária. Corrobora que 676 seguia sendo a última em 2026. |

### 3.2 Conclusão sobre o STJ

- **Última súmula do STJ: 676** (3ª Seção, 11/12/2024). Fonte: S2 [T], com corroboração indireta em S7 [L].
- **INCERTO:** súmulas aprovadas depois de 05/12/2025 (data do arquivo S2). A busca na web não achou nenhuma; a busca é fraca para isso.
- Recomendação: usar **S2** para o texto vigente e a situação (vigente ou cancelada). Usar **S1** só para anotações e precedentes até a Súmula 649, marcando no arquivo que são de maio/2021. Monitorar `Last-Modified` e `Content-Length` de S2 todo mês. Se S2 sair do ar, não há hoje alternativa oficial acessível a robôs; o caminho seria reavaliar o portal de dados abertos (S6) ou tratar o livro da BDJur (S4) como fonte manual (download feito por uma pessoa, não por script).

---

## 4. Conformidade e registro

- Nenhum bloqueio foi contornado. Os bloqueios encontrados (STJ SCON 403, BDJur com desafio Cloudflare, `jurisprudencia.tst.jus.br` com `Disallow: /`) ficaram registrados e **não foram usados como fonte**.
- Uma exceção a registrar: o redirecionamento de `https://www.tst.jus.br/sumulas` levou o `curl -L` a **1 GET** em `jurisprudencia.tst.jus.br` (resposta de 1 KB, não usada). Evitar repetir.
- O `WebFetch` da ferramenta recebeu 403 do CNJ; o `curl` com o mesmo `User-Agent` descritivo recebeu 200. Não troquei de identidade para ver se mudava o resultado.
- Os PDFs e HTMLs foram baixados só para inspeção, numa pasta temporária fora do repositório (nada foi versionado): `55o-FONAJE.pdf` (77 KB), `SumulasSTJ.pdf` (7,8 MB), `VerbetesSTJ.pdf` (418 KB), `livrointernet-12-pdf` (3,2 MB) e as páginas HTML da AMB, do CNJ e do TJRS.
- **Não verificado:** termos de uso e licença de reuso das compilações. Enunciados e súmulas, como textos normativos, não têm proteção autoral (art. 8º, IV, da Lei 9.610/98, como no PRD). Já a **anotação editorial** do caderno do STJ (S1: excertos e referências) e a compilação em si ficam INCERTAS.

## 5. Sugestão de ajuste no PRD (§ 5.2), para decisão do responsável

| Conjunto | Texto sugerido |
|---|---|
| STJ: súmulas | Enunciados: `scon.stj.jus.br/docs_internet/jurisprudencia/tematica/download/SU/Verbetes/VerbetesSTJ.pdf` [T] 200, 05/12/2025, até a Súmula 676. O caderno `www.stj.jus.br/docs_internet/SumulasSTJ.pdf` está parado na 649 (maio/2021). SCON (403) e BDJur (Cloudflare): não usar. |
| TST: súmulas, OJs, PNs | Livro oficial em PDF: `www.tst.jus.br/documents/d/guest/livrointernet-12-pdf` [T] 200, edição 2025 (até a Res. 225/2025). `www.tst.jus.br` permite robôs; `jurisprudencia.tst.jus.br` não. |
| FONAJE | `fonaje.amb.com.br/enunciados*` (3 páginas, [T] 200, robots permite), conferido com as 3 páginas do CNJ. Último encontro: 57º (Rio Branco/AC, 27 a 29/05/2026). Próximo: 58º (17 a 19/11/2026). Domínios `fonaje.com.br` e `fonaje.cnj.jus.br` não existem. |
