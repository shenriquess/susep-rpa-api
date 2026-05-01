from django.db import transaction
from drf_spectacular.utils import OpenApiExample, OpenApiResponse, extend_schema
from rest_framework import filters, status, viewsets
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Seguradora
from .serializers import ImportarSeguradorasSerializer, SeguradoraSerializer


def _dedupe_por_cnpj_ultimo_vence(itens: list[dict]) -> tuple[list[dict], int]:
    """
    Se o mesmo CNPJ aparece mais de uma vez no payload, mantém a última ocorrência
    e preserva a ordem da primeira aparição de cada CNPJ (comportamento previsível).
    """
    ordem: list[str] = []
    por_cnpj: dict[str, dict] = {}
    for row in itens:
        cnpj = row["cnpj"]
        if cnpj not in por_cnpj:
            ordem.append(cnpj)
        por_cnpj[cnpj] = row
    deduped = [por_cnpj[c] for c in ordem]
    descartados = len(itens) - len(deduped)
    return deduped, descartados


class ImportarSeguradorasView(APIView):
    """Importação em lote de seguradoras vindas do robô SUSEP."""

    @extend_schema(
        summary="Importar seguradoras (upsert por CNPJ)",
        description=(
            "Recebe uma lista de seguradoras extraídas do portal da SUSEP e persiste no banco. "
            "Se o CNPJ já existir, os dados são **atualizados** (upsert). "
            "Se o mesmo CNPJ aparecer mais de uma vez no payload, a **última ocorrência vence** "
            "e o total de descartados é informado na resposta. "
            "Aceita `{\"seguradoras\": [...]}` ou uma lista JSON direta `[...]` no body."
        ),
        request=ImportarSeguradorasSerializer,
        responses={
            200: OpenApiResponse(
                description="Importação concluída com sucesso.",
                examples=[
                    OpenApiExample(
                        "Sucesso",
                        value={
                            "message": "Importação concluída.",
                            "total_recebido": 10,
                            "total_processado": 10,
                            "duplicatas_descartadas_no_payload": 0,
                            "criadas": 9,
                            "atualizadas": 1,
                        },
                    )
                ],
            ),
            400: OpenApiResponse(description="Payload inválido (CNPJ mal formatado, lista vazia etc.)."),
        },
        tags=["Importação"],
    )
    def post(self, request, *args, **kwargs):
        body = request.data
        if isinstance(body, list):
            payload = {"seguradoras": body}
        else:
            payload = body

        ser = ImportarSeguradorasSerializer(data=payload)
        ser.is_valid(raise_exception=True)
        itens_brutos = ser.validated_data["seguradoras"]
        itens, duplicatas_no_payload = _dedupe_por_cnpj_ultimo_vence(itens_brutos)

        criadas = 0
        atualizadas = 0

        with transaction.atomic():
            for row in itens:
                cnpj = row["cnpj"]
                defaults = {
                    "nome_razao_social": row["nome_razao_social"],
                    "endereco": row.get("endereco") or "",
                    "email": row.get("email") or "",
                }
                _obj, created = Seguradora.objects.update_or_create(
                    cnpj=cnpj,
                    defaults=defaults,
                )
                if created:
                    criadas += 1
                else:
                    atualizadas += 1

        return Response(
            {
                "message": "Importação concluída.",
                "total_recebido": len(itens_brutos),
                "total_processado": len(itens),
                "duplicatas_descartadas_no_payload": duplicatas_no_payload,
                "criadas": criadas,
                "atualizadas": atualizadas,
            },
            status=status.HTTP_200_OK,
        )


class SeguradoraPaginacao(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


@extend_schema(tags=["Seguradoras"])
class SeguradoraViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Listagem e detalhe das seguradoras importadas do portal SUSEP.

    **Filtros disponíveis:**
    - `?search=<termo>` — busca em nome, CNPJ e e-mail
    - `?ordering=nome_razao_social` ou `-atualizado_em` (sinal `-` inverte)
    - `?page=<n>&page_size=<n>` — paginação (padrão 20, máximo 100)
    """

    queryset = Seguradora.objects.all().order_by("nome_razao_social")
    serializer_class = SeguradoraSerializer
    pagination_class = SeguradoraPaginacao
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ("nome_razao_social", "cnpj", "email")
    ordering_fields = ("nome_razao_social", "criado_em", "atualizado_em")
    ordering = ("nome_razao_social",)
