# Bateria de testes da CLI `leis`

Comando base: `python -m leis <comando>` · Data: 2026-10-27

Critério: OK = o resultado corresponde ao pedido (número do artigo, da súmula ou da norma). DIVERGENTE = resultado com número ou norma diferente. ERRO = código de saída diferente de 0. Não há juízo de mérito jurídico.

## Tabela-resumo

| # | Comando | Tempo (ms) | Código de saída | Primeira linha do resultado | Fonte exibida | Veredito |
|---|---|---|---|---|---|---|
| 1 | `artigo "lei 10406/2002" 1228` | 753 | 0 | **Art. 1.228.** O proprietário tem a faculdade de usar, gozar e dispor da coisa... | Lei nº 10.406 de 10/01/2002 | OK |
| 2 | `artigo "decreto-lei 5452/1943" 7` | 550 | 0 | **Art. 7º** Os preceitos constantes da presente Consolidação... | Decreto-Lei nº 5.452 de 01/05/1943 | OK |
| 3 | `artigo "cf" 5` | 545 | 0 | **Art. 5º** Todos são iguais perante a lei... | Constituição da República Federativa do Brasil de 1988 | OK |
| 4 | `artigo "lei 8629/1993" 2` | 1268 | 0 | **Art. 2º** A propriedade rural que não cumprir a função social... | Lei nº 8.629 de 25/02/1993 | OK |
| 5 | `artigo "lei 4504/1964" 92` | 971 | 0 | **Art. 92.** A posse ou uso temporário da terra... | Lei nº 4.504 de 30/11/1964 | OK |
| 6 | `sumula stj 297` | 990 | 0 | Súmula nº 297 do STJ (CDC aplicável às instituições financeiras) | Súmula nº 297 do STJ (stj.jus.br) | OK |
| 7 | `sumula stf 735` | 527 | 0 | Súmula nº 735 do STF (não cabe RE contra acórdão que defere liminar) | Súmula nº 735 do STF (stf.jus.br) | OK |
| 8 | `sumula sv 25` | 336 | 0 | Súmula vinculante nº 25 do STF (prisão civil de depositário infiel) | Súmula vinculante nº 25 do STF (pangeabnp.pdpj.jus.br) | OK |
| 9 | `buscar "crédito rural" --limite 5` | 414 | 0 | 5 resultado(s) para "crédito rural" (bm25 em título/ementa) | sem rodapé de fonte; cada item traz o caminho do arquivo | OK |
| 10 | `norma "lei 13986/2020"` | 452 | 0 | Lei nº 13.986 de 07/04/2020 | normas.leg.br (texto compilada, vigente) | OK |

Resumo: 10 OK, 0 DIVERGENTE, 0 ERRO.

Observações factuais:
- A primeira rodada foi executada sem medição de tempo (o `bc` não existe neste ambiente); os tempos acima vêm de uma segunda rodada com `date +%s%N`, com os mesmos comandos. Os códigos de saída das duas rodadas foram todos 0.
- Os comandos 9 e 10 não exibem linha de rodapé no formato `[... | fonte: ... | base: ...]`; o comando 10 exibe a fonte em uma linha `Fonte:`.
- O comando 8 (SV 25) exibe "Tese: não informado" na própria saída; registrado como veio da fonte.
- O comando 9 usa `--limite`, opção presente na ajuda de `buscar`; a saída trouxe 5 resultados.

## Saídas (até 25 linhas cada)

### 1. `python -m leis artigo "lei 10406/2002" 1228`

