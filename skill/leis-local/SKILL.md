---
name: leis-local
description: Consulta o acervo local de legislação e jurisprudência consolidada (projeto leis-abertas, CLI leis) e devolve só o dispositivo pedido, com a redação literal, o link oficial e a data da base. Use como PRIMEIRA opção, antes da web, para texto de artigo, "o que diz o art. X", redação atual ou vigência de lei, lei complementar, decreto, decreto-lei, medida provisória, emenda constitucional, Constituição Federal, Código Civil, CPC, CLT, CDC, Estatuto da Terra, lei estadual e Constituição do Paraná; ato de regulador federal (IN da Receita Federal, resolução CMN ou BCB, portaria e instrução normativa de MAPA, MTE, INSS, CONFAZ, PGFN, CARF, IBAMA); súmula do STF, STJ, TST, TNU, TRF4 ou TCU, súmula vinculante, tema repetitivo, repercussão geral; e para conferir citações de minutas, peças e pareceres. Não serve para acórdãos isolados, doutrina nem lei de outro estado.
---

# Consulta ao acervo local (leis-abertas)

O acervo é Markdown convertido automaticamente de fontes oficiais e lido pela CLI `leis`. **Não é fonte oficial.** Cada arquivo traz `fonte` (link oficial) e `baixado_em` (data da base).

**Ambiente** (se mudar de lugar, troque `D:/Claude/leis-abertas` e `D:/Claude/Leis REPO` em todo este arquivo):
- comando: `python -I "D:/Claude/leis-abertas/leis" <subcomando>`, que executa a pasta e roda de qualquer diretório. `python -I -m leis` NÃO funciona (o `-I` tira a pasta atual do `sys.path`);
- dois acervos combinados pelo índice: `D:/Claude/leis-abertas-acervo` (tem prioridade; vale sozinho para jurisprudência, tratados e Paraná) e `D:/Claude/Leis REPO` (federal, reguladores e municípios). A variável `LEIS_ACERVO` aceita os dois, separados por `;` no Windows; índice `D:/Claude/leis-abertas/dados/indice.sqlite` (variável `LEIS_DB`);
- somente leitura: nunca alterar o acervo nem reconstruir o índice (`indexar`) por conta própria; avisar o titular.

## 1. Quando usar

Primeira opção, antes da web, para:
- texto literal de lei, lei complementar, decreto-lei, decreto, MP, emenda constitucional e CF/88;
- ato de regulador federal selecionado (MAPA, BCB/CMN, RFB, MTE, INSS, CONFAZ, PGFN, CARF, IBAMA, MDA e outros);
- súmula, súmula vinculante, tema repetitivo e repercussão geral (STF, STJ, TST, TNU, TRF4, TCU); súmulas do TJPR, enunciados das Turmas Recursais e das Câmaras do TJPR e do FONAJE (estes por `buscar ... --tribunal TJPR` ou `--tribunal FONAJE`);
- legislação estadual do Paraná, quando constar (coleta em andamento: em 03/12/2026 havia Constituição, ECs, leis complementares, quase todas as leis de 2024, parte das de 2026 e a Lei 11.054/1995); municípios do PR são parciais;
- conferir citação já escrita em minuta, peça ou parecer ("o art. 95, II, da Lei 4.504/64 diz isso mesmo?").

A skill entrega o texto literal da base, não análise jurídica. Acórdãos isolados, doutrina e lei de outro estado ficam fora (seção 3).

## 2. Fluxo

```
python -I "D:/Claude/leis-abertas/leis" norma "lei 4504/1964"       # metadados, situação, caminho do arquivo
python -I "D:/Claude/leis-abertas/leis" artigo "lei 4504/1964" 95   # só o artigo, com rodapé de título, fonte e data da base
python -I "D:/Claude/leis-abertas/leis" sumula stj 369 --json       # stj, stf, sv, tst, tnu, trf4, tjpr
python -I "D:/Claude/leis-abertas/leis" buscar "arrendamento rural" --limite 10   # título e ementa
python -I "D:/Claude/leis-abertas/leis" texto "termos exatos"       # corpo, com trechos
```

