"""Testes da Fase 1 (consulta). Rodar:  python -I tests/test_cli.py   (ou python -m unittest discover -s tests)

Não dependem do acervo real: usam um mini-acervo criado em pasta temporária.
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from leis import __main__ as cli          # noqa: E402
from leis import consulta, indice         # noqa: E402

LEI_4504 = '''---
titulo: "Lei nº 4.504 de 30/11/1964"
tipo: "Lei Ordinária"
numero: "4504"
data: 1964-11-30
ementa: "Dispõe sôbre o Estatuto da Terra, e dá outras providências."
revogada: false
versao_texto: "compilada (texto vigente)"
fonte: "https://normas.leg.br/?urn=urn:lex:br:federal:lei:1964-11-30;4504"
baixado_em: 2026-10-13
---
# Lei nº 4.504 de 30/11/1964

**LEI Nº 4.504, DE 30 DE NOVEMBRO DE 1964**

### TÍTULO III — DA POLÍTICA AGRÍCOLA

**Art. 1º** Esta Lei regula os direitos e obrigações concernentes aos bens imóveis rurais.

**§ 1º** Considera-se Reforma Agrária o conjunto de medidas.

**Art. 94.** Texto do artigo 94.

**Art. 95.** Quanto ao arrendamento rural, observar-se-ão os seguintes princípios:

I - os prazos de arrendamento terminarão sempre depois de ultimada a colheita;

**§ 1º** Parágrafo do artigo 95.

**Art. 95-A.** Fica instituído o Programa de Arrendamento Rural.

#### CAPÍTULO II — DA PARCERIA

**Art. 96.** Na parceria agrícola, pecuária, agro-industrial e extrativa.

**Art. 1.000.** Artigo com milhar.
'''

SUMULA_STJ = '''---
titulo: "Súmula nº 369 do STJ"
tribunal: "STJ"
tipo: "Súmula"
numero: "369"
data: 2009-02-16
revogada: false
fonte: "https://www.stj.jus.br/docs_internet/SumulasSTJ.pdf"
baixado_em: 2026-10-15
---
# Súmula nº 369 do STJ

Súmula 369

DIREITO EMPRESARIAL - ARRENDAMENTO MERCANTIL

Enunciado
No contrato de arrendamento mercantil (leasing), ainda que haja
cláusula resolutiva expressa, é necessária a notificação prévia do
arrendatário para constituí-lo em mora.

Órgão Julgador
SEGUNDA SEÇÃO

Fonte
DJE DATA:25/02/2009

Excerto dos Precedentes Originários
"Texto longo dos precedentes que não deve aparecer no resumo."
'''

SV_13 = '''---
titulo: "Súmula vinculante nº 13 do STF"
tribunal: "STF"
tipo: "Súmula vinculante"
numero: "13"
data: 2008-08-21
fonte: "https://example.org/sv13"
baixado_em: 2026-10-15
---
# Súmula vinculante nº 13 do STF

## Questão
A nomeação de cônjuge, companheiro ou parente viola a Constituição Federal.

## Registro original do CNJ
```json
{"x": 1}
```
'''

CLT = '''---
titulo: "Decreto-Lei nº 5.452 de 01/05/1943"
tipo: "Decreto-Lei"
numero: "5452"
data: 1943-05-01
ementa: "Aprova a Consolidação das Leis do Trabalho."
revogada: false
fonte: "https://example.org/clt"
baixado_em: 2026-10-13
---
# Decreto-Lei nº 5.452

**Art. 1º** Esta Consolidação estatui as normas que regulam as relações individuais e coletivas de trabalho.
'''

CF = '''# Constituição da República Federativa do Brasil de 1988

> Fonte: [texto compilado do Planalto](https://www.planalto.gov.br/ccivil_03/constituicao/constituicaocompilado.htm), obtido em 2026-10-20.

**Art. 5º** Todos são iguais perante a lei.
'''


def _executar(*argv):
    saida, erro = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erro):
        codigo = cli.main(list(argv))
    return codigo, saida.getvalue(), erro.getvalue()


class TestIdentificar(unittest.TestCase):
    def ident(self, s):
        r = consulta.identificar(s)
        self.assertIsNotNone(r, s)
        return r

    def test_lei_com_pontos_e_ano_longo(self):
        r = self.ident("lei 4504/1964")
        self.assertEqual((r["tipo"], r["numero"], r["anos"]), ("lei", "4504", [1964]))

    def test_lei_ano_curto(self):
        r = self.ident("Lei 4.504/64")
        self.assertEqual((r["tipo"], r["numero"], r["anos"]), ("lei", "4504", [1964]))
        self.assertEqual(self.ident("lei 8.078/90")["anos"], [1990])
        self.assertIn(2005, self.ident("lei 11.101/05")["anos"])

    def test_lei_por_extenso(self):
        r = self.ident("Lei nº 10.406, de 10 de janeiro de 2002")
        self.assertEqual((r["tipo"], r["numero"], r["anos"]), ("lei", "10406", [2002]))
        r = self.ident("Lei Ordinária n° 4.504 de 30/11/1964")
        self.assertEqual((r["numero"], r["anos"]), ("4504", [1964]))

    def test_lei_complementar(self):
        for s in ("LC 108/2005", "lei complementar 108/2005", "Lei Complementar nº 108, de 29 de maio de 2001"):
            r = self.ident(s)
            self.assertEqual((r["tipo"], r["numero"]), ("lc", "108"), s)
        self.assertEqual(self.ident("LC 108/2005")["anos"], [2005])

    def test_decreto_lei_e_decreto(self):
        for s in ("decreto-lei 5452/1943", "Decreto Lei nº 5.452/43", "DL 5452/1943"):
            r = self.ident(s)
            self.assertEqual((r["tipo"], r["numero"], r["anos"]), ("dl", "5452", [1943]), s)
        r = self.ident("decreto 9.000/2017")
        self.assertEqual((r["tipo"], r["numero"], r["anos"]), ("decreto", "9000", [2017]))
        self.assertEqual(self.ident("decreto legislativo 6/2020")["tipo"], "dlg")

    def test_constituicao_e_apelidos(self):
        for s in ("cf", "CF/88", "constituição federal", "Constituição"):
            self.assertEqual(self.ident(s)["tipo"], "cf", s)
        r = self.ident("cc")
        self.assertEqual((r["tipo"], r["numero"], r["anos"]), ("lei", "10406", [2002]))
        self.assertEqual(self.ident("CLT")["numero"], "5452")

    def test_emenda_sem_ano_e_com_ano(self):
        r = self.ident("emenda 132")
        self.assertEqual((r["tipo"], r["numero"], r["anos"]), ("ec", "132", []))
        r = self.ident("EC 132/2023")
        self.assertEqual((r["tipo"], r["numero"], r["anos"]), ("ec", "132", [2023]))
        self.assertEqual(self.ident("emenda constitucional nº 45")["numero"], "45")

    def test_medida_provisoria_com_reedicao(self):
        r = self.ident("MP 2.200-2/2001")
        self.assertEqual((r["tipo"], r["numero"], r["anos"]), ("mp", "2200-2", [2001]))

    def test_ilegivel(self):
        self.assertIsNone(consulta.identificar("blablabla"))
        self.assertIsNone(consulta.identificar(""))

    def test_normalizar_artigo(self):
        n = consulta.normalizar_artigo
        self.assertEqual(n("95"), (95, ""))
        self.assertEqual(n("95-A"), (95, "A"))
        self.assertEqual(n("95a"), (95, "A"))
        self.assertEqual(n("Art. 1º"), (1, ""))
        self.assertEqual(n("1.045"), (1045, ""))
        self.assertEqual(n("3º-A"), (3, "A"))
        self.assertIsNone(n("xyz"))


class TestFrontMatter(unittest.TestCase):
    def test_campos_basicos(self):
        meta, corpo = indice.parse_front_matter(LEI_4504)
        self.assertEqual(meta["titulo"], "Lei nº 4.504 de 30/11/1964")
        self.assertEqual(meta["numero"], "4504")
        self.assertEqual(meta["data"], "1964-11-30")
        self.assertIs(meta["revogada"], False)
        self.assertTrue(corpo.startswith("# Lei nº 4.504"))

    def test_tolerante(self):
        txt = ('---\r\ntitulo: \'Lei d\'\'água\'\r\nementa: "Com \\"aspas\\" e acentos: ção"\r\n'
               'situacao: Vigente  # comentário\r\nlista:\r\n  - a\r\n  - b\r\nlixo sem dois pontos\r\n---\r\ncorpo')
        meta, corpo = indice.parse_front_matter(txt)
        self.assertEqual(meta["titulo"], "Lei d'água")
        self.assertEqual(meta["ementa"], 'Com "aspas" e acentos: ção')
        self.assertEqual(meta["situacao"], "Vigente")
        self.assertEqual(meta["lista"], "a; b")
        self.assertEqual(corpo, "corpo")

    def test_sem_cabecalho_ou_incompleto(self):
        self.assertEqual(indice.parse_front_matter("# Só texto"), ({}, "# Só texto"))
        self.assertEqual(indice.parse_front_matter("---\ntitulo: x\nsem fim")[0], {})


class TestArtigo(unittest.TestCase):
    def setUp(self):
        _, self.corpo = indice.parse_front_matter(LEI_4504)

    def test_95_nao_inclui_95a(self):
        r = consulta.extrair_artigo(self.corpo, "95")
        self.assertIsNotNone(r)
        self.assertIn("Quanto ao arrendamento rural", r["texto"])
        self.assertIn("§ 1º", r["texto"])
        self.assertNotIn("Fica instituído", r["texto"])
        self.assertNotIn("Art. 94", r["texto"])

    def test_95a_separado_e_corta_no_capitulo(self):
        r = consulta.extrair_artigo(self.corpo, "95-A")
        self.assertIn("Programa de Arrendamento Rural", r["texto"])
        self.assertNotIn("CAPÍTULO", r["texto"])
        self.assertNotIn("Art. 96", r["texto"])
        self.assertEqual(consulta.extrair_artigo(self.corpo, "95a")["texto"], r["texto"])

    def test_ordinal_milhar_e_inexistente(self):
        self.assertIn("Esta Lei regula", consulta.extrair_artigo(self.corpo, "1")["texto"])
        self.assertIn("Esta Lei regula", consulta.extrair_artigo(self.corpo, "1º")["texto"])
        self.assertIn("milhar", consulta.extrair_artigo(self.corpo, "1000")["texto"])
        self.assertIn("milhar", consulta.extrair_artigo(self.corpo, "1.000")["texto"])
        self.assertIsNone(consulta.extrair_artigo(self.corpo, "999"))
        self.assertIsNone(consulta.extrair_artigo(self.corpo, "abc"))

    def test_ultimo_artigo_vai_ate_o_fim(self):
        self.assertEqual(consulta.extrair_artigo(self.corpo, "1000")["texto"], "**Art. 1.000.** Artigo com milhar.")

    def test_texto_sem_negrito(self):
        corpo = "Art. 1º Primeiro.\n\nArt. 2º Segundo.\nParágrafo.\n\nArt. 3º Terceiro."
        self.assertEqual(consulta.extrair_artigo(corpo, "2")["texto"], "Art. 2º Segundo.\nParágrafo.")


class TestIntegracao(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.acervo = os.path.join(cls.tmp.name, "acervo")
        cls.db = os.path.join(cls.tmp.name, "indice.sqlite")
        arquivos = {
            "federal/leis-ordinarias/1964/lei-4504-1964-11-30.md": LEI_4504,
            "federal/decretos-lei/1943/del-5452-1943-05-01.md": CLT,
            "jurisprudencia/stj/sumulas/sumula-369.md": SUMULA_STJ,
            "jurisprudencia/stf/sumulas-vinculantes/sumula-vinculante-13.md": SV_13,
            "federal/leis-ordinarias/_interno.md": "---\ntitulo: ignorar\n---\n",
            "constituicao.md": CF,
            "README.md": "# fora do índice",
        }
        for rel, txt in arquivos.items():
            p = os.path.join(cls.acervo, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8", newline="\n") as f:
                f.write(txt)
        cls.est = indice.construir(cls.acervo, cls.db, saida=lambda m: None)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def cli(self, *args):
        return _executar(*args, "--acervo", self.acervo, "--db", self.db)

    def test_indice_ignora_internos(self):
        self.assertEqual(self.est["total"], 5)          # 4 normas + constituição; _interno.md e README fora
        self.assertEqual(self.est["erros"], 0)

    def test_norma(self):
        cod, out, _ = self.cli("norma", "lei 4.504/64")
        self.assertEqual(cod, 0)
        self.assertIn("Estatuto da Terra", out)
        self.assertIn("federal/leis-ordinarias/1964/lei-4504-1964-11-30.md", out)
        cod, out, _ = self.cli("norma", "decreto-lei 5452/1943", "--json")
        self.assertEqual(json.loads(out)["norma"]["numero"], "5452")
        cod, out, _ = self.cli("norma", "cf")
        self.assertIn("Constituição", out)

    def test_artigo(self):
        cod, out, _ = self.cli("artigo", "lei 4504/1964", "95")
        self.assertEqual(cod, 0)
        self.assertIn("Quanto ao arrendamento rural", out)
        self.assertNotIn("Programa de Arrendamento", out)
        self.assertIn("fonte: https://normas.leg.br", out)
        self.assertIn("base: 2026-10-13", out)
        cod, out, _ = self.cli("artigo", "lei 4504/1964", "95-A", "--json")
        d = json.loads(out)
        self.assertTrue(d["ok"])
        self.assertIn("Programa", d["texto"])
        cod, out, err = self.cli("artigo", "lei 4504/1964", "777")
        self.assertEqual(cod, 1)
        self.assertIn("não encontrado", err)

    def test_sumula(self):
        cod, out, _ = self.cli("sumula", "stj", "369")
        self.assertEqual(cod, 0)
        self.assertIn("notificação prévia", out)
        self.assertNotIn("Texto longo dos precedentes", out)
        cod, out, _ = self.cli("sumula", "sv", "13")
        self.assertIn("nomeação de cônjuge", out)
        self.assertNotIn('"x"', out)
        cod, out, _ = self.cli("sumula", "stj", "1", "--json")
        self.assertEqual(cod, 1)
        self.assertFalse(json.loads(out)["ok"])

    def test_buscar(self):
        cod, out, _ = self.cli("buscar", "arrendamento rural")
        self.assertEqual(cod, 0, out)
        d = json.loads(self.cli("buscar", "Consolidação Trabalho", "--json")[1])
        self.assertEqual(d["resultados"][0]["numero"], "5452")
        d = json.loads(self.cli("buscar", "terra", "--tipo", "lc", "--json")[1])
        self.assertEqual(d["total"], 0)
        d = json.loads(self.cli("buscar", "notificação arrendamento mercantil", "--json")[1])
        self.assertEqual(d["resultados"][0]["numero"], "369")      # resumo do corpo entra no FTS
        d = json.loads(self.cli("buscar", "estatuto terra", "--desde", "1990", "--json")[1])
        self.assertEqual(d["total"], 0)

    def test_texto_exige_corpo_e_funciona_com_corpo(self):
        cod, _, err = self.cli("texto", "notificação")
        self.assertEqual(cod, 1)
        self.assertIn("NÃO tem o corpo", err)
        db2 = os.path.join(self.tmp.name, "com_corpo.sqlite")
        indice.construir(self.acervo, db2, com_texto=True, saida=lambda m: None)
        cod, out, _ = _executar("texto", "notificação prévia", "--acervo", self.acervo, "--db", db2)
        self.assertEqual(cod, 0)
        self.assertIn("Súmula nº 369 do STJ", out)
        self.assertIn("notificação prévia", out)

    def test_incremental(self):
        db3 = os.path.join(self.tmp.name, "inc.sqlite")
        indice.construir(self.acervo, db3, saida=lambda m: None)
        est = indice.construir(self.acervo, db3, saida=lambda m: None)
        self.assertEqual((est["processados"], est["removidos"]), (0, 0))
        caminho = os.path.join(self.acervo, "federal/decretos-lei/1943/del-5452-1943-05-01.md")
        with open(caminho, "a", encoding="utf-8") as f:
            f.write("\n**Art. 2º** Considera-se empregador a empresa.\n")
        novo = os.path.join(self.acervo, "federal/leis-ordinarias/1964/lei-9999-1964-01-01.md")
        with open(novo, "w", encoding="utf-8") as f:
            f.write(LEI_4504.replace("4504", "9999").replace("Estatuto da Terra", "Outra coisa"))
        est = indice.construir(self.acervo, db3, saida=lambda m: None)
        self.assertEqual((est["processados"], est["removidos"], est["total"]), (2, 0, 6))
        os.remove(novo)
        est = indice.construir(self.acervo, db3, saida=lambda m: None)
        self.assertEqual((est["processados"], est["removidos"], est["total"]), (0, 1, 5))
        con = consulta.abrir_db(db3)
        try:
            self.assertEqual(len(consulta.buscar(con, "Outra coisa")), 0)
            self.assertEqual(len(consulta.buscar(con, "Estatuto da Terra")), 1)
        finally:
            con.close()

    def test_sem_indice_usa_arquivos(self):
        cod, out, _ = _executar("artigo", "lei 4504/1964", "94", "--acervo", self.acervo,
                                "--db", os.path.join(self.tmp.name, "nao_existe.sqlite"))
        self.assertEqual(cod, 0)
        self.assertIn("Texto do artigo 94", out)


class TestDoisAcervos(unittest.TestCase):
    """O acervo prioritário prevalece e esconde as pastas listadas em _substitui.txt."""

    SUM = """---