```text
**Art. 1.228.** O proprietário tem a faculdade de usar, gozar e dispor da coisa, e o direito de reavê-la do poder de quem quer que injustamente a possua ou detenha.

**§ 1º** O direito de propriedade deve ser exercido em consonância com as suas finalidades econômicas e sociais e de modo que sejam preservados, de conformidade com o estabelecido em lei especial, a flora, a fauna, as belezas naturais, o equilíbrio ecológico e o patrimônio histórico e artístico, bem como evitada a poluição do ar e das águas.

**§ 2º** São defesos os atos que não trazem ao proprietário qualquer comodidade, ou utilidade, e sejam animados pela intenção de prejudicar outrem.

**§ 3º** O proprietário pode ser privado da coisa, nos casos de desapropriação, por necessidade ou utilidade pública ou interesse social, bem como no de requisição, em caso de perigo público iminente.

**§ 4º** O proprietário também pode ser privado da coisa se o imóvel reivindicado consistir em extensa área, na posse ininterrupta e de boa-fé, por mais de cinco anos, de considerável número de pessoas, e estas nela houverem realizado, em conjunto ou separadamente, obras e serviços considerados pelo juiz de interesse social e econômico relevante.

**§ 5º** No caso do parágrafo antecedente, o juiz fixará a justa indenização devida ao proprietário; pago o preço, valerá a sentença como título para o registro do imóvel em nome dos possuidores.
[Lei nº 10.406 de 10/01/2002 | fonte: https://normas.leg.br/?urn=urn:lex:br:federal:lei:2002-01-10;10406 | base: 2026-10-13]
```

### 2. `python -m leis artigo "decreto-lei 5452/1943" 7`

```text
**Art. 7º** Os preceitos constantes da presente Consolidação, salvo quando for, em cada caso, expressamente determinado em contrário, não se aplicam: *(“Caput” do artigo com redação dada pelo Decreto-Lei nº 8.079, de 11/10/1945)*

a) aos empregados domésticos, assim considerados, de um modo geral, os que prestam serviços de natureza não-econômica à pessoa ou à família, no âmbito residencial destas;

b) aos trabalhadores rurais, assim considerados aqueles que, exercendo funções diretamente ligadas à agricultura e à pecuária, não sejam empregados em atividades que, pelos métodos de execução dos respectivos trabalhos ou pela finalidade de suas operações, se classifiquem como industriais ou comerciais;

c) aos funcionários públicos da União, dos Estados e dos Municípios e aos respectivos extranumerários em serviço nas próprias repartições; *(Alínea com redação dada pelo Decreto-Lei nº 8.079, de 11/10/1945)*

d) aos servidores de autarquias paraestatais, desde que sujeitos a regime próprio de proteção ao trabalho que lhes assegure situação análoga à dos funcionários públicos; *(Alínea com redação dada pelo Decreto-Lei nº 8.079, de 11/10/1945)*

e) *(Alínea suprimida pelo Decreto-Lei nº 8.079, de 11/10/1945)*

f) às atividades de direção e assessoramento nos órgãos, institutos e fundações dos partidos, assim definidas em normas internas de organização partidária. *(Alínea acrescida pela Lei nº 13.877, de 27/9/2019)*

**Parágrafo único.** *(Parágrafo único acrescido pelo Decreto-Lei nº 8.079, de 11/10/1945, e* *revogado pelo Decreto-Lei nº 8.249, de 29/11/1945)*
[Decreto-Lei nº 5.452 de 01/05/1943 | fonte: https://normas.leg.br/?urn=urn:lex:br:federal:decreto.lei:1943-05-01;5452 | base: 2026-10-13]
```

### 3. `python -m leis artigo "cf" 5`