`--json` e `--uf PR` valem para todos. Filtros do `buscar`: `--tipo`, `--desde ANO`, `--tribunal STJ`, `--limite N`. O `--tipo` aceita lei, lc, dl, decreto, mp, ec, sumula, sv, tema-repetitivo, tema-de-repercussao-geral e, nos reguladores, o tipo sem acento e com hífen (resolucao, portaria, instrucao-normativa). `norma` e `artigo` (federais) e `sumula` funcionam sem índice; `buscar` e `texto` exigem índice, e o `texto` exige índice com corpo. Erro = código de saída 1 e mensagem (regra 9).

1. **Identificar** a norma como `tipo número/ano`. Nunca chute o número.
   - formatos aceitos: `lei 4.504/64`, `LC 108/2005`, `decreto-lei 5452/1943`, `emenda 132`, `mp 2.200-2/2001`;
   - apelidos: `cf`, `cc`, `cpc`, `cp`, `cpp`, `clt`, `ctn`, `cdc`, `eca`, `lindb`, `lef`, `lgpd`, `lrf`, `estatuto da terra`, `codigo florestal`, `lei de licitacoes`;
   - norma estadual do PR: `lei estadual PR 11054/1995` ou `--uf PR`;
   - atalhos sem apelido, com a ementa conferida na base: `decreto 59566/1966` (regulamento do arrendamento e da parceria rural), `lei 8629/1993` (reforma agrária), `lei 5889/1973` (trabalho rural), `lei 8929/1994` (CPR), `lei 13986/2020` (Lei do Agro), `lei 8245/1991` (inquilinato), `lei 11101/2005` (recuperação e falência), `lc 214/2025` (IBS e CBS);
   - sem o número, usar `buscar`, que olha só título e ementa (em 23/10/2026, "arrendamento rural" listava o Decreto 3.993/2001 e atos do MDA, mas não o Decreto 59.566/1966).
2. **Confirmar com `norma`** antes de citar: título, ementa, tipo e órgão batem com o pedido? Se aparecer "+N candidata(s)", escolher pelo título, nunca no escuro. Ler a situação, `versao_texto` e `baixado_em`; para campos como `limitacao_compilacao`, `orgao` e `publicacao`, ler o cabeçalho do arquivo (`Read` com `limit: 20`).
3. **Trazer só o dispositivo com `artigo`** (do marcador do artigo até o seguinte: caput, parágrafos, incisos). Nunca ler o arquivo inteiro (CF/88, CC, CPC e CLT têm milhares de linhas) nem despejar a norma; vários artigos = um `artigo` para cada. Precisando de contexto (artigo vizinho, capítulo), `Read` com `offset` e `limit` (cerca de 40 linhas) no arquivo `D:/Claude/Leis REPO/` + o `Arquivo:` do `norma`, achando a linha com `Grep -n` (seção 6, passo 4). A `linha` do `--json` não conta o cabeçalho YAML: não usar como `offset`.
4. **Citar**: norma e dispositivo; redação literal entre aspas, sem reescrever (omissão = [...]); `fonte`; `baixado_em`; situação, `versao_texto` e as anotações de alteração do dispositivo; origem rotulada como "base local (conversão automática)" ou "web (URL, acesso em AAAA-MM-DD)". Modelo no exemplo 1.

**Súmulas, temas e reguladores**
- Súmula: só o `--json` mostra `revogada` e `situacao`; o padrão devolve o enunciado e dados essenciais, e `--completo` traz os precedentes (longo, evitar).
- Tema: `buscar "assunto" --tipo tema-repetitivo` (STJ) ou `--tipo tema-de-repercussao-geral` (STF) e `Read` com `limit` de ~80 linhas no arquivo (STJ: `situacao`, `teseFirmada`; STF: Questão, Tese, Situação).
- Resolução, portaria, IN e circular: `norma` e `artigo` não os entendem; achar com `buscar --tipo ...` e ler o arquivo (seção 6, passos 3 e 4).
- Em 23/10/2026 o MCR consolidado não estava na base, só os atos que o alteram: conferir o vigente no site do BCB.

