"""Regressão: cadastro com CPF/CNPJ mascarado (como a tela envia) era
recusado por max_length (cpf 11 / cnpj 14) — nenhum CPF chegou a ser salvo.

Manutenção #95 — ver /var/www/uidcore/Especificacao_Hotfix.md.
"""
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from clientes.models import AcionistaCliente, Cliente
from fornecedores.models import Fornecedor
from rh.models import Colaborador

CPF_OK = '529.982.247-25'
CNPJ_OK = '11.222.333/0001-81'


class DocumentoComMascaraTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser(email='doc@teste.dev', password='Teste12345')
        self.user.perfil = 'ADMIN'
        self.user.save()
        self.api = APIClient()
        self.api.force_authenticate(self.user)

    def test_cliente_pf_cpf_mascarado(self):
        r = self.api.post('/api/v1/clientes/', {
            'tipo_pessoa': 'PF', 'nome_razao_social': 'Ana', 'cpf': CPF_OK, 'documento': CPF_OK,
        }, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        c = Cliente.objects.get(pk=r.data['id'])
        self.assertEqual(c.cpf, '52998224725')
        self.assertEqual(c.documento, '52998224725')

    def test_cliente_pj_cnpj_mascarado(self):
        r = self.api.post('/api/v1/clientes/', {
            'tipo_pessoa': 'PJ', 'nome_razao_social': 'Empresa', 'cnpj': CNPJ_OK, 'documento': CNPJ_OK,
        }, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(Cliente.objects.get(pk=r.data['id']).cnpj, '11222333000181')

    def test_cpf_invalido_recusado_com_mensagem(self):
        r = self.api.post('/api/v1/clientes/', {
            'tipo_pessoa': 'PF', 'nome_razao_social': 'Ana', 'cpf': '123.456.789-00',
        }, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('cpf', r.data)
        self.assertIn('inválido', str(r.data['cpf']))

    def test_cpf_vazio_continua_aceito(self):
        r = self.api.post('/api/v1/clientes/', {
            'tipo_pessoa': 'PF', 'nome_razao_social': 'Sem CPF', 'cpf': '',
        }, format='json')
        self.assertEqual(r.status_code, 201, r.data)

    def test_acionista_cpf_mascarado(self):
        c = Cliente.objects.create(tipo_pessoa='PJ', nome_razao_social='Emp')
        r = self.api.post(f'/api/v1/clientes/{c.pk}/acionistas/', {
            'nome': 'Sócio', 'cpf': CPF_OK,
        }, format='json')
        self.assertIn(r.status_code, (200, 201), r.data)
        self.assertEqual(AcionistaCliente.objects.get(cliente=c).cpf, '52998224725')

    def test_fornecedor_cnpj_mascarado(self):
        r = self.api.post('/api/v1/fornecedores/', {
            'tipo_pessoa': 'PJ', 'nome_razao_social': 'Forn', 'cnpj': CNPJ_OK, 'documento': CNPJ_OK,
        }, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(Fornecedor.objects.get(pk=r.data['id']).cnpj, '11222333000181')

    def test_colaborador_cpf_mascarado(self):
        r = self.api.post('/api/v1/rh/colaboradores/', {
            'nome': 'Novo Colaborador', 'cpf': CPF_OK, 'regime': 'CLT',
        }, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(Colaborador.objects.get(pk=r.data['id']).cpf, '52998224725')

    def test_documento_vazio_duplicado_nao_quebra_constraint_unica(self):
        """RN-04 — dois clientes com documento vazio em sequência não
        podem colidir em IntegrityError: o mixin precisa gravar None
        (não ''), que o Postgres não considera duplicado em campo unique.
        """
        r1 = self.api.post('/api/v1/clientes/', {
            'tipo_pessoa': 'PF', 'nome_razao_social': 'Sem Documento 1', 'documento': '',
        }, format='json')
        self.assertEqual(r1.status_code, 201, r1.data)
        r2 = self.api.post('/api/v1/clientes/', {
            'tipo_pessoa': 'PF', 'nome_razao_social': 'Sem Documento 2', 'documento': '',
        }, format='json')
        self.assertEqual(r2.status_code, 201, r2.data)
