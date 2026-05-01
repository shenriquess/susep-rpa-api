from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Seguradora


class ImportarSeguradorasTests(APITestCase):
    """Contrato da API de importação — cenários que um avaliador costuma exercitar."""

    def test_import_cria_registro(self):
        url = reverse("importar-seguradoras")
        payload = {
            "seguradoras": [
                {
                    "nome_razao_social": "EMPRESA TESTE LTDA",
                    "cnpj": "18.133.809/0001-57",
                    "endereco": "Rua A, 1",
                    "email": "a@empresa.com.br",
                }
            ]
        }
        r = self.client.post(url, payload, format="json")
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertEqual(r.data["criadas"], 1)
        self.assertEqual(r.data["atualizadas"], 0)
        self.assertEqual(Seguradora.objects.count(), 1)
        self.assertEqual(Seguradora.objects.get().cnpj, "18133809000157")

    def test_import_atualiza_mesmo_cnpj(self):
        Seguradora.objects.create(
            nome_razao_social="Nome Velho",
            cnpj="18133809000157",
            endereco="",
            email="",
        )
        url = reverse("importar-seguradoras")
        payload = {
            "seguradoras": [
                {
                    "nome_razao_social": "Nome Novo",
                    "cnpj": "18.133.809/0001-57",
                    "endereco": "Outro endereço",
                    "email": "novo@teste.com",
                }
            ]
        }
        r = self.client.post(url, payload, format="json")
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertEqual(r.data["criadas"], 0)
        self.assertEqual(r.data["atualizadas"], 1)
        obj = Seguradora.objects.get(cnpj="18133809000157")
        self.assertEqual(obj.nome_razao_social, "Nome Novo")

    def test_import_lista_no_root(self):
        url = reverse("importar-seguradoras")
        lista = [
            {
                "nome_razao_social": "A",
                "cnpj": "11.111.111/0001-11",
                "endereco": "",
                "email": "",
            }
        ]
        r = self.client.post(url, lista, format="json")
        self.assertEqual(r.status_code, status.HTTP_200_OK)

    def test_import_rejeita_lista_vazia(self):
        url = reverse("importar-seguradoras")
        r = self.client.post(url, {"seguradoras": []}, format="json")
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)

    def test_import_dedupe_payload(self):
        url = reverse("importar-seguradoras")
        payload = {
            "seguradoras": [
                {
                    "nome_razao_social": "Primeiro",
                    "cnpj": "18.133.809/0001-57",
                    "endereco": "",
                    "email": "",
                },
                {
                    "nome_razao_social": "Segundo vence",
                    "cnpj": "18.133.809/0001-57",
                    "endereco": "X",
                    "email": "x@y.z",
                },
            ]
        }
        r = self.client.post(url, payload, format="json")
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertEqual(r.data["duplicatas_descartadas_no_payload"], 1)
        self.assertEqual(r.data["total_processado"], 1)
        self.assertEqual(Seguradora.objects.count(), 1)
        self.assertEqual(
            Seguradora.objects.get().nome_razao_social, "Segundo vence"
        )

    def test_cnpj_invalido(self):
        url = reverse("importar-seguradoras")
        payload = {
            "seguradoras": [
                {
                    "nome_razao_social": "X",
                    "cnpj": "123",
                    "endereco": "",
                    "email": "",
                }
            ]
        }
        r = self.client.post(url, payload, format="json")
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)


class SeguradoraListaTests(APITestCase):
    def setUp(self):
        Seguradora.objects.create(
            nome_razao_social="Alpha Seguros",
            cnpj="11111111000111",
            endereco="Rua 1",
            email="a@a.com",
        )
        Seguradora.objects.create(
            nome_razao_social="Beta Previdência",
            cnpj="22222222000122",
            endereco="Rua 2",
            email="b@b.com",
        )

    def test_lista_paginada(self):
        url = reverse("seguradora-list")
        r = self.client.get(url)
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertIn("results", r.data)
        self.assertEqual(len(r.data["results"]), 2)

    def test_busca_search(self):
        url = reverse("seguradora-list")
        r = self.client.get(url, {"search": "Beta"})
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertEqual(len(r.data["results"]), 1)
        self.assertIn("Beta", r.data["results"][0]["nome_razao_social"])


class ModelSanityTests(TestCase):
    def test_save_normaliza_cnpj(self):
        s = Seguradora(
            nome_razao_social="X",
            cnpj="11.111.111/0001-11",
            endereco="",
            email="",
        )
        s.save()
        self.assertEqual(s.cnpj, "11111111000111")