titulo: "Súmula nº {n} do STJ"
tribunal: "STJ"
tipo: "Súmula"
numero: "{n}"
revogada: {rev}
situacao: "{sit}"
fonte: "https://example.org"
baixado_em: 2026-10-27
---
# Súmula nº {n} do STJ

Enunciado {marca}.

## Histórico

Redação antiga.
"""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.novo, self.base = os.path.join(tmp.name, "novo"), os.path.join(tmp.name, "base")
        self.db = os.path.join(tmp.name, "i.sqlite")
        self.acervo = self.novo + os.pathsep + self.base
        self.grava(self.base, "constituicao.md", CF)
        self.grava(self.base, "jurisprudencia/stj/sumulas/sumula-1.md", self.sumula(1, "false", "vigente", "velho"))
        self.grava(self.base, "jurisprudencia/stj/sumulas/sumula-2.md", self.sumula(2, "false", "vigente", "velho"))
        self.grava(self.novo, "jurisprudencia/stj/sumulas/sumula-1.md",
                   self.sumula(1, "true", "Cancelada em 2022", "novo"))
        self.grava(self.novo, "_substitui.txt", "# comentário\njurisprudencia\n")

    def sumula(self, n, rev, sit, marca):
        return self.SUM.format(n=n, rev=rev, sit=sit, marca=marca)

    @staticmethod
    def grava(raiz, rel, texto):
        p = os.path.join(raiz, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(texto)

    def test_prioridade_substituicao_e_aviso(self):
        self.assertEqual(sorted(indice.listar_arquivos(self.acervo)),
                         ["constituicao.md", "jurisprudencia/stj/sumulas/sumula-1.md"])
        op = ["--acervo", self.acervo, "--db", self.db]
        for com_indice in (False, True):
            if com_indice:
                self.assertEqual(_executar("indexar", *op)[0], 0)
                self.assertEqual(indice.acervo_padrao(self.db), self.acervo)
            c, s, _ = _executar("sumula", "stj", "1", *op)
            self.assertEqual(c, 0)
            self.assertIn("Enunciado novo", s)
            self.assertIn("NÃO VIGENTE: Cancelada em 2022", s)
            self.assertNotIn("Redação antiga", s)
            self.assertEqual(_executar("sumula", "stj", "2", *op)[0], 1)     # escondida
            c, s, _ = _executar("artigo", "cf", "5", *op)                    # vem da base
            self.assertEqual(c, 0)
            self.assertIn("iguais perante a lei", s)


if __name__ == "__main__":
    unittest.main(verbosity=1)