## 3. Quando ir para a web

Buscar a fonte oficial (WebSearch ou WebFetch), dizendo ao usuário o motivo, quando:
- a norma é posterior ao `baixado_em`, ou a matéria muda muito (tributário, crédito rural e MCR, NRs) e `baixado_em` tem mais de 30 dias;
- a CLI não achou a norma, ou o órgão e o ano estão fora da cobertura (em 23/10/2026, BCB e MAPA só tinham atos a partir de 2020); ausência na base não prova que o ato não existe;
- o arquivo tem texto vazio, truncado ou OCR falho (caracteres trocados, artigos fora de sequência, `limitacao_compilacao`);
- lei ou decreto do PR não encontrado, lei de outro estado, município fora do PR;
- jurisprudência não consolidada (acórdãos, informativos, decisões monocráticas): usar a skill de jurisprudência instalada (por exemplo `jurisprudencia-search`) ou a web;
- súmula ou tema com `situacao` pendente ("Afetado", "RE Pendente", "situação atual não verificada");
- texto consolidado que a base não traz (como o MCR): ver o consolidado no site do órgão.

Fontes preferidas: planalto.gov.br e normas.leg.br (federal), in.gov.br (DOU), normativos.bcb.gov.br (BCB/CMN), normas.receita.fazenda.gov.br (RFB), legislacao.pr.gov.br (PR), portais do STF, STJ e TST. Blog, resumo ou site de terceiros não é fonte oficial.

## 4. Regras de segurança

1. **Zero alucinação.** Só citar lei, artigo, súmula ou tema lido nesta consulta (base ou fonte oficial). Sem verificação, dizer "não verificado"; nunca completar de memória.
2. **Texto para peça, parecer, notificação ou contrato:** acrescentar `[CONFERIR FONTE OFICIAL]` depois de cada citação, pois a base não é oficial.
3. **Vigência.**
   - `revogada: true` = revogada; `false` = a base não a considera revogada (o `norma` escreve "vigente": é o que a fonte dizia na data da base, não garantia de hoje); `null` ou ausente = desconhecido, não presumir vigência.
   - `versao_texto` "original" ou "publicação original" = sem alterações posteriores incorporadas (é o caso do Decreto 59.566/1966 na base): conferir alterações na fonte antes de afirmar a redação atual.
   - Ler as marcas no próprio dispositivo (em itálico nas leis, entre parênteses simples na CF): `(Revogado pela ...)`, `(... com redação dada pela ...)`, `(Redação dada pela ...)`, `(Incluído pela ...)`, `(Vide ...)`, `(Vigência)`, `VETADO`.
   - Na lista do `buscar`, `[REVOGADA]` marca a norma revogada; sua ausência não prova vigência.
   - A CLI abre a resposta com "ATENÇÃO, NÃO VIGENTE" (campo `aviso` no `--json`) quando a súmula ou a norma consta como cancelada ou revogada: repetir o aviso ao usuário. A falta de aviso não prova vigência: os cadernos oficiais nem sempre anotam o cancelamento (ex.: Súmula 506 do STF) nem a superação pela jurisprudência.
   - Dispositivo revogado nunca é citado como vigente; informar a alteração mesmo que o usuário não pergunte.