```text
**Art. 5º** Todos são iguais perante a lei, sem distinção de qualquer natureza, garantindo-se aos brasileiros e aos estrangeiros residentes no País a inviolabilidade do direito à vida, à liberdade, à igualdade, à segurança e à propriedade, nos termos seguintes:

I - homens e mulheres são iguais em direitos e obrigações, nos termos desta Constituição;

II - ninguém será obrigado a fazer ou deixar de fazer alguma coisa senão em virtude de lei;

III - ninguém será submetido a tortura nem a tratamento desumano ou degradante;

IV - é livre a manifestação do pensamento, sendo vedado o anonimato;

V - é assegurado o direito de resposta, proporcional ao agravo, além da indenização por dano material, moral ou à imagem;

VI - é inviolável a liberdade de consciência e de crença, sendo assegurado o livre exercício dos cultos religiosos e garantida, na forma da lei, a proteção aos locais de culto e a suas liturgias;

VII - é assegurada, nos termos da lei, a prestação de assistência religiosa nas entidades civis e militares de internação coletiva;

VIII - ninguém será privado de direitos por motivo de crença religiosa ou de convicção filosófica ou política, salvo se as invocar para eximir-se de obrigação legal a todos imposta e recusar-se a cumprir prestação alternativa, fixada em lei;

IX - é livre a expressão da atividade intelectual, artística, científica e de comunicação, independentemente de censura ou licença;

X - são invioláveis a intimidade, a vida privada, a honra e a imagem das pessoas, assegurado o direito a indenização pelo dano material ou moral decorrente de sua violação;

XI - a casa é asilo inviolável do indivíduo, ninguém nela podendo penetrar sem consentimento do morador, salvo em caso de flagrante delito ou desastre, ou para prestar socorro, ou, durante o dia, por determinação judicial; (Vide Lei nº 13.105, de 2015) (Vigência)

XII - é inviolável o sigilo da correspondência e das comunicações telegráficas, de dados e das comunicações telefônicas, salvo, no último caso, por ordem judicial, nas hipóteses e na forma que a lei estabelecer para fins de investigação criminal ou instrução processual penal; (Vide Lei nº 9.296, de 1996)
```

### 4. `python -m leis artigo "lei 8629/1993" 2`

```text
**Art. 2º** A propriedade rural que não cumprir a função social prevista no art. 9º é passível de desapropriação, nos termos desta Lei, respeitados os dispositivos constitucionais.

**§ 1º** Compete à União desapropriar por interesse social, para fins de reforma agrária, o imóvel rural que não esteja cumprindo sua função social.

**§ 2º** Para os fins deste artigo, fica a União, através do órgão federal competente, autorizada a ingressar no imóvel de propriedade particular para levantamento de dados e informações, mediante prévia comunicação escrita ao proprietário, preposto ou seu representante. *(Parágrafo com redação dada pela Medida Provisória nº 2.183-56, de 24/8/2001)*

**§ 3º** Na ausência do proprietário, do preposto ou do representante, a comunicação será feita mediante edital, a ser publicado, por três vezes consecutivas, em jornal de grande circulação na capital do Estado de localização do imóvel. *(Parágrafo acrescido pela Medida Provisória nº 2.183-56, de 24/8/2001)*

**§ 4º** Não será considerada, para os fins desta Lei, qualquer modificação, quanto ao domínio, à dimensão e às condições de uso do imóvel, introduzida ou ocorrida até seis meses após a data da comunicação para levantamento de dados e informações de que tratam os §§ 2º e 3º. *(Parágrafo acrescido pela Medida Provisória nº 2.183-56, de 24/8/2001)*

**§ 5º** No caso de fiscalização decorrente do exercício de poder de polícia, será dispensada a comunicação de que tratam os §§ 2º e 3º. *(Parágrafo acrescido pela Medida Provisória nº 2.183-56, de 24/8/2001)*

**§ 6º** O imóvel rural de domínio público ou particular objeto de esbulho possessório ou invasão motivada por conflito agrário ou fundiário de caráter coletivo não será vistoriado, avaliado ou desapropriado nos dois anos seguintes à sua desocupação, ou no dobro desse prazo, em caso de reincidência; e deverá ser apurada a responsabilidade civil e administrativa de quem concorra com qualquer ato omissivo ou comissivo que propicie o descumprimento dessas vedações. *(Parágrafo acrescido pela Medida Provisória nº 2.183-56, de 24/8/2001) (Vide ADIs nºs 2.213/2000 e 2.411/2001)*

**§ 7º** Será excluído do Programa de Reforma Agrária do Governo Federal quem, já estando beneficiado com lote em Projeto de Assentamento, ou sendo pretendente desse benefício na condição de inscrito em processo de cadastramento e seleção de candidatos ao acesso à terra, for efetivamente identificado como participante direto ou indireto em conflito fundiário que se caracterize por invasão ou esbulho de imóvel rural de domínio público ou privado em fase de processo administrativo de vistoria ou avaliação para fins de reforma agrária, ou que esteja sendo objeto de processo judicial de desapropriação em vias de imissão de posse ao ente expropriante; e bem assim quem for efetivamente identificado como participante de invasão de prédio público, de atos de ameaça, seq*u*estro ou manutenção de servidores públicos e outros cidadãos em cárcere privado, ou de quaisquer outros atos de violência real ou pessoal praticados em tais situações. *(Parágrafo acrescido pela Medida Provisória nº 2.183-56, de 24/8/2001)*

**§ 8º** A entidade, a organização, a pessoa jurídica, o movimento ou a sociedade de fato que, de qualquer forma, direta ou indiretamente, auxiliar, colaborar, incentivar, incitar, induzir ou participar de invasão de imóveis rurais ou de bens públicos, ou em conflito agrário ou fundiário de caráter coletivo, não receberá, a qualquer título, recursos públicos. *(Parágrafo acrescido pela Medida Provisória nº 2.183-56, de 24/8/2001)*

**§ 9º** Se, na hipótese do § 8º, a transferência ou repasse dos recursos públicos já tiverem sido autorizados, assistirá ao Poder Público o direito de retenção, bem assim o de rescisão do contrato, convênio ou instrumento similar. *(Parágrafo acrescido pela Medida Provisória nº 2.183-56, de 24/8/2001)*
[Lei nº 8.629 de 25/02/1993 | fonte: https://normas.leg.br/?urn=urn:lex:br:federal:lei:1993-02-25;8629 | base: 2026-10-13]
```

