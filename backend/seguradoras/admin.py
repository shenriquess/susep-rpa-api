from django.contrib import admin

from .models import Seguradora


@admin.register(Seguradora)
class SeguradoraAdmin(admin.ModelAdmin):
    list_display = ("nome_razao_social", "cnpj", "email", "atualizado_em")
    search_fields = ("nome_razao_social", "cnpj", "email")