4. **Súmulas e temas.** `revogada: true` ou `situacao: Cancelado` = cancelada (a Súmula 94 do STJ, por exemplo, traz no texto o aviso de cancelamento); "Afetado" ou "RE Pendente" = sem tese firmada; "Não há repercussão geral" = tema sem repercussão geral.
5. **Nunca inventar nem aproximar** número de artigo, parágrafo, inciso ou súmula. Se o dispositivo não existir, dizer que não foi encontrado e oferecer `buscar`.
6. **Separar as origens:** "base local", "fonte oficial conferida" e "web" são coisas distintas; dizer qual foi lida, onde e quando.
7. **CF/88:** `constituicao.md` inclui o ADCT, que repete a numeração (o art. 5º do ADCT não é o art. 5º da CF). O `artigo` mostra a 1ª ocorrência e avisa quando há mais de uma ("aviso: N ocorrências"); para o ADCT, localizar com Grep a partir do cabeçalho `ATO DAS DISPOSIÇÕES CONSTITUCIONAIS TRANSITÓRIAS`. O texto omite redações tachadas e traz notas sobre efeitos de emendas.
8. **Limitações declaradas no arquivo** (`versao_texto`, `limitacao_compilacao`) são repassadas ao usuário. Ex.: a Constituição do PR no acervo tem anotações só até a EC 54/2024.
9. **Falha da CLI** (exit 1, "Norma não encontrada", "Índice não encontrado", "O índice atual NÃO tem o corpo dos textos"): dizer isso ao usuário, com a mensagem, e seguir pela web (seção 3) ou pelo fallback (seção 6), informando qual caminho foi usado.

## 5. Exemplos

**1. Texto de artigo.** "O que diz o art. 95 do Estatuto da Terra?"
```
python -I "D:/Claude/leis-abertas/leis" norma "lei 4504/1964"
python -I "D:/Claude/leis-abertas/leis" artigo "lei 4504/1964" 95
```
> **Lei nº 4.504/1964 (Estatuto da Terra), art. 95** (base local, conversão automática)
> "Art. 95. Quanto ao arrendamento rural, observar-se-ão os seguintes princípios: [...] II - presume-se feito, no prazo mínimo de três anos, o arrendamento por tempo indeterminado, observada a regra do item anterior; [...]"
> Fonte: https://normas.leg.br/?urn=urn:lex:br:federal:lei:1964-11-30;4504 | base de 13/10/2026 | situação "vigente" (`revogada: false`), texto compilado.
> Alterações: incisos III, IV, V, VIII e XII (e alíneas a e b do XI) com redação da Lei 11.443/2007; inciso XIII com "VETADO".
> [CONFERIR FONTE OFICIAL] antes de usar em peça.