### 5. `python -m leis artigo "lei 4504/1964" 92`

```text
**Art. 92.** A posse ou uso temporário da terra serão exercidos em virtude de contrato expresso ou tácito, estabelecido entre o proprietário e os que nela exercem atividade agrícola ou pecuária, sob forma de arrendamento rural, de parceria agrícola, pecuária, ragroindustrial e extrativa, nos termos desta Lei.

**§ 1º** O proprietário garantirá ao arrendatário ou parceiro o uso e gozo do imóvel arrendado ou cedido em parceria.

**§ 2º** Os preços de arrendamento e de parceria fixados em contrato ...VETADO... serão reajustados periodicamente, de acordo com os índices aprovados pelo Conselho Nacional de Economia. Nos casos em que ocorra exploração de produtos com preço oficialmente fixado, a relação entre os preços reajustados e os iniciais não pode ultrapassar a relação entre o novo preço fixado para os produtos e o respectivo preço na época do contrato, obedecidas as normas do Regulamento desta Lei.

**§ 3º** No caso de alienação do imóvel arrendado, o arrendatário terá preferência para adquiri-lo em igualdade de condições devendo o proprietário dar-lhe conhecimento da venda, a fim de que possa exercitar o direito de preempção dentro de trinta dias, a contar da notificação judicial ou comprovadamente efetuada, mediante recibo.

**§ 4º** O arrendatário a quem não se notificar a venda poderá, depositando o preço, haver para si o imóvel arrendado, se o requerer no prazo de seis meses, a contar da transcrição do ato de alienação no Registro de Imóveis.

**§ 5º** A alienação ou a imposição de ônus real ao imóvel não interrompe a vigência dos contratos de arrendamento ou de parceria ficando o adquirente sub-rogado nos direitos e obrigações do alienante.

**§ 6º** O inadimplemento das obrigações assumidas por qualquer das partes dará lugar, facultativamente, à rescisão do contrato de arrendamento ou de parceria. observado o disposto em lei.

**§ 7º** Qualquer simulação ou fraude do proprietário nos contratos de arrendamento ou de parceria, em que o preço seja satisfeito em produtos agrícolas, dará ao arrendatário ou ao parceiro o direito de pagar pelas taxas mínimas vigorantes na região para cada tipo de contrato.

**§ 8º** Para prova dos contratos previstos neste artigo, será permitida a produção de testemunhas. A ausência de contrato não poderá elidir a aplicação dos princípios estabelecidos neste Capítulo e nas normas regulamentares.

**§ 9º** Para solução dos casos omissos na presente Lei, prevalecerá o disposto no Código Civil.
[Lei nº 4.504 de 30/11/1964 | fonte: https://normas.leg.br/?urn=urn:lex:br:federal:lei:1964-11-30;4504 | base: 2026-10-13]
```

