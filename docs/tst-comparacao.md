# TST: acervo novo (coletor `tst.py`) x acervo antigo

Gerado em 2026-10-27. O acervo antigo (ctresb/leis, `jurisprudencia/tst/`) foi só lido.

## Contagens

| Tipo | Antigo | Novo | Observação |
|---|---|---|---|
| Súmulas | 463 | 463 | 1 a 463, sem lacuna nos dois |
| OJ SDI-1 | 421 | 421 | |
| OJ SDI-1 Transitória | 77 | 79 | o antigo não tem as OJ-SDI1T 17 e 60 |
| OJ SDI-2 | 158 | 158 | |
| OJ SDC | 38 | 38 | |
| OJ Tribunal Pleno/Órgão Especial | 0 | 13 | ausente no antigo |
| Precedentes Normativos | 0 | 120 | ausente no antigo |
| **Total** | **1.157** | **1.292** | |

Estrutura: o antigo guarda as OJs numa pasta só (`orientacoes-jurisprudenciais/oj-sdi1-N.md`, com
`numero: "SDI1-394"`). O novo separa por órgão (`oj-sdi1/oj-N.md`, `oj-sdi1-transitoria/`, `oj-sdi2/`,
`oj-sdc/`, `oj-pleno/`, `precedentes-normativos/pn-N.md`) e usa `numero: "394"` mais `orgao`.

## Diferenças relevantes

1. **Edição.** O antigo declara "caderno consolidado do tribunal" e aponta para `Livro-Internet.pdf`
   (edição de 2016, com páginas e texto de edições mais novas misturados). O novo vem da edição 2025
   (até a Res. 225/2025). Exemplo: Súmula 90 consta como não revogada no antigo e cancelada no novo;
   Súmula 331 traz no novo a marca de cancelamento do item I (Res. 225/2025).
2. **Situação.** O antigo só tem `revogada` (132 súmulas e 278 OJs marcadas). O novo acrescenta `situacao`
   (vigente, alterada, cancelada, convertida, incorporada, parcialmente-cancelada), `resolucao`, `natureza`
   (PNs) e a linha com a resolução e data. Das 463 súmulas, 98 estão `revogada: true` no novo contra 132 no
   antigo; a diferença não foi investigada caso a caso (INCERTO). Amostra: o novo corrige a Súmula 90.
3. **Qualidade do texto.** O antigo traz lixo de layout: cabeçalho do verbete colado ao corpo
   (`SUM-331 CONTRATO ... LEGALI-\nDADE`), rodapés ("A-98 Súmulas"), hifenização não desfeita e, na
   OJ SDC 38, o início da seção de Precedentes Normativos dentro do texto. O novo remove cabeçalhos de
   página, desfaz hifenização e separa assunto, situação e texto.
4. **Histórico.** O novo guarda o histórico de redações anteriores numa seção `## Histórico`; o antigo
   tem o histórico misturado ao corpo.
5. **Similaridade de palavras (corpo sem histórico, Jaccard menor que 0,8):** 63 súmulas, 99 OJ SDI-1,
   7 OJ SDI-2, 4 OJ SDC, 8 OJ SDI-1T. A maior parte vem de redações novas de 2017 a 2025 e da limpeza
   do layout; não conferi um a um.
6. **Datas.** `data` no novo é a data da resolução ou publicação citada no cabeçalho (primeira data
   completa depois de DJ/DEJT); no antigo era a data da última alteração conforme a edição de 2016.
   Faltam datas em 10 verbetes (livro sem resolução no cabeçalho) e na maioria dos PNs vigentes.

## Pasta do novo acervo

`leis-abertas-acervo/jurisprudencia/tst/` ainda tem `orientacoes-jurisprudenciais\` (694
arquivos importados do acervo antigo) e `sumulas\` (os 463 arquivos antigos foram **sobrescritos** pelo
coletor, mesmos nomes). A pasta `orientacoes-jurisprudenciais\` ficou intacta e passa a duplicar as OJs
novas; decidir se deve ser removida.
