"""
Testes unitários para susep_parser.py.

Usa HTML fixo (snapshot real da SUSEP) — não depende de rede.
"""

import sys
import os
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from susep_parser import parse_susep_results_html

# ---------------------------------------------------------------------------
# Fragmento HTML mínimo que replica a estrutura real da SUSEP
# ---------------------------------------------------------------------------
HTML_UMA_EMPRESA = """
<html><body>
<table style="padding-left: 32%">
  <tr><td><strong>JUNTO SEGUROS S.A.</strong></td></tr>
  <tr><td>CNPJ: 84.948.157/0001-33</td></tr>
  <tr><td>Endereço: AV. DR. DÁRIO LOPES DOS SANTOS, 2197</td></tr>
  <tr><td>CURITIBA - Cep: 80210010</td></tr>
  <tr><td>E-mail: elisafm@juntoseguros.com</td></tr>
</table>
</body></html>
"""

HTML_DUAS_EMPRESAS = """
<html><body>
<table style="padding-left: 32%">
  <tr><td><strong>JUNTO SEGUROS S.A.</strong></td></tr>
  <tr><td>CNPJ: 84.948.157/0001-33</td></tr>
  <tr><td>Endereço: AV. DR. DÁRIO LOPES DOS SANTOS, 2197</td></tr>
  <tr><td>CURITIBA - Cep: 80210010</td></tr>
  <tr><td>E-mail: elisafm@juntoseguros.com</td></tr>
</table>
<table style="padding-left: 32%">
  <tr><td><strong>OUTRA SEGURADORA LTDA</strong></td></tr>
  <tr><td>CNPJ: 11.222.333/0001-44</td></tr>
  <tr><td>Endereço: RUA B, 99</td></tr>
  <tr><td>SAO PAULO - Cep: 01310100</td></tr>
  <tr><td>E-mail: contato@outra.com</td></tr>
</table>
</body></html>
"""

HTML_SEM_EMPRESA = "<html><body><p>Nenhuma empresa encontrada</p></body></html>"

HTML_CNPJ_FALTANDO = """
<html><body>
<table style="padding-left: 32%">
  <tr><td><strong>EMPRESA SEM CNPJ</strong></td></tr>
  <tr><td>Endereço: Rua X</td></tr>
</table>
</body></html>
"""

HTML_EMAIL_VARIANTES = """
<html><body>
<table style="padding-left: 32%">
  <tr><td><strong>EMPRESA A</strong></td></tr>
  <tr><td>CNPJ: 11.111.111/0001-11</td></tr>
  <tr><td>email: minusculo@a.com</td></tr>
</table>
<table style="padding-left: 32%">
  <tr><td><strong>EMPRESA B</strong></td></tr>
  <tr><td>CNPJ: 22.222.222/0001-22</td></tr>
  <tr><td>E-mail: comhifen@b.com</td></tr>
</table>
<table style="padding-left: 32%">
  <tr><td><strong>EMPRESA C</strong></td></tr>
  <tr><td>CNPJ: 33.333.333/0001-33</td></tr>
  <tr><td>EMAIL: maiusculo@c.com</td></tr>
</table>
</body></html>
"""


class TestParseSusepResultsHtml(unittest.TestCase):

    def test_extrai_uma_empresa(self):
        registros = parse_susep_results_html(HTML_UMA_EMPRESA)
        self.assertEqual(len(registros), 1)

    def test_campos_corretos(self):
        rec = parse_susep_results_html(HTML_UMA_EMPRESA)[0]
        self.assertEqual(rec["nome_razao_social"], "JUNTO SEGUROS S.A.")
        self.assertEqual(rec["cnpj"], "84.948.157/0001-33")
        self.assertIn("DÁRIO LOPES", rec["endereco"])
        self.assertIn("80210010", rec["endereco"])
        self.assertEqual(rec["email"], "elisafm@juntoseguros.com")

    def test_extrai_duas_empresas(self):
        registros = parse_susep_results_html(HTML_DUAS_EMPRESAS)
        self.assertEqual(len(registros), 2)
        nomes = [r["nome_razao_social"] for r in registros]
        self.assertIn("JUNTO SEGUROS S.A.", nomes)
        self.assertIn("OUTRA SEGURADORA LTDA", nomes)

    def test_html_vazio_retorna_lista_vazia(self):
        self.assertEqual(parse_susep_results_html(""), [])

    def test_sem_empresa_retorna_lista_vazia(self):
        self.assertEqual(parse_susep_results_html(HTML_SEM_EMPRESA), [])

    def test_empresa_sem_cnpj_ignorada(self):
        registros = parse_susep_results_html(HTML_CNPJ_FALTANDO)
        self.assertEqual(len(registros), 0)

    def test_email_variantes(self):
        """Cobre 'email:', 'E-mail:' e 'EMAIL:' — todas devem ser reconhecidas."""
        registros = parse_susep_results_html(HTML_EMAIL_VARIANTES)
        self.assertEqual(len(registros), 3)
        emails = {r["nome_razao_social"]: r["email"] for r in registros}
        self.assertEqual(emails["EMPRESA A"], "minusculo@a.com")
        self.assertEqual(emails["EMPRESA B"], "comhifen@b.com")
        self.assertEqual(emails["EMPRESA C"], "maiusculo@c.com")

    def test_chaves_obrigatorias_presentes(self):
        rec = parse_susep_results_html(HTML_UMA_EMPRESA)[0]
        for chave in ("nome_razao_social", "cnpj", "endereco", "email"):
            self.assertIn(chave, rec)


if __name__ == "__main__":
    unittest.main()
