from django.db import models


def apenas_digitos_cnpj(valor: str) -> str:
    d = "".join(c for c in (valor or "") if c.isdigit())
    return d[:14]


class Seguradora(models.Model):
    """Dados extraídos da consulta SUSEP (Relação de Empresas)."""

    nome_razao_social = models.CharField(max_length=512)
    endereco = models.TextField(blank=True)
    cnpj = models.CharField(max_length=14, unique=True, db_index=True)
    email = models.CharField(max_length=512, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["nome_razao_social"]

    def __str__(self) -> str:
        return f"{self.nome_razao_social} ({self.cnpj})"

    def save(self, *args, **kwargs):
        self.cnpj = apenas_digitos_cnpj(self.cnpj)
        super().save(*args, **kwargs)
