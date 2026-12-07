import re

from rest_framework import serializers

from common.validators import validar_cnpj, validar_cpf


class AuditFieldsMixin(serializers.Serializer):
    """
    Mixin para serializers de model que herda common.models.BaseModel.
    Expõe apenas o nome de quem criou/alterou — nunca o FK cru
    (created_by/updated_by), que não é gravável via payload (RN-03).
    """

    created_by_nome = serializers.CharField(
        source='created_by.nome_completo', read_only=True, default=''
    )
    updated_by_nome = serializers.CharField(
        source='updated_by.nome_completo', read_only=True, default=''
    )


class DocumentoSemMascaraMixin:
    """
    CPF/CNPJ chegam da tela com máscara ("123.456.789-01" = 14 caracteres,
    CNPJ = 18), mas o banco guarda só dígitos (cpf 11, cnpj/documento 14).
    O max_length do DRF roda ANTES de qualquer validate_<campo> (RN-01),
    então a máscara precisa sair em to_internal_value — senão o cadastro
    falha com "não mais que 11 caracteres". Também confere o dígito
    verificador (RN-02).

    Campo com null=True no model (ex.: Cliente/Fornecedor.documento,
    Colaborador.cpf) grava None quando vazio, não '' — preserva a
    constraint unique desses campos (RN-04). Não hardcoda o nome do
    campo: usa self.fields[campo].allow_null, que o ModelSerializer já
    deriva do null=True do model.
    """

    CAMPOS_SO_DIGITOS = ('documento', 'cpf', 'cnpj')

    def to_internal_value(self, data):
        if hasattr(data, 'copy'):
            data = data.copy()
            for campo in self.CAMPOS_SO_DIGITOS:
                if campo not in data or campo not in self.fields:
                    continue
                valor = data.get(campo)
                if isinstance(valor, str):
                    if valor:
                        valor = re.sub(r'\D', '', valor)
                    if not valor and self.fields[campo].allow_null:
                        valor = None
                    data[campo] = valor
        return super().to_internal_value(data)

    def validate_cpf(self, value):
        if value:
            validar_cpf(value)
        return value

    def validate_cnpj(self, value):
        if value:
            validar_cnpj(value)
        return value
