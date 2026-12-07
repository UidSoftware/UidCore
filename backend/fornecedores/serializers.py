from rest_framework import serializers
from common.serializers import AuditFieldsMixin, DocumentoSemMascaraMixin
from .models import AcionistaFornecedor, Fornecedor


class AcionistaFornecedorSerializer(DocumentoSemMascaraMixin, serializers.ModelSerializer):
    id = serializers.IntegerField(source='pk', read_only=True)

    class Meta:
        model = AcionistaFornecedor
        fields = ['id', 'nome', 'email', 'cpf', 'telefone', 'whatsapp', 'principal', 'is_active', 'created_at']
        read_only_fields = ['created_at']


class FornecedorSerializer(DocumentoSemMascaraMixin, AuditFieldsMixin, serializers.ModelSerializer):
    id = serializers.IntegerField(source='pk', read_only=True)
    acionistas = AcionistaFornecedorSerializer(many=True, read_only=True)
    categoria_display = serializers.CharField(source='get_categoria_display', read_only=True)
    tipo_pessoa_display = serializers.CharField(source='get_tipo_pessoa_display', read_only=True)

    class Meta:
        model = Fornecedor
        fields = [
            'id', 'tipo_pessoa', 'tipo_pessoa_display',
            'documento', 'cpf', 'cnpj', 'nome_razao_social',
            'telefone', 'email', 'endereco', 'cidade', 'estado', 'cep',
            'categoria', 'categoria_display',
            'contato_nome', 'contato_telefone', 'website',
            'inscricao_estadual', 'observacoes',
            'is_active', 'created_at', 'updated_at',
            'created_by_nome', 'updated_by_nome',
            'acionistas',
        ]
        read_only_fields = ['created_at', 'updated_at']
    # validate_documento REMOVIDO — mesma razão de clientes/serializers.py
