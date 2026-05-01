from rest_framework import serializers

from .models import Seguradora, apenas_digitos_cnpj

# Limite defensivo por requisição (evita payloads acidentais ou abuso em ambiente de teste).
MAX_REGISTROS_IMPORTACAO = 5000


class SeguradoraSerializer(serializers.ModelSerializer):
    class Meta:
        model = Seguradora
        fields = (
            "id",
            "nome_razao_social",
            "endereco",
            "cnpj",
            "email",
            "criado_em",
            "atualizado_em",
        )
        read_only_fields = ("id", "criado_em", "atualizado_em")


class SeguradoraEntradaSerializer(serializers.Serializer):
    """Payload vindo do bot (importação em lote)."""

    nome_razao_social = serializers.CharField(max_length=512, trim_whitespace=True)
    endereco = serializers.CharField(
        allow_blank=True, default="", max_length=8192, trim_whitespace=True
    )
    cnpj = serializers.CharField(max_length=32, trim_whitespace=True)
    email = serializers.CharField(
        allow_blank=True, default="", max_length=512, trim_whitespace=True
    )

    def validate_cnpj(self, value: str) -> str:
        digits = apenas_digitos_cnpj(value)
        if len(digits) != 14:
            raise serializers.ValidationError("CNPJ deve conter exatamente 14 dígitos.")
        return digits


class ImportarSeguradorasSerializer(serializers.Serializer):
    seguradoras = SeguradoraEntradaSerializer(many=True)

    def validate_seguradoras(self, value: list) -> list:
        if not value:
            raise serializers.ValidationError(
                "O campo 'seguradoras' deve conter ao menos um item."
            )
        if len(value) > MAX_REGISTROS_IMPORTACAO:
            raise serializers.ValidationError(
                f"No máximo {MAX_REGISTROS_IMPORTACAO} registros por requisição."
            )
        return value