### 6. `python -m leis sumula stj 297`

```text
Súmula nº 297 do STJ
Súmula 297

DIREITO DO CONSUMIDOR - INSTITUIÇÕES FINANCEIRAS

Enunciado
O Código de Defesa do Consumidor é aplicável às instituições
financeiras.

Órgão Julgador
SEGUNDA SEÇÃO

Data da Decisão
12/05/2004
[Súmula nº 297 do STJ | fonte: https://www.stj.jus.br/docs_internet/SumulasSTJ.pdf | base: 2026-10-15]
```

### 7. `python -m leis sumula stf 735`

```text
Súmula nº 735 do STF
SÚMULA 735
Não cabe recurso extraordinário contra acórdão que defere medida liminar.

Data de Aprovação
Sessão Plenária de 26/11/2003
[Súmula nº 735 do STF | fonte: https://www.stf.jus.br/arquivo/cms/jurisprudenciaSumula/anexo/Enunciados_Sumulas_STF_1_a_736_Completo.pdf | base: 2026-10-15]
```

### 8. `python -m leis sumula sv 25`

```text
Súmula vinculante nº 25 do STF
## Questão

É ilícita a prisão civil de depositário infiel, qualquer que seja a modalidade do depósito.  

## Tese

não informado

## Situação

APROVADO
[Súmula vinculante nº 25 do STF | fonte: https://pangeabnp.pdpj.jus.br/api/v1/precedentes | base: 2026-10-15]
```

### 9. `python -m leis buscar "crédito rural" --limite 5`

```text
5 resultado(s) para "crédito rural" (bm25 em título/ementa):
1. Medida Provisória nº 1.376 de 15/07/2026 — Autoriza a criação de linhas de crédito para composição de dívidas para liquidação ou amortização de operações de crédito rural e de Cédulas de Produ…
   federal/medidas-provisorias/2026/mpv-1376-2026-07-15.md
2. Lei nº 4.829 de 05/11/1965 — Institucionaliza o crédito rural.
   federal/leis-ordinarias/1965/lei-4829-1965-11-05.md
3. Decreto nº 93.115 de 14/08/1986 — CRIA O FUNDO DE DESENVOLVIMENTO RURAL - FDR, O CONSELHO DE CREDITO RURAL E AGROINDUSTRIAL - CCRA E DA OUTRAS PROVIDENCIAS.
   federal/decretos/1986/dec-93115-1986-08-14.md
4. Decreto nº 54.019 de 14/07/1964 — CRIA A COORDENAÇÃO NACIONAL DE CREDITO RURAL - CNCR - E O FUNDO NACIONAL DE REFINANCIAMENTO RURAL E DA OUTRAS PROVIDENCIAS.
   federal/decretos/1964/dec-54019-1964-07-14.md
5. Decreto nº 12.956 de 05/05/2026 — Altera o Decreto nº 12.381, de 11 de fevereiro de 2025, para prorrogar os prazos e autorizar medidas adicionais de regularização de operações de créd…
   federal/decretos/2026/dec-12956-2026-05-05.md
```

### 10. `python -m leis norma "lei 13986/2020"`

```text
Lei nº 13.986 de 07/04/2020
  Lei Ordinária 13986/2020 · federal · vigente
  Ementa: Institui o Fundo Garantidor Solidário (FGS); dispõe sobre o patrimônio rural em afetação, a Cédula Imobiliária Rural (CIR), a escrituração de títulos de crédito e a concessão de subvenção econômica para empresas cerealistas; altera as Leis nºs 8.427, de 27 de maio de 1992, 8.929, de 22 de agosto de 1994, 11.076, de 30 de dezembro de 2004, 10.931, de 2 de agosto de 2004, 12.865, de 9 de outubro de…
  Arquivo: federal/leis-ordinarias/2020/lei-13986-2020-04-07.md
  Fonte: https://normas.leg.br/?urn=urn:lex:br:federal:lei:2020-04-07;13986 · base: 2026-10-13 · texto: compilada (texto vigente)
```