**2. Súmula.** "A Súmula 369 do STJ está em vigor?"
```
python -I "D:/Claude/leis-abertas/leis" sumula stj 369 --json
```
> **Súmula 369 do STJ** (Segunda Seção, 16/02/2009): "No contrato de arrendamento mercantil (leasing), ainda que haja cláusula resolutiva expressa, é necessária a notificação prévia do arrendatário para constituí-lo em mora."
> A base marca `revogada: false` (fonte: https://www.stj.jus.br/docs_internet/SumulasSTJ.pdf, base de 15/10/2026). Cancelamento posterior à data da base não aparece: conferir no portal do STJ antes de citar em peça.

Com a Súmula 94 do STJ o `--json` traz `revogada: true` e o texto registra o cancelamento (Primeira Seção, 27/03/2019): informar que está cancelada e não citá-la como vigente.

**3. Dispositivo alterado ou revogado.** "Quem são os absolutamente incapazes no CC?"
```
python -I "D:/Claude/leis-abertas/leis" artigo cc 3
```
> Art. 3º: "São absolutamente incapazes de exercer pessoalmente os atos da vida civil os menores de 16 (dezesseis) anos." Caput com redação da Lei 13.146/2015; incisos I a III revogados pela mesma lei (marcas no texto da base). Não citar os incisos como vigentes.

**4. Ato de regulador.** "Há resolução do CMN sobre crédito rural?"
```
python -I "D:/Claude/leis-abertas/leis" buscar "crédito rural" --tipo resolucao --desde 2023 --limite 5
```
Listar os candidatos por título e órgão (aparecem também resoluções de outros órgãos, como a do MMA) e escolher o ato. `norma` e `artigo` não entendem resolução: `Read` do arquivo indicado (cabeçalho com `limit: 20`) e depois o dispositivo por `Grep -n` e `Read` com `offset` e `limit`. Em 23/10/2026 a lista incluía a Resolução CMN nº 5.263/2025 (`versao_texto`: publicação original; `revogada: null`). Esse ato só altera o MCR ("(NR)"): citar a alteração como tal e remeter o texto consolidado ao site do BCB.

**5. Fora da base.** "Qual o texto da Lei estadual do Paraná 15.608/2007?"
```
python -I "D:/Claude/leis-abertas/leis" norma "lei estadual PR 15608/2007"
```
Em 03/12/2026 a resposta foi "Norma não encontrada" (exit 1), pois faltam as leis ordinárias do PR de quase todos os anos. Dizer isso, buscar em legislacao.pr.gov.br e responder com "Origem: web (URL), acesso em AAAA-MM-DD; não consta da base local", mais `[CONFERIR FONTE OFICIAL]` se for para peça.

## 6. Fallback sem CLI ou sem índice

Usar quando a CLI falhar, o índice não existir (`buscar` e `texto`), o `texto` não tiver corpo indexado ou o ato não for do tipo que `norma` e `artigo` entendem. Nunca varrer o acervo inteiro (dezenas de milhares de arquivos): Grep recursivo sem pasta e ano trava por minutos. Restringir sempre a uma pasta de tipo e a um ano.
1. **Achar o arquivo.** Federal: `federal/<tipo>/AAAA/<prefixo>-N-AAAA-MM-DD.md`, com `leis-ordinarias` (`lei-`), `leis-complementares` (`lcp-`), `decretos-lei` (`del-`), `decretos` (`dec-`), `medidas-provisorias` (`mpv-`), `emendas-constitucionais` (`emc-`); CF/88 em `constituicao.md`. Pelo nome:
   ```
   Glob (ferramenta):  D:/Claude/Leis REPO/federal/leis-ordinarias/1964/lei-4504-*.md
   Bash:               git -C "D:/Claude/Leis REPO" ls-files -- "federal/leis-ordinarias/1964" | grep "lei-4504-"
   ```
   Neste checkout parcial o `git ls-files` falhou (caminho inválido do ES no índice, exit 139); se ocorrer, use `git -C "D:/Claude/Leis REPO" ls-tree -r --name-only HEAD -- federal/leis-ordinarias/1964` ou só o Glob. Só existe em disco o que está nas pastas do checkout parcial.
2. **Outras pastas.** `jurisprudencia/stj/sumulas/sumula-N.md`, `stj/repetitivos/tema-N.md`, `stf/sumulas/sumula-N.md`, `stf/sumulas-vinculantes/sumula-vinculante-N.md`, `stf/repercussao-geral/tema-N.md`, `tst/sumulas`, `tst/oj-*`, `tst/precedentes-normativos`, `tjpr/`, `fonaje/`, `tnu`, `trf4/sumulas`, `outros-tribunais/tcu`. Reguladores: `reguladores/<orgao>/<tipo>/AAAA/` (RFB: `reguladores/rfb/AAAA/`). Paraná: `estaduais/PR/`. Jurisprudência, tratados e Paraná: ler SEMPRE em `D:/Claude/leis-abertas-acervo`, nunca em `D:/Claude/Leis REPO`, que traz súmulas canceladas como vigentes.
3. **Cabeçalho.** `Read` com `limit: 20` mostra `revogada`, `versao_texto`, `fonte` e `baixado_em`.
4. **Dispositivo.** `Grep -n '^\*\*Art\. 95[.º ]'` no arquivo (o cabeçalho vem em negrito: `**Art. 95.**`, `**Art. 1º**`); `Grep -n '^\*\*Art\. '` mostra o artigo seguinte e fecha o intervalo; `Read` com `offset` e `limit` exatos.
5. Citar como no fluxo normal (seção 2, passo 4), avisando que a leitura foi manual, sem a CLI.
