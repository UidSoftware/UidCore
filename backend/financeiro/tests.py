"""Testes do modulo financeiro -- foco na Fase D (conciliacao bancaria automatica).

Cobre RF-D01 a RF-D11 e RN-D01 a RN-D07 da Especificacao_Hotfix.md (Manutencao #7).
"""
import os
import shutil
import tempfile
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db.models import Sum
from django.test import TestCase, override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from assinaturas.models import Assinatura, Periodicidade, Plano, StatusAssinatura
from clientes.models import Cliente
from fornecedores.models import Fornecedor
from vendas.models import Orcamento, Pedido

from . import parsers
from .conciliacao_service import auto_processar, criar_conciliacao, executar_matching, processar_extrato
from .models import (
    Aporte, Categoria, Conta, ConciliacaoExtrato, Despesa,
    ItemConciliacao, LivroCaixa, PadraoSeguroConciliacao, Receita,
)

# Manutencao 71 (RF-06/RN-05): testes que gravam FileField/ImageField
# NUNCA gravam no MEDIA_ROOT real do projeto -- usam diretorio temporario
# isolado, removido ao final da execucao do modulo.
_MEDIA_ROOT_TESTE = tempfile.mkdtemp()


def tearDownModule():
    shutil.rmtree(_MEDIA_ROOT_TESTE, ignore_errors=True)


def _make_user(email='admin@teste.com'):
    # is_staff=True (fix Manutencao #54, RN08): Conciliacao/PadraoSeguroConciliacao
    # (e o restante do modulo Financeiro) agora exigem IsAdmin puro -- o helper
    # ja se chamava "Admin Teste" mas nao setava is_staff, coincidindo com o
    # gap que o Sentinel encontrou (endpoints so com IsAuthenticated).
    return User.objects.create_user(
        email=email, password='senha123', nome_completo='Admin Teste', is_staff=True,
    )


def _make_conta(nome='Conta C6 PJ', saldo_inicial=Decimal('0')):
    return Conta.objects.create(nome=nome, tipo='CORRENTE', saldo_inicial=saldo_inicial)


# --- RF-D02 a RF-D04: parsers.py -----------------------------------------

class ParsersTest(TestCase):
    def test_parse_c6_entrada_e_saida(self):
        texto = (
            '03/08                  03/08                   Entrada PIX        '
            'Pix recebido c6 de LUIZ EDUARDO GONCALVES FERREIRA'
            '                                                             R$ 15,00\n'
            '03/08                  03/08                   Saída PIX          '
            'Pix enviado para INTEGRATOR TECHNOLOGY AND DESIGN'
            '                                                             -R$ 97,90\n'
        )
        resultado = parsers.parse_c6(texto, ano=2026)
        self.assertEqual(len(resultado), 2)
        self.assertEqual(resultado[0]['tipo'], 'ENTRADA')
        self.assertEqual(resultado[0]['valor'], Decimal('15.00'))
        self.assertEqual(resultado[0]['data'], date(2026, 8, 3))
        self.assertEqual(resultado[1]['tipo'], 'SAIDA')
        self.assertEqual(resultado[1]['valor'], Decimal('97.90'))

    def test_parse_c6_debito_de_cartao_fallback_rotulo_generico(self):
        # RF-H02: rotulo "Débito de Cartão" não está na lista fixa
        # (Entrada/Saída/Pagamento/Outros) -- precisa do fallback genérico
        # que decide o tipo pelo sinal do valor. Caso real: Posto Xodó.
        texto = (
            '05/08                  05/08                   Débito de Cartão   '
            'POSTO XODO V UBERLANDIA BRA'
            '                                                                   -R$ 10,00\n'
        )
        resultado = parsers.parse_c6(texto, ano=2026)
        self.assertEqual(len(resultado), 1)
        self.assertEqual(resultado[0]['tipo'], 'SAIDA')
        self.assertEqual(resultado[0]['valor'], Decimal('10.00'))
        self.assertEqual(resultado[0]['data'], date(2026, 8, 5))

    def test_parse_c6_ignora_linha_saldo_contabil(self):
        texto = (
            'Saldo contábil do dia 03/08/26                                   R$ 10,13\n'
        )
        self.assertEqual(parsers.parse_c6(texto, ano=2026), [])

    def test_parse_c6_pagamento_fatura_cartao(self):
        texto = (
            '12/08                  12/08                   Pagamento          '
            'PGTO FAT CARTAO C6'
            '                                                                  -R$ 125,99\n'
        )
        resultado = parsers.parse_c6(texto, ano=2026)
        self.assertEqual(len(resultado), 1)
        self.assertEqual(resultado[0]['tipo'], 'SAIDA')
        self.assertEqual(resultado[0]['valor'], Decimal('125.99'))

    def test_parse_c6_fatura_real(self):
        texto = (
            'Transações do cartão principal\n'
            'Lembrando: nesta fatura serão lançadas apenas transações feitas até 11/09/26.\n'
            '\n'
            '      20 ago   ANTHROPIC* CLAUDE SUB SA                      '
            'IOF Transações Exterior                         4,04\n'
            '      20 ago   ANTHROPIC* CLAUDE SUB SA                      '
            'USD 21,22 | Cotação USD: R$5,44                115,49\n'
        )
        resultado = parsers.parse_c6_fatura(texto, ano=2026)
        self.assertEqual(len(resultado), 2)
        self.assertEqual(resultado[0]['data'], date(2026, 8, 20))
        self.assertEqual(resultado[0]['valor'], Decimal('4.04'))
        self.assertEqual(resultado[0]['tipo'], 'SAIDA')
        self.assertEqual(resultado[1]['valor'], Decimal('115.49'))
        self.assertEqual(resultado[1]['tipo'], 'SAIDA')

    def test_parse_c6_fatura_sem_secao_retorna_vazio(self):
        self.assertEqual(parsers.parse_c6_fatura('texto qualquer sem a seção', ano=2026), [])

    def test_parse_c6_fatura_linha_pagamento_e_entrada(self):
        texto = (
            'Transações do cartão principal\n'
            '      15 set   Inclusao de Pagamento                          50,00\n'
        )
        resultado = parsers.parse_c6_fatura(texto, ano=2026)
        self.assertEqual(resultado[0]['tipo'], 'ENTRADA')

    def test_parse_btg_real_sem_realocacao(self):
        texto = (
            '21/07/2026                       Valor de Rendimento Remunera+'
            '                                                   0,01                                       204,25\n'
            '24/07/2026                       Pix enviado para Uid Software E Tecnologia Ltda'
            '                                 -204,00                                    0,25\n'
        )
        resultado = parsers.parse_btg(texto, ano=2026)
        self.assertEqual(len(resultado), 2)
        self.assertEqual(resultado[0]['tipo'], 'ENTRADA')
        self.assertEqual(resultado[0]['valor'], Decimal('0.01'))
        self.assertEqual(resultado[1]['tipo'], 'SAIDA')
        self.assertEqual(resultado[1]['valor'], Decimal('204.00'))
        # nunca captura a coluna de saldo (204,25 / 0,25) como valor
        self.assertNotIn(Decimal('204.25'), [r['valor'] for r in resultado])

    def test_parse_btg_real_ignora_realocacao_interna(self):
        texto = (
            '24/07/2026                       Crédito na Conta Corrente'
            '                                                       204,00                                     0,25\n'
            '24/07/2026                       Resgate Conta Remunerada'
            '                                                        -204,00                                    -203,75\n'
        )
        self.assertEqual(parsers.parse_btg(texto, ano=2026), [])

    def test_parse_btg_ignora_linha_saldo_abertura_fechamento(self):
        texto = (
            '27/07/2026                       Saldo de fechamento'
            '                                                                                                        0,25\n'
            '01/07/2026                       Saldo de abertura'
            '                                                                                                          204,21\n'
        )
        self.assertEqual(parsers.parse_btg(texto, ano=2026), [])

    def test_stubs_retornam_lista_vazia(self):
        for func in (parsers.parse_nubank, parsers.parse_inter, parsers.parse_caixa, parsers.parse_itau):
            self.assertEqual(func('qualquer texto', ano=2026), [])

    def test_get_parser_por_substring_case_insensitive(self):
        self.assertIs(parsers.get_parser('Conta c6 PJ'), parsers.parse_c6)
        self.assertIs(parsers.get_parser('BTG Investimentos'), parsers.parse_btg)
        self.assertIs(parsers.get_parser('nubank conta'), parsers.parse_nubank)

    def test_get_parser_sem_match_levanta_value_error(self):
        with self.assertRaises(ValueError):
            parsers.get_parser('Banco Desconhecido')

    def test_parse_valor_br(self):
        self.assertEqual(parsers._parse_valor_br('1.234,56'), Decimal('1234.56'))
        self.assertEqual(parsers._parse_valor_br('lixo'), Decimal('0'))

    def test_parse_valor_novo_helper(self):
        # _parse_valor (porte do SystemD) -- usado internamente pelos
        # parsers portados; retorna (Decimal, tipo), diferente de
        # _parse_valor_br (so Decimal).
        val, tipo = parsers._parse_valor('-R$ 10,00')
        self.assertEqual(val, Decimal('10.00'))
        self.assertEqual(tipo, 'SAIDA')
        val, tipo = parsers._parse_valor('204,00')
        self.assertEqual(val, Decimal('204.00'))
        self.assertEqual(tipo, 'ENTRADA')


class PdfSenhaTest(TestCase):
    """RN-D07 -- PDF protegido por senha sem o campo senha deve ser rejeitado."""

    def _criar_pdf_protegido(self, path, senha_usuario):
        import pikepdf
        pdf = pikepdf.new()
        pdf.add_blank_page(page_size=(200, 200))
        pdf.save(path, encryption=pikepdf.Encryption(owner='dono-teste', user=senha_usuario))

    def test_pdf_com_senha_sem_informar_senha_levanta_erro(self):
        path = '/tmp/uidcore_teste_protegido_1.pdf'
        self._criar_pdf_protegido(path, 'segredo123')
        try:
            with self.assertRaises(RuntimeError):
                parsers.extrair_texto_pdf(path, senha=None)
        finally:
            os.remove(path)

    def test_pdf_com_senha_correta_extrai_normalmente(self):
        path = '/tmp/uidcore_teste_protegido_2.pdf'
        self._criar_pdf_protegido(path, 'segredo123')
        try:
            texto = parsers.extrair_texto_pdf(path, senha='segredo123')
            self.assertIsInstance(texto, str)
        finally:
            os.remove(path)


# --- RF-D05 / RF-D06: matching + ambiguidade (financeiro/conciliacao_service.py) ---

class ExecutarMatchingTest(TestCase):
    def setUp(self):
        self.conta = _make_conta()

    def test_camada_1_concilia_por_data_valor_tipo(self):
        LivroCaixa.objects.create(
            conta=self.conta, tipo='ENTRADA', origem='MANUAL', descricao='Recebimento',
            valor=Decimal('150.00'), data=date(2026, 7, 5),
            saldo_anterior=Decimal('0'), saldo_atual=Decimal('150.00'),
        )
        transacoes_banco = [{
            'data': date(2026, 7, 5), 'descricao': 'PIX RECEBIDO',
            'valor': Decimal('150.00'), 'tipo': 'ENTRADA',
        }]
        itens, lancamentos_sistema = executar_matching(self.conta, transacoes_banco, date(2026, 7, 1))
        self.assertEqual(len(itens), 1)
        self.assertEqual(itens[0]['status'], 'CONCILIADO')

    def test_lancamento_sem_transacao_correspondente_fica_faltando_banco(self):
        LivroCaixa.objects.create(
            conta=self.conta, tipo='SAIDA', origem='MANUAL', descricao='Pagamento nao no extrato',
            valor=Decimal('80.00'), data=date(2026, 7, 8),
            saldo_anterior=Decimal('0'), saldo_atual=Decimal('-80.00'),
        )
        itens, _ = executar_matching(self.conta, [], date(2026, 7, 1))
        self.assertEqual(len(itens), 1)
        self.assertEqual(itens[0]['status'], 'FALTANDO_BANCO')

    def test_estornado_entra_no_matching_regime_de_caixa(self):
        LivroCaixa.objects.create(
            conta=self.conta, tipo='ENTRADA', origem='MANUAL', descricao='Lancamento estornado',
            valor=Decimal('100.00'), data=date(2026, 7, 5),
            saldo_anterior=Decimal('0'), saldo_atual=Decimal('100.00'), estornado=True,
        )
        transacoes_banco = [{
            'data': date(2026, 7, 5), 'descricao': 'PIX', 'valor': Decimal('100.00'), 'tipo': 'ENTRADA',
        }]
        itens, lancamentos_sistema = executar_matching(self.conta, transacoes_banco, date(2026, 7, 1))
        self.assertEqual(len(lancamentos_sistema), 1)
        self.assertEqual(itens[0]['status'], 'CONCILIADO')

    def test_par_lancamento_e_estorno_concilia_as_duas_pontas(self):
        original = LivroCaixa.objects.create(
            conta=self.conta, tipo='SAIDA', origem='MANUAL', descricao='Pagamento',
            valor=Decimal('70.00'), data=date(2026, 7, 5),
            saldo_anterior=Decimal('0'), saldo_atual=Decimal('-70.00'), estornado=True,
        )
        LivroCaixa.objects.create(
            conta=self.conta, tipo='ENTRADA', origem='MANUAL', descricao='Estorno',
            valor=Decimal('70.00'), data=date(2026, 7, 6), estorno_de=original,
            saldo_anterior=Decimal('-70.00'), saldo_atual=Decimal('0'),
        )
        transacoes_banco = [
            {'data': date(2026, 7, 5), 'descricao': 'PIX ENVIADO', 'valor': Decimal('70.00'), 'tipo': 'SAIDA'},
            {'data': date(2026, 7, 6), 'descricao': 'PIX DEVOLVIDO', 'valor': Decimal('70.00'), 'tipo': 'ENTRADA'},
        ]
        itens, _ = executar_matching(self.conta, transacoes_banco, date(2026, 7, 1))
        self.assertEqual([i['status'] for i in itens], ['CONCILIADO', 'CONCILIADO'])

    def test_btg_ignora_realocacao_da_conta_remunerada(self):
        # Manutencao #94: formato real do BTG nao tem coluna D/C -- e
        # "DD/MM/AAAA  DESCRICAO  VALOR  SALDO" (ver parsers.parse_btg).
        texto = (
            '05/07/2026                       Aplicação Conta Remunerada'
            '                                                        200,00                                      0,00\n'
            '05/07/2026                       Crédito na Conta Corrente'
            '                                                        200,00                                    200,00\n'
            '05/07/2026                       Resgate Conta Remunerada'
            '                                                        -204,00                                    -4,00\n'
            '05/07/2026                       Débito na Conta Corrente'
            '                                                        -204,00                                  -208,00\n'
            '05/07/2026                       PIX RECEBIDO CLIENTE'
            '                                                             200,00                                  -8,00\n'
        )
        resultado = parsers.parse_btg(texto, 2026)
        self.assertEqual([r['descricao'] for r in resultado], ['PIX RECEBIDO CLIENTE'])

    def test_livrocaixa_ja_conciliado_nao_e_reutilizado_rn_d01(self):
        lc = LivroCaixa.objects.create(
            conta=self.conta, tipo='ENTRADA', origem='MANUAL', descricao='Recebimento',
            valor=Decimal('150.00'), data=date(2026, 7, 5),
            saldo_anterior=Decimal('0'), saldo_atual=Decimal('150.00'),
        )
        conc_anterior = ConciliacaoExtrato.objects.create(
            conta=self.conta, arquivo_nome='extrato_antigo.pdf', periodo=date(2026, 7, 1),
            status='PROCESSADO', total_banco=Decimal('150.00'), total_sistema=Decimal('150.00'),
        )
        ItemConciliacao.objects.create(
            conciliacao=conc_anterior, data_banco=date(2026, 7, 5), descricao_banco='PIX',
            valor=Decimal('150.00'), tipo='ENTRADA', status='CONCILIADO', lancamento_lc=lc,
        )

        # Re-upload do mesmo extrato (usuario enviou o mesmo PDF de novo)
        transacoes_banco = [{
            'data': date(2026, 7, 5), 'descricao': 'PIX', 'valor': Decimal('150.00'), 'tipo': 'ENTRADA',
        }]
        itens, lancamentos_sistema = executar_matching(self.conta, transacoes_banco, date(2026, 7, 1))
        self.assertEqual(lancamentos_sistema, [])  # lc ja conciliado nao entra no pool de matching
        self.assertEqual(itens[0]['status'], 'FALTANDO_SISTEMA')


class AmbiguidadeAutoProcessarTest(TestCase):
    """RF-D06 -- ambiguidade NUNCA decide automaticamente (BUG 1 corrigido)."""

    def setUp(self):
        self.conta = _make_conta()
        self.categoria = Categoria.objects.create(nome='Servicos', tipo='ENTRADA')

    def _criar_item_pendente(self, data_banco, valor, tipo, descricao='PIX RECEBIDO CLIENTE'):
        conc = ConciliacaoExtrato.objects.create(
            conta=self.conta, arquivo_nome='extrato.pdf', periodo=date(2026, 7, 1),
            status='COM_DIVERGENCIAS', total_banco=valor, total_sistema=Decimal('0'), divergencias=1,
        )
        item_conc = ItemConciliacao.objects.create(
            conciliacao=conc, data_banco=data_banco, descricao_banco=descricao,
            valor=valor, tipo=tipo, status='FALTANDO_SISTEMA',
        )
        item_dict = {
            'data_banco': data_banco, 'descricao_banco': descricao, 'valor': valor, 'tipo': tipo,
        }
        return conc, item_conc, item_dict

    def test_duas_receitas_pendentes_mesmo_valor_e_janela_nao_assenta_nenhuma(self):
        """Cenario central do BUG 1: 2 Receitas PENDENTE com mesmo valor_liquido e
        vencimento dentro de +-3 dias do item do extrato -- nenhuma pode ser
        assentada automaticamente, e o item deve continuar FALTANDO_SISTEMA."""
        vencimento_base = date(2026, 7, 10)
        receita_a = Receita.objects.create(
            conta=self.conta, tipo='SERVICO', descricao='Receita A',
            categoria=self.categoria, valor_bruto=Decimal('500.00'),
            vencimento=vencimento_base, status='PENDENTE',
        )
        receita_b = Receita.objects.create(
            conta=self.conta, tipo='SERVICO', descricao='Receita B',
            categoria=self.categoria, valor_bruto=Decimal('500.00'),
            vencimento=vencimento_base + timedelta(days=2), status='PENDENTE',
        )

        conc, item_conc, item_dict = self._criar_item_pendente(
            vencimento_base, Decimal('500.00'), 'ENTRADA',
        )

        resultado = auto_processar([item_dict], self.conta, conc)

        receita_a.refresh_from_db()
        receita_b.refresh_from_db()
        item_conc.refresh_from_db()

        self.assertEqual(receita_a.status, 'PENDENTE', 'Receita A NAO deveria ter sido assentada automaticamente')
        self.assertEqual(receita_b.status, 'PENDENTE', 'Receita B NAO deveria ter sido assentada automaticamente')
        self.assertEqual(item_conc.status, 'FALTANDO_SISTEMA')
        self.assertFalse(item_conc.confirmado)
        self.assertEqual(LivroCaixa.objects.filter(conta=self.conta, origem='RECEITA').count(), 0)
        self.assertEqual(resultado['assentados'], 0)

    def test_duas_despesas_pendentes_mesmo_valor_e_janela_nao_assenta_nenhuma(self):
        vencimento_base = date(2026, 7, 12)
        despesa_a = Despesa.objects.create(
            conta=self.conta, tipo='VARIAVEL', descricao='Despesa A',
            valor_bruto=Decimal('220.00'), vencimento=vencimento_base, status='PENDENTE',
        )
        despesa_b = Despesa.objects.create(
            conta=self.conta, tipo='VARIAVEL', descricao='Despesa B',
            valor_bruto=Decimal('220.00'), vencimento=vencimento_base - timedelta(days=1), status='ATRASADO',
        )

        conc, item_conc, item_dict = self._criar_item_pendente(
            vencimento_base, Decimal('220.00'), 'SAIDA', descricao='PAGAMENTO FORNECEDOR',
        )

        auto_processar([item_dict], self.conta, conc)

        despesa_a.refresh_from_db()
        despesa_b.refresh_from_db()
        item_conc.refresh_from_db()

        self.assertEqual(despesa_a.status, 'PENDENTE')
        self.assertEqual(despesa_b.status, 'ATRASADO')
        self.assertEqual(item_conc.status, 'FALTANDO_SISTEMA')
        self.assertEqual(LivroCaixa.objects.filter(conta=self.conta, origem='DESPESA').count(), 0)

    def test_uma_unica_receita_candidata_e_assentada_automaticamente(self):
        vencimento = date(2026, 7, 10)
        receita = Receita.objects.create(
            conta=self.conta, tipo='SERVICO', descricao='Receita Unica',
            categoria=self.categoria, valor_bruto=Decimal('300.00'),
            vencimento=vencimento, status='PENDENTE',
        )
        conc, item_conc, item_dict = self._criar_item_pendente(vencimento, Decimal('300.00'), 'ENTRADA')

        resultado = auto_processar([item_dict], self.conta, conc)

        receita.refresh_from_db()
        item_conc.refresh_from_db()
        self.assertEqual(receita.status, 'RECEBIDO')
        self.assertEqual(item_conc.status, 'CONCILIADO')
        self.assertTrue(item_conc.confirmado)
        self.assertIsNotNone(item_conc.lancamento_lc)
        self.assertEqual(resultado['assentados'], 1)

    def test_dois_padroes_ativos_ambiguos_nao_cria_nada(self):
        PadraoSeguroConciliacao.objects.create(
            descricao_padrao='RENDIMENTO', tipo='ENTRADA', natureza='RECEITA_FINANCEIRA',
        )
        PadraoSeguroConciliacao.objects.create(
            descricao_padrao='RENDIMENTO CDB', tipo='ENTRADA', natureza='APORTE',
        )
        conc, item_conc, item_dict = self._criar_item_pendente(
            date(2026, 7, 15), Decimal('42.10'), 'ENTRADA', descricao='RENDIMENTO CDB JULHO',
        )

        resultado = auto_processar([item_dict], self.conta, conc)

        item_conc.refresh_from_db()
        self.assertEqual(item_conc.status, 'FALTANDO_SISTEMA')
        self.assertFalse(item_conc.confirmado)
        self.assertEqual(Receita.objects.filter(conta=self.conta).count(), 0)
        self.assertEqual(Aporte.objects.filter(conta=self.conta).count(), 0)
        self.assertEqual(resultado['criados_padrao'], 0)

    def test_padrao_unico_cria_aporte_rn_d06(self):
        PadraoSeguroConciliacao.objects.create(
            descricao_padrao='APORTE SOCIO', tipo='ENTRADA', natureza='APORTE',
        )
        conc, item_conc, item_dict = self._criar_item_pendente(
            date(2026, 7, 20), Decimal('1000.00'), 'ENTRADA', descricao='APORTE SOCIO LUIZ',
        )

        resultado = auto_processar([item_dict], self.conta, conc)

        self.assertEqual(resultado['criados_padrao'], 1)
        aporte = Aporte.objects.get(conta=self.conta)
        self.assertEqual(aporte.valor, Decimal('1000.00'))
        item_conc.refresh_from_db()
        self.assertTrue(item_conc.confirmado)

    def test_padrao_receita_financeira_entra_no_dre_rn_d06(self):
        PadraoSeguroConciliacao.objects.create(
            descricao_padrao='JUROS APLICACAO', tipo='ENTRADA', natureza='RECEITA_FINANCEIRA',
        )
        conc, item_conc, item_dict = self._criar_item_pendente(
            date(2026, 7, 22), Decimal('15.30'), 'ENTRADA', descricao='JUROS APLICACAO CDB',
        )

        auto_processar([item_dict], self.conta, conc)

        receita = Receita.objects.get(conta=self.conta)
        self.assertEqual(receita.tipo, 'RECEITA_FINANCEIRA')
        self.assertEqual(receita.status, 'RECEBIDO')

    def test_sem_padrao_e_sem_pendente_fica_aguardando_revisao(self):
        conc, item_conc, item_dict = self._criar_item_pendente(
            date(2026, 7, 25), Decimal('99.99'), 'SAIDA', descricao='COMPRA DESCONHECIDA',
        )

        resultado = auto_processar([item_dict], self.conta, conc)

        item_conc.refresh_from_db()
        self.assertEqual(item_conc.status, 'FALTANDO_SISTEMA')
        self.assertEqual(resultado['aguardando_revisao'], 1)
        self.assertEqual(resultado['assentados'], 0)
        self.assertEqual(resultado['criados_padrao'], 0)


class CriarConciliacaoTest(TestCase):
    def setUp(self):
        self.conta = _make_conta()

    def test_periodo_e_primeiro_dia_do_mes_rn_d04(self):
        conc = criar_conciliacao(
            conta=self.conta, transacoes_banco=[], periodo=date(2026, 7, 1),
            arquivo_nome='extrato_julho.pdf',
        )
        self.assertEqual(conc.periodo, date(2026, 7, 1))

    def test_arquivo_nome_armazena_apenas_nome_rn_d03(self):
        conc = criar_conciliacao(
            conta=self.conta, transacoes_banco=[], periodo=date(2026, 7, 1),
            arquivo_nome='extrato_julho.pdf',
        )
        self.assertEqual(conc.arquivo_nome, 'extrato_julho.pdf')
        self.assertNotIn('/', conc.arquivo_nome)

    def test_sem_transacoes_e_sem_pendencias_status_processado_rn_d05(self):
        conc = criar_conciliacao(
            conta=self.conta, transacoes_banco=[], periodo=date(2026, 7, 1),
            arquivo_nome='extrato.pdf',
        )
        self.assertEqual(conc.status, 'PROCESSADO')
        self.assertEqual(conc.divergencias, 0)

    def test_com_pendencia_status_com_divergencias_rn_d05(self):
        conc = criar_conciliacao(
            conta=self.conta,
            transacoes_banco=[{
                'data': date(2026, 7, 5), 'descricao': 'PIX nao reconhecido',
                'valor': Decimal('80.00'), 'tipo': 'ENTRADA',
            }],
            periodo=date(2026, 7, 1), arquivo_nome='extrato.pdf',
        )
        self.assertEqual(conc.status, 'COM_DIVERGENCIAS')
        self.assertEqual(conc.divergencias, 1)

    def test_transaction_atomic_persiste_conc_e_itens_juntos_rf_d07(self):
        conc = criar_conciliacao(
            conta=self.conta,
            transacoes_banco=[{
                'data': date(2026, 7, 5), 'descricao': 'PIX', 'valor': Decimal('10.00'), 'tipo': 'ENTRADA',
            }],
            periodo=date(2026, 7, 1), arquivo_nome='extrato.pdf',
        )
        self.assertEqual(ConciliacaoExtrato.objects.filter(pk=conc.pk).count(), 1)
        self.assertEqual(ItemConciliacao.objects.filter(conciliacao=conc).count(), 1)


# --- RF-H06 a RF-H09: processar_extrato (Manutencao #94) -------------------

class ProcessarExtratoTest(TestCase):
    def setUp(self):
        self.conta_corrente = _make_conta(nome='Conta C6 PJ')
        self.conta_cartao = Conta.objects.create(
            nome='Cartao C6 PJ', tipo='CARTEIRA', saldo_inicial=Decimal('0'))

    def test_leitura_vazia_banco_corrente_levanta_valueerror(self):
        # RF-H09: texto que nao casa nenhuma linha do parser C6 -- antes
        # criava ConciliacaoExtrato vazia em silencio.
        with self.assertRaises(ValueError):
            processar_extrato(
                conta=self.conta_corrente, texto='texto sem nenhuma transação reconhecível',
                periodo=date(2026, 8, 1), arquivo_nome='extrato.pdf',
            )
        self.assertEqual(ConciliacaoExtrato.objects.count(), 0)

    def test_leitura_vazia_fatura_cartao_levanta_valueerror(self):
        with self.assertRaises(ValueError):
            processar_extrato(
                conta=self.conta_cartao, texto='PDF sem a seção de transações',
                periodo=date(2026, 9, 1), arquivo_nome='fatura.pdf',
            )
        self.assertEqual(ConciliacaoExtrato.objects.count(), 0)

    def test_cartao_usa_parse_c6_fatura_e_janela_pelas_proprias_datas(self):
        texto = (
            'Transações do cartão principal\n'
            '      20 ago   ANTHROPIC* CLAUDE SUB SA   IOF Transações Exterior   4,04\n'
            '      20 ago   ANTHROPIC* CLAUDE SUB SA   USD 21,22 | Cotação USD: R$5,44   115,49\n'
        )
        # Lancamento no LivroCaixa em 20/08 (dentro da janela +-1 dia das
        # transacoes, mesmo que o periodo informado seja 09/2026 -- a
        # fatura com vencimento em setembro cobre compra de agosto).
        LivroCaixa.objects.create(
            conta=self.conta_cartao, tipo='SAIDA', origem='MANUAL', descricao='Anthropic IOF',
            valor=Decimal('4.04'), data=date(2026, 8, 20),
            saldo_anterior=Decimal('0'), saldo_atual=Decimal('-4.04'),
        )
        conc = processar_extrato(
            conta=self.conta_cartao, texto=texto,
            periodo=date(2026, 9, 1), arquivo_nome='fatura_09.pdf',
        )
        item_conciliado = conc.itens.get(valor=Decimal('4.04'))
        self.assertEqual(item_conciliado.status, 'CONCILIADO')

    def test_banco_corrente_filtra_por_mes_do_periodo(self):
        texto = (
            '03/08                  03/08                   Entrada PIX        '
            'Pix recebido                                                        R$ 15,00\n'
        )
        conc = processar_extrato(
            conta=self.conta_corrente, texto=texto,
            periodo=date(2026, 8, 1), arquivo_nome='extrato_08.pdf',
        )
        self.assertEqual(conc.itens.count(), 1)

    def test_banco_desconhecido_propaga_value_error_do_get_parser(self):
        conta_nubank = Conta.objects.create(
            nome='Conta Banco Nao Suportado XYZ', tipo='CORRENTE')
        with self.assertRaises(ValueError):
            processar_extrato(
                conta=conta_nubank, texto='qualquer texto',
                periodo=date(2026, 8, 1), arquivo_nome='extrato.pdf',
            )


# --- RF-D08 a RF-D11: endpoints (financeiro/views.py) ---------------------

class ConciliacaoListagemAPITest(APITestCase):
    def setUp(self):
        self.user = _make_user()
        self.client.force_authenticate(self.user)
        self.conta = _make_conta()
        self.conc = criar_conciliacao(
            conta=self.conta,
            transacoes_banco=[{
                'data': date(2026, 7, 5), 'descricao': 'PIX nao reconhecido',
                'valor': Decimal('80.00'), 'tipo': 'ENTRADA',
            }],
            periodo=date(2026, 7, 1), arquivo_nome='extrato.pdf',
        )

    def test_listar_conciliacoes_rf_d08(self):
        resp = self.client.get('/api/v1/financeiro/conciliacoes/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(resp.data['results']), 1)
        self.assertIn('conta_nome', resp.data['results'][0])

    def test_listar_itens_da_conciliacao_rf_d09(self):
        url = f'/api/v1/financeiro/conciliacoes/{self.conc.id}/itens/'
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data), 1)

    def test_confirmar_item_atualiza_divergencias_rf_d10(self):
        item = self.conc.itens.first()
        url = f'/api/v1/financeiro/conciliacoes/{self.conc.id}/confirmar-item/'
        resp = self.client.post(url, {'item_id': item.id}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['divergencias_restantes'], 0)
        self.conc.refresh_from_db()
        self.assertEqual(self.conc.status, 'PROCESSADO')

    def test_confirmar_item_sem_item_id_400(self):
        url = f'/api/v1/financeiro/conciliacoes/{self.conc.id}/confirmar-item/'
        resp = self.client.post(url, {}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_listar_conciliacoes_sem_autenticacao_401(self):
        self.client.force_authenticate(user=None)
        resp = self.client.get('/api/v1/financeiro/conciliacoes/')
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)


class PadraoSeguroConciliacaoAPITest(APITestCase):
    def setUp(self):
        self.user = _make_user()
        self.client.force_authenticate(self.user)

    def test_crud_padroes_rf_d11(self):
        url = '/api/v1/financeiro/padroes-conciliacao/'
        resp = self.client.post(url, {
            'descricao_padrao': 'JUROS APLICACAO', 'tipo': 'ENTRADA', 'natureza': 'RECEITA_FINANCEIRA',
        }, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        padrao_id = resp.data['id']

        resp = self.client.get(url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data['results']), 1)

        resp = self.client.delete(f'{url}{padrao_id}/')
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)

        # Manutencao 62: manager padrao (objects) filtra deleted_at — usar
        # all_objects pra confirmar soft delete (registro continua no banco).
        padrao = PadraoSeguroConciliacao.all_objects.get(pk=padrao_id)
        self.assertFalse(padrao.is_active)  # soft delete via is_active (herda BaseModel)
        self.assertIsNotNone(padrao.deleted_at)

        # Apos "destroy" o padrao nao aparece mais na listagem (queryset filtra is_active=True)
        resp = self.client.get(url)
        self.assertEqual(len(resp.data['results']), 0)


# --- RF-D01: endpoint de upload (financeiro/views.py) ---------------------

@override_settings(MEDIA_ROOT=_MEDIA_ROOT_TESTE)
class ConciliacaoUploadAPITest(APITestCase):
    def setUp(self):
        self.user = _make_user()
        self.client.force_authenticate(self.user)
        self.conta = _make_conta(nome='Conta C6 PJ')

    @patch('financeiro.conciliacao_service.get_parser')
    @patch('financeiro.views.extrair_texto_pdf')
    def test_upload_cria_conciliacao_rf_d01(self, mock_extrair, mock_get_parser):
        mock_extrair.return_value = 'texto fake'
        mock_get_parser.return_value = lambda texto, ano: [
            {'data': date(2026, 7, 5), 'descricao': 'PIX TESTE', 'valor': Decimal('50.00'), 'tipo': 'ENTRADA'},
        ]
        arquivo = SimpleUploadedFile('extrato_2026-07.pdf', b'%PDF-1.4 fake', content_type='application/pdf')
        resp = self.client.post('/api/v1/financeiro/conciliacoes/upload/', {
            'arquivo': arquivo, 'conta_id': self.conta.id, 'periodo': '2026-07', 'auto': 'false',
        }, format='multipart')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data['arquivo_nome'], 'extrato_2026-07.pdf')
        conc = ConciliacaoExtrato.objects.get(pk=resp.data['id'])
        self.assertEqual(conc.itens.count(), 1)

    @patch('financeiro.conciliacao_service.get_parser')
    @patch('financeiro.views.extrair_texto_pdf')
    def test_upload_auto_flag_dispara_auto_processar_bug2_corrigido(self, mock_extrair, mock_get_parser):
        """BUG 2 corrigido: o parametro `auto` do endpoint upload/ era morto (a Camada
        2/3 nunca era chamada). Agora precisa efetivamente criar o lancamento via
        PadraoSeguroConciliacao quando auto=true."""
        PadraoSeguroConciliacao.objects.create(
            descricao_padrao='APORTE SOCIO', tipo='ENTRADA', natureza='APORTE',
        )
        mock_extrair.return_value = 'texto fake'
        mock_get_parser.return_value = lambda texto, ano: [
            {'data': date(2026, 7, 8), 'descricao': 'APORTE SOCIO LUIZ', 'valor': Decimal('900.00'), 'tipo': 'ENTRADA'},
        ]
        arquivo = SimpleUploadedFile('extrato_2026-07.pdf', b'%PDF-1.4 fake', content_type='application/pdf')
        resp = self.client.post('/api/v1/financeiro/conciliacoes/upload/', {
            'arquivo': arquivo, 'conta_id': self.conta.id, 'periodo': '2026-07', 'auto': 'true',
        }, format='multipart')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Aporte.objects.filter(conta=self.conta).count(), 1)
        conc = ConciliacaoExtrato.objects.get(pk=resp.data['id'])
        item = conc.itens.first()
        self.assertTrue(item.confirmado)

    @patch('financeiro.conciliacao_service.get_parser')
    @patch('financeiro.views.extrair_texto_pdf')
    def test_upload_sem_auto_flag_nao_processa_camada_2_3(self, mock_extrair, mock_get_parser):
        PadraoSeguroConciliacao.objects.create(
            descricao_padrao='APORTE SOCIO', tipo='ENTRADA', natureza='APORTE',
        )
        mock_extrair.return_value = 'texto fake'
        mock_get_parser.return_value = lambda texto, ano: [
            {'data': date(2026, 7, 8), 'descricao': 'APORTE SOCIO LUIZ', 'valor': Decimal('900.00'), 'tipo': 'ENTRADA'},
        ]
        arquivo = SimpleUploadedFile('extrato_2026-07.pdf', b'%PDF-1.4 fake', content_type='application/pdf')
        resp = self.client.post('/api/v1/financeiro/conciliacoes/upload/', {
            'arquivo': arquivo, 'conta_id': self.conta.id, 'periodo': '2026-07',
        }, format='multipart')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Aporte.objects.filter(conta=self.conta).count(), 0)

    def test_upload_conta_inexistente_404(self):
        arquivo = SimpleUploadedFile('extrato.pdf', b'%PDF-1.4 fake', content_type='application/pdf')
        resp = self.client.post('/api/v1/financeiro/conciliacoes/upload/', {
            'arquivo': arquivo, 'conta_id': 999999, 'periodo': '2026-07',
        }, format='multipart')
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_upload_periodo_invalido_400(self):
        arquivo = SimpleUploadedFile('extrato.pdf', b'%PDF-1.4 fake', content_type='application/pdf')
        resp = self.client.post('/api/v1/financeiro/conciliacoes/upload/', {
            'arquivo': arquivo, 'conta_id': self.conta.id, 'periodo': 'invalido',
        }, format='multipart')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_upload_campos_obrigatorios_400(self):
        resp = self.client.post('/api/v1/financeiro/conciliacoes/upload/', {}, format='multipart')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    @patch('financeiro.conciliacao_service.get_parser')
    @patch('financeiro.views.extrair_texto_pdf')
    def test_upload_leitura_vazia_retorna_400(self, mock_extrair, mock_get_parser):
        # RF-H09 via API: parser retorna [] -> 400, nao 201 com conciliacao vazia.
        mock_extrair.return_value = 'texto sem nenhuma transacao'
        mock_get_parser.return_value = lambda texto, ano: []
        arquivo = SimpleUploadedFile('extrato_vazio.pdf', b'%PDF-1.4 fake', content_type='application/pdf')
        resp = self.client.post('/api/v1/financeiro/conciliacoes/upload/', {
            'arquivo': arquivo, 'conta_id': self.conta.id, 'periodo': '2026-07',
        }, format='multipart')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('erro', resp.data)
        self.assertEqual(ConciliacaoExtrato.objects.count(), 0)


# --- Fase D (Manutenção #11): dashboard com despesas/receitas por mes -----

class DashboardFinanceiroPorMesTest(APITestCase):
    """Fase D: verifica que dashboard retorna despesas_pagas_por_mes e
    receitas_recebidas_por_mes com a estrutura correta."""

    def setUp(self):
        from datetime import date
        self.user = _make_user(email='dash@teste.com')
        self.client.force_authenticate(self.user)
        self.conta = _make_conta(nome='Conta Dashboard Teste')
        self.categoria = Categoria.objects.create(nome='Servico', tipo='ENTRADA')

        hoje = date.today()

        # Criar despesa paga no mes atual
        Despesa.objects.create(
            conta=self.conta, tipo='FIXA', descricao='Aluguel Dash',
            valor_bruto=Decimal('1000.00'), pagamento=hoje, status='PAGO',
        )
        # Criar receita recebida no mes atual
        Receita.objects.create(
            conta=self.conta, tipo='SERVICO', descricao='Receita Dash',
            categoria=self.categoria,
            valor_bruto=Decimal('2000.00'), recebimento=hoje, status='RECEBIDO',
        )

    def test_dashboard_inclui_campos_novos(self):
        resp = self.client.get('/api/v1/financeiro/dashboard/')
        self.assertEqual(resp.status_code, 200)
        self.assertIn('despesas_pagas_por_mes', resp.data)
        self.assertIn('receitas_recebidas_por_mes', resp.data)

    def test_despesas_pagas_por_mes_estrutura(self):
        resp = self.client.get('/api/v1/financeiro/dashboard/')
        desp_list = resp.data['despesas_pagas_por_mes']
        self.assertIsInstance(desp_list, list)
        self.assertGreaterEqual(len(desp_list), 1)
        primeiro = desp_list[-1]  # mes mais recente deve estar no final
        self.assertIn('mes', primeiro)
        self.assertIn('label', primeiro)
        self.assertIn('total', primeiro)
        self.assertIn('itens', primeiro)

    def test_receitas_recebidas_por_mes_estrutura(self):
        resp = self.client.get('/api/v1/financeiro/dashboard/')
        rec_list = resp.data['receitas_recebidas_por_mes']
        self.assertIsInstance(rec_list, list)
        self.assertGreaterEqual(len(rec_list), 1)
        primeiro = rec_list[-1]
        self.assertIn('mes', primeiro)
        self.assertIn('label', primeiro)
        self.assertIn('total', primeiro)
        self.assertIn('itens', primeiro)

    def test_itens_tem_campos_corretos(self):
        resp = self.client.get('/api/v1/financeiro/dashboard/')
        desp_list = resp.data['despesas_pagas_por_mes']
        if desp_list:
            item = desp_list[-1]['itens'][0]
            self.assertIn('id', item)
            self.assertIn('descricao', item)
            self.assertIn('valor', item)
            self.assertIn('data', item)

    def test_despesa_pendente_nao_aparece(self):
        from datetime import date
        Despesa.objects.create(
            conta=self.conta, tipo='FIXA', descricao='Pendente NAO Aparece',
            valor_bruto=Decimal('500.00'), status='PENDENTE',
        )
        resp = self.client.get('/api/v1/financeiro/dashboard/')
        todas_descricoes = []
        for mes in resp.data['despesas_pagas_por_mes']:
            todas_descricoes.extend([i['descricao'] for i in mes['itens']])
        self.assertNotIn('Pendente NAO Aparece', todas_descricoes)

    def test_sem_autenticacao_401(self):
        self.client.force_authenticate(user=None)
        resp = self.client.get('/api/v1/financeiro/dashboard/')
        self.assertEqual(resp.status_code, 401)


# --- Manutencao #57 — despesas_por_categoria no dashboard (grafico pizza) ---

class DashboardDespesasPorCategoriaTest(APITestCase):
    """CA-01 a CA-08 da Especificacao_Hotfix.md (Manutencao #57)."""

    def setUp(self):
        self.user = _make_user(email='dashcat@teste.com')
        self.client.force_authenticate(self.user)
        self.conta = _make_conta(nome='Conta Categoria Teste')
        self.cat_aluguel = Categoria.objects.create(nome='Aluguel', tipo='SAIDA')
        self.cat_ferramentas = Categoria.objects.create(nome='Ferramentas', tipo='SAIDA')
        self.hoje = date.today()

    def test_ca01_chave_presente_como_lista(self):
        resp = self.client.get('/api/v1/financeiro/dashboard/')
        self.assertEqual(resp.status_code, 200)
        self.assertIn('despesas_por_categoria', resp.data)
        self.assertIsInstance(resp.data['despesas_por_categoria'], list)

    def test_ca02_chaves_exatas_por_item(self):
        Despesa.objects.create(
            conta=self.conta, tipo='FIXA', descricao='Aluguel Loja',
            categoria=self.cat_aluguel,
            valor_bruto=Decimal('1000.00'), pagamento=self.hoje, status='PAGO',
        )
        resp = self.client.get('/api/v1/financeiro/dashboard/')
        itens = resp.data['despesas_por_categoria']
        self.assertGreaterEqual(len(itens), 1)
        for item in itens:
            self.assertEqual(
                set(item.keys()), {'categoria_id', 'nome', 'total', 'percentual'},
            )

    def test_ca03_soma_total_bate_com_despesas_pagas_do_mes(self):
        Despesa.objects.create(
            conta=self.conta, tipo='FIXA', descricao='Aluguel Loja',
            categoria=self.cat_aluguel,
            valor_bruto=Decimal('1000.00'), pagamento=self.hoje, status='PAGO',
        )
        Despesa.objects.create(
            conta=self.conta, tipo='VARIAVEL', descricao='Ferramenta Nova',
            categoria=self.cat_ferramentas,
            valor_bruto=Decimal('300.00'), pagamento=self.hoje, status='PAGO',
        )
        resp = self.client.get('/api/v1/financeiro/dashboard/')
        soma_categorias = sum(
            Decimal(str(item['total'])) for item in resp.data['despesas_por_categoria']
        )
        soma_esperada = Despesa.objects.filter(
            is_active=True, status='PAGO', estornado=False,
            pagamento__year=self.hoje.year, pagamento__month=self.hoje.month,
        ).aggregate(v=Sum('valor_liquido'))['v'] or Decimal('0')
        self.assertEqual(soma_categorias, soma_esperada)
        self.assertEqual(soma_categorias, Decimal('1300.00'))

    def test_ca04_percentuais_fecham_em_100(self):
        Despesa.objects.create(
            conta=self.conta, tipo='FIXA', descricao='Aluguel Loja',
            categoria=self.cat_aluguel,
            valor_bruto=Decimal('700.00'), pagamento=self.hoje, status='PAGO',
        )
        Despesa.objects.create(
            conta=self.conta, tipo='VARIAVEL', descricao='Ferramenta Nova',
            categoria=self.cat_ferramentas,
            valor_bruto=Decimal('300.00'), pagamento=self.hoje, status='PAGO',
        )
        resp = self.client.get('/api/v1/financeiro/dashboard/')
        soma_percentual = sum(item['percentual'] for item in resp.data['despesas_por_categoria'])
        self.assertAlmostEqual(soma_percentual, 100.0, delta=0.1)

    def test_ca05_despesa_sem_categoria_vira_sem_categoria(self):
        Despesa.objects.create(
            conta=self.conta, tipo='FIXA', descricao='Sem Categoria Despesa',
            categoria=None,
            valor_bruto=Decimal('150.00'), pagamento=self.hoje, status='PAGO',
        )
        resp = self.client.get('/api/v1/financeiro/dashboard/')
        itens = resp.data['despesas_por_categoria']
        sem_cat = [i for i in itens if i['categoria_id'] is None]
        self.assertEqual(len(sem_cat), 1)
        self.assertEqual(sem_cat[0]['nome'], 'Sem categoria')

    def test_ca06_despesa_estornada_nao_entra(self):
        Despesa.objects.create(
            conta=self.conta, tipo='FIXA', descricao='Estornada',
            categoria=self.cat_aluguel,
            valor_bruto=Decimal('999.00'), pagamento=self.hoje, status='PAGO',
            estornado=True,
        )
        resp = self.client.get('/api/v1/financeiro/dashboard/')
        todos_nomes = [i['nome'] for i in resp.data['despesas_por_categoria']]
        total_geral = sum(Decimal(str(i['total'])) for i in resp.data['despesas_por_categoria'])
        self.assertEqual(total_geral, Decimal('0'))
        self.assertEqual(todos_nomes, [])

    def test_ca07_despesa_pendente_nao_entra(self):
        Despesa.objects.create(
            conta=self.conta, tipo='FIXA', descricao='Pendente',
            categoria=self.cat_aluguel,
            valor_bruto=Decimal('500.00'), status='PENDENTE',
        )
        resp = self.client.get('/api/v1/financeiro/dashboard/')
        self.assertEqual(resp.data['despesas_por_categoria'], [])

    def test_ca08_sem_despesas_retorna_lista_vazia(self):
        resp = self.client.get('/api/v1/financeiro/dashboard/')
        self.assertEqual(resp.data['despesas_por_categoria'], [])

    def test_sem_autenticacao_401(self):
        self.client.force_authenticate(user=None)
        resp = self.client.get('/api/v1/financeiro/dashboard/')
        self.assertEqual(resp.status_code, 401)


# --- Manutencao #13 — BUGs contabeis CARTEIRA ---------------------------------

class SaldoTotalContasCarteiraBugTest(TestCase):
    """CA-01, CA-02, CA-05 — _saldo_total_contas() e _divida_cartao_credito()."""

    def setUp(self):
        # Conta bancaria: R$5.000 disponivel
        self.banco = Conta.objects.create(
            nome='Banco Teste',
            tipo='CORRENTE',
            saldo_inicial=Decimal('5000.00'),
        )
        # Conta cartao de credito: saldo_inicial zero, fatura de R$1.500
        self.cartao = Conta.objects.create(
            nome='Cartao Teste',
            tipo='CARTEIRA',
            saldo_inicial=Decimal('0'),
        )
        # Compra no cartao — saida de R$1.500 (fatura em aberto)
        LivroCaixa.objects.create(
            conta=self.cartao,
            tipo='SAIDA',
            origem='MANUAL',
            valor=Decimal('1500.00'),
            descricao='Compra no cartao',
            data=date.today(),
            saldo_anterior=Decimal('0'),
            saldo_atual=Decimal('-1500.00'),
            estornado=False,
        )

    def test_ca01_saldo_total_exclui_carteira(self):
        """CA-01: _saldo_total_contas() deve retornar apenas saldo do banco (R$5.000)."""
        from .relatorios import _saldo_total_contas
        saldo = _saldo_total_contas()
        self.assertEqual(saldo, Decimal('5000.00'))

    def test_ca02_divida_cartao_retorna_valor_absoluto(self):
        """CA-02: _divida_cartao_credito() deve retornar R$1.500 (modulo da divida)."""
        from .relatorios import _divida_cartao_credito
        divida = _divida_cartao_credito()
        self.assertEqual(divida, Decimal('1500.00'))

    def test_ca02_cartao_quitado_retorna_zero(self):
        """CA-02: quando cartao tem saldo zero, divida deve ser Decimal('0')."""
        from .relatorios import _divida_cartao_credito
        # Quitar a fatura: entrada de R$1.500 no cartao
        LivroCaixa.objects.create(
            conta=self.cartao,
            tipo='ENTRADA',
            origem='MANUAL',
            valor=Decimal('1500.00'),
            descricao='Pagamento fatura',
            data=date.today(),
            saldo_anterior=Decimal('-1500.00'),
            saldo_atual=Decimal('0'),
            estornado=False,
        )
        divida = _divida_cartao_credito()
        self.assertEqual(divida, Decimal('0'))

    def test_ca02_sem_carteira_retorna_zero(self):
        """CA-02: sem nenhuma conta CARTEIRA ativa, divida deve ser Decimal('0')."""
        from .relatorios import _divida_cartao_credito
        self.cartao.is_active = False
        self.cartao.save()
        divida = _divida_cartao_credito()
        self.assertEqual(divida, Decimal('0'))

    def test_ca05_indicadores_saldo_total_sem_carteira(self):
        """CA-05: calcular_indicadores_cfo() retorna saldo_total sem conta CARTEIRA."""
        from .relatorios import calcular_indicadores_cfo
        indicadores = calcular_indicadores_cfo()
        self.assertEqual(indicadores['saldo_total'], Decimal('5000.00'))


class BalancoCarteiraBugTest(TestCase):
    """CA-03, CA-04 — calcular_balanco() com cartao_credito_a_pagar."""

    def setUp(self):
        self.banco = Conta.objects.create(
            nome='Banco Balanco',
            tipo='CORRENTE',
            saldo_inicial=Decimal('5000.00'),
        )
        self.cartao = Conta.objects.create(
            nome='Cartao Balanco',
            tipo='CARTEIRA',
            saldo_inicial=Decimal('0'),
        )
        LivroCaixa.objects.create(
            conta=self.cartao,
            tipo='SAIDA',
            origem='MANUAL',
            valor=Decimal('1500.00'),
            descricao='Fatura cartao',
            data=date.today(),
            saldo_anterior=Decimal('0'),
            saldo_atual=Decimal('-1500.00'),
            estornado=False,
        )

    def test_ca03_cartao_credito_a_pagar_no_passivo(self):
        """CA-03: calcular_balanco() inclui cartao_credito_a_pagar = R$1.500 no passivo circulante."""
        from .relatorios import calcular_balanco
        balanco = calcular_balanco()
        self.assertEqual(
            balanco['passivo']['circulante']['cartao_credito_a_pagar'],
            Decimal('1500.00'),
        )
        self.assertGreaterEqual(
            balanco['passivo']['circulante']['total'],
            Decimal('1500.00'),
        )
        self.assertEqual(
            balanco['ativo']['circulante']['caixa_equivalentes'],
            Decimal('5000.00'),
        )

    def test_ca04_cartao_zerado_chave_existe_com_zero(self):
        """CA-04: chave cartao_credito_a_pagar sempre presente, mesmo com valor zero."""
        from .relatorios import calcular_balanco
        # Sem nenhuma conta CARTEIRA ativa
        self.cartao.is_active = False
        self.cartao.save()
        balanco = calcular_balanco()
        self.assertIn('cartao_credito_a_pagar', balanco['passivo']['circulante'])
        self.assertEqual(
            balanco['passivo']['circulante']['cartao_credito_a_pagar'],
            Decimal('0'),
        )

    def test_ca04_sem_conta_carteira_chave_existe(self):
        """CA-04: mesmo sem nenhuma conta CARTEIRA criada, chave deve existir com zero."""
        from .relatorios import calcular_balanco
        LivroCaixa.objects.filter(conta__tipo='CARTEIRA').delete()
        Conta.objects.filter(tipo='CARTEIRA').delete()
        balanco = calcular_balanco()
        self.assertIn('cartao_credito_a_pagar', balanco['passivo']['circulante'])
        self.assertEqual(
            balanco['passivo']['circulante']['cartao_credito_a_pagar'],
            Decimal('0'),
        )


class DashboardSaldoInlineRemovidoTest(TestCase):
    """CA-06: verificar que bloco inline de saldo foi removido de dashboard_financeiro()."""

    def test_ca06_sem_bloco_saldo_inline_em_views(self):
        """CA-06: views.py nao deve conter bloco de calculo manual de saldo."""
        import inspect
        from financeiro import views
        source = inspect.getsource(views.dashboard_financeiro)
        # O bloco removido iniciava com esta string especifica
        self.assertNotIn(
            "Conta.objects.filter(is_active=True).aggregate",
            source,
            "Bloco inline de saldo ainda presente em dashboard_financeiro()",
        )


class BalancoReferenciaMesFuturoTest(TestCase):
    """
    Manutencao #14 — Regime de competencia temporal no Balanco Patrimonial.

    calcular_balanco(data_ref) so deve reconhecer Despesas/Receitas cujo
    referencia_mes <= mes_ref. Compromisso contratual futuro (ex.: parcela
    de dezembro cadastrada hoje) nao e divida/direito do mes corrente —
    regime de competencia de verdade so reconhece a obrigacao no mes em que
    o servico e prestado/consumido.

    Sem esse corte, uma despesa recorrente cadastrada hoje com parcelas ate
    dezembro infla artificialmente o Passivo Circulante e os lucros_acumulados
    negativos — pode assustar o cliente com Runway/patrimonio liquido piores
    do que a realidade.

    calcular_fluxo_projetado() NAO e afetado por esta correcao — usa
    vencimento dentro de janelas de dias (0-30/31-60/61-90), pergunta
    diferente (quando o caixa sai/entra, nao quando a obrigacao foi incorrida).
    """

    def setUp(self):
        self.conta = Conta.objects.create(
            nome='Conta Teste Manutencao14',
            tipo='CORRENTE',
            saldo_inicial=Decimal('0'),
        )
        hoje = date.today()
        self.mes_atual = date(hoje.year, hoje.month, 1)
        # 3 meses no futuro — garante que nunca confunde com o mes corrente
        mes_futuro_month = hoje.month + 3
        mes_futuro_year = hoje.year
        if mes_futuro_month > 12:
            mes_futuro_month -= 12
            mes_futuro_year += 1
        self.mes_futuro = date(mes_futuro_year, mes_futuro_month, 1)

    def test_ca_m14_01_despesa_futura_nao_aparece_em_contas_a_pagar(self):
        """
        CA-M14-01: Despesa PENDENTE com referencia_mes 3 meses no futuro
        NAO deve aparecer em contas_a_pagar do balanco do mes atual.
        """
        from .relatorios import calcular_balanco
        Despesa.objects.create(
            descricao='Aluguel Dezembro (cadastrado em agosto)',
            tipo='FIXA',
            valor_bruto=Decimal('3000.00'),
            conta=self.conta,
            status='PENDENTE',
            referencia_mes=self.mes_futuro,
            vencimento=self.mes_futuro,
        )
        balanco = calcular_balanco()  # data_ref = hoje (mes atual)
        self.assertEqual(
            balanco['passivo']['circulante']['contas_a_pagar'],
            Decimal('0'),
            'Despesa de mes futuro nao deveria inflar contas_a_pagar do balanco atual',
        )

    def test_ca_m14_02_despesa_futura_nao_reduz_lucros_acumulados(self):
        """
        CA-M14-02: Despesa PENDENTE com referencia_mes futuro NAO deve
        reduzir lucros_acumulados do balanco do mes atual.
        """
        from .relatorios import calcular_balanco
        Despesa.objects.create(
            descricao='Parcela Dezembro (cadastrada em agosto)',
            tipo='FIXA',
            valor_bruto=Decimal('5000.00'),
            conta=self.conta,
            status='PENDENTE',
            referencia_mes=self.mes_futuro,
            vencimento=self.mes_futuro,
        )
        balanco = calcular_balanco()
        # Sem nenhuma receita, lucros_acumulados deve ser 0 (nao negativo pela despesa futura)
        self.assertEqual(
            balanco['patrimonio_liquido']['lucros_acumulados'],
            Decimal('0'),
            'Despesa de mes futuro nao deveria reduzir lucros_acumulados do balanco atual',
        )

    def test_ca_m14_03_despesa_futura_aparece_com_data_ref_futura(self):
        """
        CA-M14-03: A mesma Despesa PENDENTE com referencia_mes futuro DEVE
        aparecer em contas_a_pagar quando calcular_balanco() e chamado com
        data_ref no mes de referencia da despesa.
        """
        from .relatorios import calcular_balanco
        Despesa.objects.create(
            descricao='Aluguel Futuro',
            tipo='FIXA',
            valor_bruto=Decimal('3000.00'),
            conta=self.conta,
            status='PENDENTE',
            referencia_mes=self.mes_futuro,
            vencimento=self.mes_futuro,
        )
        # Balanco do mes futuro — despesa deve aparecer
        balanco_futuro = calcular_balanco(data_ref=self.mes_futuro)
        self.assertEqual(
            balanco_futuro['passivo']['circulante']['contas_a_pagar'],
            Decimal('3000.00'),
            'Despesa deveria aparecer em contas_a_pagar quando data_ref alcanca o mes de referencia',
        )

    def test_ca_m14_04_despesa_mes_atual_ainda_aparece(self):
        """
        CA-M14-04: Despesa PENDENTE com referencia_mes no mes atual
        DEVE aparecer normalmente em contas_a_pagar (corte nao remove o presente).
        """
        from .relatorios import calcular_balanco
        Despesa.objects.create(
            descricao='Despesa Mes Atual',
            tipo='VARIAVEL',
            valor_bruto=Decimal('1500.00'),
            conta=self.conta,
            status='PENDENTE',
            referencia_mes=self.mes_atual,
            vencimento=self.mes_atual,
        )
        balanco = calcular_balanco()
        self.assertEqual(
            balanco['passivo']['circulante']['contas_a_pagar'],
            Decimal('1500.00'),
        )

    def test_ca_m14_05_receita_futura_nao_aparece_em_contas_a_receber(self):
        """
        CA-M14-05: Receita PENDENTE com referencia_mes 3 meses no futuro
        NAO deve aparecer em contas_a_receber do balanco atual.
        """
        from .relatorios import calcular_balanco
        Receita.objects.create(
            descricao='Mensalidade Dezembro (cadastrada em agosto)',
            tipo='MENSALIDADE',
            valor_bruto=Decimal('2000.00'),
            conta=self.conta,
            status='PENDENTE',
            referencia_mes=self.mes_futuro,
            vencimento=self.mes_futuro,
        )
        balanco = calcular_balanco()
        self.assertEqual(
            balanco['ativo']['circulante']['contas_a_receber'],
            Decimal('0'),
            'Receita de mes futuro nao deveria inflar contas_a_receber do balanco atual',
        )

    def test_ca_m14_06_equacao_ok_com_despesa_futura(self):
        """
        CA-M14-06: equacao_ok deve permanecer True mesmo com Despesa futura
        registrada — nao entra nem no passivo nem nos lucros_acumulados,
        entao Ativo = Passivo + PL continua fechando.

        setUp usa saldo_inicial=0 exatamente para garantir que a equacao
        parte zerada e balanceada — so a Despesa futura poderia quebrá-la
        se fosse incluída indevidamente em um dos lados (ex: passivo sem
        entrar em lucros_acumulados). Com o filtro referencia_mes__lte=mes_ref,
        ela nao entra em nenhum dos lados, entao 0 = 0 + 0 continua valendo.
        """
        from .relatorios import calcular_balanco
        Despesa.objects.create(
            descricao='Parcela Futura',
            tipo='FIXA',
            valor_bruto=Decimal('2000.00'),
            conta=self.conta,
            status='PENDENTE',
            referencia_mes=self.mes_futuro,
            vencimento=self.mes_futuro,
        )
        balanco = calcular_balanco()
        self.assertTrue(
            balanco['equacao_ok'],
            'equacao_ok deve ser True — Ativo = Passivo + PL sem a despesa futura',
        )


class AuditoriaManutencao62APITest(APITestCase):
    """Manutencao 62 — ciclo completo created_by/updated_by/deleted_by/deleted_at."""

    def test_ciclo_completo_auditoria_categoria(self):
        user_a = _make_user(email='a62@teste.com')
        user_b = _make_user(email='b62@teste.com')
        user_c = _make_user(email='c62@teste.com')

        self.client.force_authenticate(user_a)
        resp = self.client.post('/api/v1/financeiro/categorias/', {'nome': 'Auditoria', 'tipo': 'SAIDA'}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        categoria_id = resp.data['id']
        categoria = Categoria.objects.get(pk=categoria_id)
        self.assertEqual(categoria.created_by, user_a)

        self.client.force_authenticate(user_b)
        resp = self.client.patch(f'/api/v1/financeiro/categorias/{categoria_id}/', {'nome': 'Auditoria Editada'}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        categoria.refresh_from_db()
        self.assertEqual(categoria.updated_by, user_b)
        self.assertEqual(categoria.created_by, user_a)

        self.client.force_authenticate(user_c)
        resp = self.client.delete(f'/api/v1/financeiro/categorias/{categoria_id}/')
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)
        categoria = Categoria.all_objects.get(pk=categoria_id)
        self.assertEqual(categoria.deleted_by, user_c)
        self.assertIsNotNone(categoria.deleted_at)
        self.assertFalse(Categoria.objects.filter(pk=categoria_id).exists())


# --- Manutencao 63 [NUCLEO 2/5] (RF-02/RF-03/RF-09) — perfil FINANCEIRO ---
# Cobre CA-01, CA-02, CA-04, CA-08, CA-10, CA-11 da Especificacao_Hotfix.md.

def _make_financeiro(email='financeiro@teste.com'):
    return User.objects.create_user(
        email=email, password='senha123', nome_completo='Financeiro Teste', perfil='FINANCEIRO',
    )


def _make_operacional(email='operacional-fin@teste.com'):
    return User.objects.create_user(
        email=email, password='senha123', nome_completo='Operacional Teste',
    )


def _make_profissional(email='profissional-fin@teste.com'):
    return User.objects.create_user(
        email=email, password='senha123', nome_completo='Profissional Teste', perfil='PROFISSIONAL',
    )


def _make_marketing_user(email='marketing-fin@teste.com'):
    return User.objects.create_user(
        email=email, password='senha123', nome_completo='Marketing Teste', perfil='MARKETING',
    )


class PermissaoFinanceiroAPITest(APITestCase):
    def setUp(self):
        self.conta = _make_conta(nome='Conta Permissao')

    def test_financeiro_acessa_recursos_do_modulo_ca01(self):
        self.client.force_authenticate(_make_financeiro())
        endpoints = [
            '/api/v1/financeiro/contas/',
            '/api/v1/financeiro/receitas/',
            '/api/v1/financeiro/despesas/',
            '/api/v1/financeiro/livro-caixa/',
            '/api/v1/financeiro/dre/',
            '/api/v1/financeiro/balanco/',
            '/api/v1/financeiro/fluxo-projetado/',
            '/api/v1/financeiro/indicadores/',
            '/api/v1/financeiro/conciliacoes/',
        ]
        for url in endpoints:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, status.HTTP_200_OK, f'{url} -> {resp.status_code}')

    def test_financeiro_estorna_receita_ca02(self):
        receita = Receita.objects.create(
            descricao='Receita Permissao', valor_bruto=Decimal('100.00'),
            conta=self.conta, status='RECEBIDO',
        )
        self.client.force_authenticate(_make_financeiro())
        resp = self.client.post(f'/api/v1/financeiro/receitas/{receita.id}/estornar/', {
            'valor': '100.00', 'motivo': 'Teste permissao FINANCEIRO',
        }, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)

    def test_financeiro_estorna_despesa_ca02(self):
        despesa = Despesa.objects.create(
            descricao='Despesa Permissao', valor_bruto=Decimal('50.00'),
            conta=self.conta, status='PAGO', pagamento=date.today(),
        )
        self.client.force_authenticate(_make_financeiro())
        resp = self.client.post(f'/api/v1/financeiro/despesas/{despesa.id}/estornar/', {
            'motivo': 'Teste permissao FINANCEIRO',
        }, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)

    def test_financeiro_estorna_lancamento_livro_caixa_ca02(self):
        lancamento = LivroCaixa.objects.create(
            conta=self.conta, tipo='ENTRADA', origem='MANUAL', descricao='Lancamento Permissao',
            valor=Decimal('30.00'), data=date.today(),
            saldo_anterior=Decimal('0'), saldo_atual=Decimal('30.00'),
        )
        self.client.force_authenticate(_make_financeiro())
        resp = self.client.post(f'/api/v1/financeiro/livro-caixa/{lancamento.id}/estornar/', {
            'motivo': 'Teste permissao FINANCEIRO',
        }, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)

    def test_financeiro_sem_acesso_rh_colaboradores_ca04(self):
        self.client.force_authenticate(_make_financeiro())
        resp = self.client.get('/api/v1/rh/colaboradores/')
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_financeiro_sem_acesso_rh_folhas_ca04(self):
        self.client.force_authenticate(_make_financeiro())
        resp = self.client.get('/api/v1/rh/folhas/')
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_financeiro_sem_acesso_usuarios_ca04(self):
        self.client.force_authenticate(_make_financeiro())
        resp = self.client.get('/api/v1/accounts/usuarios/')
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_operacional_bloqueado_em_financeiro_ca08(self):
        self.client.force_authenticate(_make_operacional())
        resp = self.client.get('/api/v1/financeiro/contas/')
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_profissional_bloqueado_em_financeiro_ca08(self):
        self.client.force_authenticate(_make_profissional())
        for url in ['/api/v1/financeiro/contas/', '/api/v1/financeiro/receitas/', '/api/v1/financeiro/dre/']:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN, f'{url} -> {resp.status_code}')

    def test_marketing_bloqueado_em_financeiro_ca08(self):
        self.client.force_authenticate(_make_marketing_user())
        resp = self.client.get('/api/v1/financeiro/contas/')
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_continua_acessando_tudo_ca10(self):
        admin = _make_user(email='admin-ca10@teste.com')
        self.client.force_authenticate(admin)
        resp = self.client.get('/api/v1/financeiro/contas/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        resp = self.client.get('/api/v1/financeiro/dre/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_operacional_dashboard_sem_regressao_ca11(self):
        self.client.force_authenticate(_make_operacional())
        resp = self.client.get('/api/v1/financeiro/dashboard/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)


class EbitdaFormulaTest(APITestCase):
    """EBITDA padrao (29/10/2026): pro-labore e Impostos/DAS descontados,
    receita financeira fora; EBITDA ajustado = EBITDA + pro-labore."""

    def test_ebitda_padrao_ajustado_e_margem(self):
        from .relatorios import calcular_dre_mes
        conta = _make_conta(nome='Conta EBITDA')
        dia = date(2026, 3, 15)
        Receita.objects.create(
            tipo='SERVICO', descricao='Servico', valor_bruto=Decimal('1000.00'),
            desconto=Decimal('100.00'), conta=conta, status='RECEBIDO', recebimento=dia,
        )
        Receita.objects.create(
            tipo='RECEITA_FINANCEIRA', descricao='Rendimento', valor_bruto=Decimal('50.00'),
            conta=conta, status='RECEBIDO', recebimento=dia,
        )
        for tipo, valor in [('FIXA', '200.00'), ('VARIAVEL', '100.00'), ('PROLABORE', '300.00'),
                            ('IMPOSTO', '60.00'), ('OUTRO', '40.00')]:
            Despesa.objects.create(
                tipo=tipo, descricao=tipo, valor_bruto=Decimal(valor),
                conta=conta, status='PAGO', pagamento=dia,
            )

        d = calcular_dre_mes(2026, 3)

        # 1000 - 100 de desconto - 60 de DAS
        self.assertEqual(d['receita_liquida_operacional'], Decimal('840.00'))
        # 840 - (200 + 100 + 300 + 40)
        self.assertEqual(d['ebitda'], Decimal('200.00'))
        self.assertEqual(d['ebitda_ajustado'], Decimal('500.00'))
        # resultado = 950 - 700 = 250 = EBITDA + 50 de receita financeira
        self.assertEqual(d['resultado'], Decimal('250.00'))
        self.assertEqual(d['resultado_financeiro'], Decimal('50.00'))
        self.assertEqual(d['margem_ebitda'], Decimal('23.81'))

    def test_dre_anual_margem_vem_dos_totais(self):
        conta = _make_conta(nome='Conta EBITDA Ano')
        Receita.objects.create(
            tipo='SERVICO', descricao='Mar', valor_bruto=Decimal('1000.00'),
            conta=conta, status='RECEBIDO', recebimento=date(2026, 3, 10),
        )
        Despesa.objects.create(
            tipo='FIXA', descricao='Abr', valor_bruto=Decimal('500.00'),
            conta=conta, status='PAGO', pagamento=date(2026, 4, 10),
        )
        self.client.force_authenticate(_make_user(email='ebitda-ano@teste.com'))
        resp = self.client.get('/api/v1/financeiro/dre/', {'ano': 2026})
        self.assertEqual(resp.status_code, 200)
        totais = resp.json()['totais_ano']
        self.assertEqual(Decimal(str(totais['ebitda'])), Decimal('500.00'))
        self.assertEqual(Decimal(str(totais['margem_ebitda'])), Decimal('50.00'))


class CompetenciaDespesaFinanceiraTest(APITestCase):
    """DRE por competencia + despesa financeira fora do EBITDA (30/10/2026)."""

    def setUp(self):
        self.conta = _make_conta(nome='Conta Competencia')

    def test_referencia_mes_preenchida_pelo_vencimento(self):
        r = Receita.objects.create(
            descricao='Mensal', valor_bruto=Decimal('100.00'), conta=self.conta,
            vencimento=date(2026, 3, 28), recebimento=date(2026, 4, 2), status='RECEBIDO',
        )
        self.assertEqual(r.referencia_mes, date(2026, 3, 1))
        d = Despesa.objects.create(
            descricao='Paga', valor_bruto=Decimal('10.00'), conta=self.conta,
            pagamento=date(2026, 5, 9), status='PAGO',
        )
        self.assertEqual(d.referencia_mes, date(2026, 5, 1))

    def test_dre_le_competencia_nao_caixa(self):
        from .relatorios import calcular_dre_mes
        # aluguel de marco pago adiantado em fevereiro
        Despesa.objects.create(
            tipo='FIXA', descricao='Aluguel marco', valor_bruto=Decimal('500.00'), conta=self.conta,
            referencia_mes=date(2026, 3, 1), pagamento=date(2026, 2, 20), status='PAGO',
        )
        self.assertEqual(calcular_dre_mes(2026, 2)['despesas_fixas'], Decimal('0'))
        self.assertEqual(calcular_dre_mes(2026, 3)['despesas_fixas'], Decimal('500.00'))

    def test_despesa_financeira_fora_do_ebitda(self):
        from .relatorios import calcular_dre_mes
        dia = date(2026, 6, 10)
        Receita.objects.create(
            tipo='SERVICO', descricao='Servico', valor_bruto=Decimal('1000.00'),
            conta=self.conta, status='RECEBIDO', recebimento=dia,
        )
        Despesa.objects.create(
            tipo='FINANCEIRA', descricao='Juros', valor_bruto=Decimal('30.00'),
            conta=self.conta, status='PAGO', pagamento=dia,
        )
        d = calcular_dre_mes(2026, 6)
        self.assertEqual(d['despesas_financeiras'], Decimal('30.00'))
        self.assertEqual(d['ebitda'], Decimal('1000.00'))
        self.assertEqual(d['resultado'], Decimal('970.00'))
        self.assertEqual(d['resultado_financeiro'], Decimal('-30.00'))

    def test_api_aceita_mes_no_formato_aaaa_mm(self):
        self.client.force_authenticate(_make_user(email='competencia@teste.com'))
        resp = self.client.post('/api/v1/financeiro/despesas/', {
            'tipo': 'FINANCEIRA', 'descricao': 'Tarifa', 'valor_bruto': '12.00',
            'conta': self.conta.pk, 'referencia_mes': '2026-07',
        }, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        self.assertEqual(Despesa.objects.get(pk=resp.data['id']).referencia_mes, date(2026, 7, 1))


# --- Manutencao #88 — Categoria com pai/subcategoria + carregar_categorias_padrao ---
# Cobre RF-01 a RF-07, RN-01 a RN-06 e CA-01 a CA-08 da Especificacao_Hotfix.md.

class CategoriaHierarquiaTest(TestCase):
    """Validacao de hierarquia direto no serializer/model -- RF-02/RN-01/RN-02/RN-03."""

    def setUp(self):
        self.cat_entrada = Categoria.objects.create(nome='Vendas', tipo='ENTRADA')
        self.cat_saida = Categoria.objects.create(nome='Combustivel', tipo='SAIDA')

    def test_subcategoria_tipo_diferente_do_pai_e_rejeitada(self):
        from .serializers import CategoriaSerializer
        serializer = CategoriaSerializer(data={
            'nome': 'Carro', 'tipo': 'ENTRADA', 'pai': self.cat_saida.pk,
        })
        self.assertFalse(serializer.is_valid())
        self.assertIn('pai', serializer.errors)

    def test_nesting_maior_que_1_nivel_e_rejeitado(self):
        from .serializers import CategoriaSerializer
        subcategoria = Categoria.objects.create(
            nome='Carro', tipo='SAIDA', pai=self.cat_saida,
        )
        serializer = CategoriaSerializer(data={
            'nome': 'Carro Flex', 'tipo': 'SAIDA', 'pai': subcategoria.pk,
        })
        self.assertFalse(serializer.is_valid())
        self.assertIn('pai', serializer.errors)

    def test_categoria_nao_pode_ser_pai_de_si_mesma(self):
        from .serializers import CategoriaSerializer
        serializer = CategoriaSerializer(
            instance=self.cat_saida,
            data={'nome': 'Combustivel', 'tipo': 'SAIDA', 'pai': self.cat_saida.pk},
            partial=True,
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn('pai', serializer.errors)

    def test_categoria_com_subcategoria_ativa_nao_pode_receber_pai(self):
        from .serializers import CategoriaSerializer
        Categoria.objects.create(nome='Carro', tipo='SAIDA', pai=self.cat_saida)
        outro_pai = Categoria.objects.create(nome='Outra Raiz', tipo='SAIDA')
        serializer = CategoriaSerializer(
            instance=self.cat_saida,
            data={'nome': 'Combustivel', 'tipo': 'SAIDA', 'pai': outro_pai.pk},
            partial=True,
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn('pai', serializer.errors)

    def test_subcategoria_valida_e_aceita(self):
        from .serializers import CategoriaSerializer
        serializer = CategoriaSerializer(data={
            'nome': 'Carro', 'tipo': 'SAIDA', 'pai': self.cat_saida.pk,
        })
        self.assertTrue(serializer.is_valid(), serializer.errors)
        categoria = serializer.save()
        self.assertEqual(categoria.pai, self.cat_saida)


class CategoriaSoftDeleteAPITest(APITestCase):
    """RF-05/RN-06 via API real -- exclusao bloqueada com subcategoria/uso."""

    def setUp(self):
        self.user = _make_user(email='categoria88@teste.com')
        self.client.force_authenticate(self.user)
        self.conta = _make_conta(nome='Conta Categoria 88')

    def test_excluir_categoria_pai_com_subcategoria_ativa_e_bloqueado(self):
        pai = Categoria.objects.create(nome='Combustivel88', tipo='SAIDA')
        Categoria.objects.create(nome='Carro88', tipo='SAIDA', pai=pai)

        resp = self.client.delete(f'/api/v1/financeiro/categorias/{pai.pk}/')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST, resp.data)
        self.assertTrue(Categoria.objects.filter(pk=pai.pk, is_active=True).exists())

    def test_excluir_categoria_em_uso_por_despesa_e_bloqueado(self):
        categoria = Categoria.objects.create(nome='Aluguel88', tipo='SAIDA')
        Despesa.objects.create(
            descricao='Aluguel de novembro', tipo='FIXA', valor_bruto=Decimal('500.00'),
            conta=self.conta, categoria=categoria, status='PENDENTE',
        )

        resp = self.client.delete(f'/api/v1/financeiro/categorias/{categoria.pk}/')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST, resp.data)
        self.assertTrue(Categoria.objects.filter(pk=categoria.pk, is_active=True).exists())

    def test_excluir_categoria_sem_filhos_e_sem_uso_funciona(self):
        categoria = Categoria.objects.create(nome='SemUso88', tipo='SAIDA')

        resp = self.client.delete(f'/api/v1/financeiro/categorias/{categoria.pk}/')
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Categoria.objects.filter(pk=categoria.pk, is_active=True).exists())
        self.assertTrue(Categoria.all_objects.filter(pk=categoria.pk, is_active=False).exists())

    def test_busca_por_nome(self):
        Categoria.objects.create(nome='Impostos e taxas88', tipo='SAIDA')
        Categoria.objects.create(nome='Marketing88', tipo='SAIDA')

        resp = self.client.get('/api/v1/financeiro/categorias/', {'search': 'Impostos'})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        nomes = [c['nome'] for c in resp.data['results']] if isinstance(resp.data, dict) and 'results' in resp.data else [c['nome'] for c in resp.data]
        self.assertIn('Impostos e taxas88', nomes)
        self.assertNotIn('Marketing88', nomes)


class CarregarCategoriasPadraoCommandTest(TestCase):
    """RF-07/RN-05/CA-04/CA-05 -- seed idempotente via management command."""

    def test_comando_cria_arvore_esperada(self):
        from django.core.management import call_command
        call_command('carregar_categorias_padrao')

        combustivel = Categoria.objects.get(nome='Combustível', tipo='SAIDA')
        self.assertIsNone(combustivel.pai)

        carro = Categoria.objects.get(nome='Carro', tipo='SAIDA')
        moto = Categoria.objects.get(nome='Moto', tipo='SAIDA')
        self.assertEqual(carro.pai, combustivel)
        self.assertEqual(moto.pai, combustivel)

        venda_servicos = Categoria.objects.get(nome='Venda de serviços', tipo='ENTRADA')
        self.assertIsNone(venda_servicos.pai)

    def test_comando_e_idempotente(self):
        from django.core.management import call_command
        call_command('carregar_categorias_padrao')
        total_primeira = Categoria.objects.filter(is_active=True).count()

        call_command('carregar_categorias_padrao')
        total_segunda = Categoria.objects.filter(is_active=True).count()

        self.assertEqual(total_primeira, total_segunda)

    def test_comando_nao_sobrescreve_edicao_manual(self):
        from django.core.management import call_command
        call_command('carregar_categorias_padrao')

        aluguel = Categoria.objects.get(nome='Aluguel', tipo='SAIDA')
        aluguel.is_active = False
        aluguel.save(update_fields=['is_active'])

        call_command('carregar_categorias_padrao')

        aluguel.refresh_from_db()
        self.assertFalse(aluguel.is_active)

    def test_comando_dry_run_nao_grava_nada(self):
        # Nao assume banco vazio de Categoria: a migration compras.0002
        # (seed de "Compra de Mercadoria") roda no banco de teste junto
        # com as demais migrations, antes de qualquer teste executar.
        from django.core.management import call_command
        total_antes = Categoria.objects.count()
        call_command('carregar_categorias_padrao', '--dry-run')
        self.assertEqual(Categoria.objects.count(), total_antes)


# --- Manutencao 89: fornecedor_fk + subcategoria + desconto R$/% ---------

class _AppsStub:
    """Stub minimo de `apps` do RunPython -- a funcao de backfill so usa
    apps.get_model(app, modelo), entao devolver os models reais (ja
    migrados no banco de teste) e suficiente para testar a logica real
    sem precisar de django-test-migrations."""

    def get_model(self, app_label, model_name):
        return {'despesa': Despesa, 'fornecedor': Fornecedor}[model_name.lower()]


class DespesaFornecedorFkBackfillTest(TestCase):
    """RF-02/RN-02/CA-02 -- migration 0015, testada chamando a funcao real."""

    def setUp(self):
        self.conta = _make_conta(nome='Conta Backfill89')

    def _rodar_backfill(self):
        import importlib
        mod = importlib.import_module(
            'financeiro.migrations.0015_despesa_fornecedor_fk_backfill'
        )
        mod.backfill_fornecedor_fk(_AppsStub(), None)

    def test_match_exato_unico_vincula_fornecedor_fk(self):
        fornecedor = Fornecedor.objects.create(nome_razao_social='Fornecedor Alfa Ltda')
        despesa = Despesa.objects.create(
            descricao='Compra alfa', fornecedor='  fornecedor alfa ltda  ',
            valor_bruto=Decimal('100.00'), conta=self.conta,
        )
        self._rodar_backfill()
        despesa.refresh_from_db()
        self.assertEqual(despesa.fornecedor_fk_id, fornecedor.id)
        self.assertEqual(despesa.fornecedor, '  fornecedor alfa ltda  ')  # legado intacto

    def test_match_ambiguo_nao_vincula(self):
        Fornecedor.objects.create(nome_razao_social='Fornecedor Beta')
        Fornecedor.objects.create(nome_razao_social='fornecedor beta')
        despesa = Despesa.objects.create(
            descricao='Compra beta', fornecedor='Fornecedor Beta',
            valor_bruto=Decimal('50.00'), conta=self.conta,
        )
        self._rodar_backfill()
        despesa.refresh_from_db()
        self.assertIsNone(despesa.fornecedor_fk_id)
        self.assertEqual(despesa.fornecedor, 'Fornecedor Beta')

    def test_sem_match_nao_vincula(self):
        despesa = Despesa.objects.create(
            descricao='Compra gama', fornecedor='Fornecedor Inexistente',
            valor_bruto=Decimal('30.00'), conta=self.conta,
        )
        self._rodar_backfill()
        despesa.refresh_from_db()
        self.assertIsNone(despesa.fornecedor_fk_id)

    def test_despesa_sem_fornecedor_texto_e_ignorada(self):
        despesa = Despesa.objects.create(
            descricao='Sem fornecedor', fornecedor='',
            valor_bruto=Decimal('10.00'), conta=self.conta,
        )
        self._rodar_backfill()
        despesa.refresh_from_db()
        self.assertIsNone(despesa.fornecedor_fk_id)

    def test_backfill_e_idempotente(self):
        fornecedor = Fornecedor.objects.create(nome_razao_social='Fornecedor Delta')
        despesa = Despesa.objects.create(
            descricao='Compra delta', fornecedor='Fornecedor Delta',
            valor_bruto=Decimal('20.00'), conta=self.conta,
        )
        self._rodar_backfill()
        self._rodar_backfill()
        despesa.refresh_from_db()
        self.assertEqual(despesa.fornecedor_fk_id, fornecedor.id)


class DespesaDescontoPercentualSerializerTest(TestCase):
    """RF-04/RN-03/CA-06/CA-07/CA-12 -- resolucao de desconto em % via serializer."""

    def setUp(self):
        self.conta = _make_conta(nome='Conta Desconto89')

    def test_desconto_percentual_calcula_em_decimal(self):
        from .serializers import DespesaSerializer
        serializer = DespesaSerializer(data={
            'descricao': 'Despesa com 10%', 'valor_bruto': '200.00',
            'conta': self.conta.pk, 'tipo_desconto': '%', 'percentual_desconto': '10.00',
        })
        self.assertTrue(serializer.is_valid(), serializer.errors)
        despesa = serializer.save()
        self.assertEqual(despesa.desconto, Decimal('20.00'))
        self.assertEqual(despesa.valor_liquido, Decimal('180.00'))
        self.assertEqual(despesa.percentual_desconto, Decimal('10.00'))

    def test_editar_despesa_percentual_reabre_com_percentual_preenchido(self):
        from .serializers import DespesaSerializer
        despesa = Despesa.objects.create(
            descricao='Original', valor_bruto=Decimal('300.00'), conta=self.conta,
            tipo_desconto='%', percentual_desconto=Decimal('5.00'), desconto=Decimal('15.00'),
        )
        data = DespesaSerializer(despesa).data
        self.assertEqual(data['tipo_desconto'], '%')
        self.assertEqual(Decimal(data['percentual_desconto']), Decimal('5.00'))

    def test_desconto_em_reais_ignora_percentual(self):
        from .serializers import DespesaSerializer
        serializer = DespesaSerializer(data={
            'descricao': 'Despesa R$ direto', 'valor_bruto': '100.00', 'desconto': '30.00',
            'conta': self.conta.pk, 'tipo_desconto': 'R$', 'percentual_desconto': '99.00',
        })
        self.assertTrue(serializer.is_valid(), serializer.errors)
        despesa = serializer.save()
        self.assertEqual(despesa.desconto, Decimal('30.00'))
        self.assertEqual(despesa.percentual_desconto, Decimal('0'))

    def test_percentual_fora_do_intervalo_e_rejeitado(self):
        from .serializers import DespesaSerializer
        serializer = DespesaSerializer(data={
            'descricao': 'Percentual invalido', 'valor_bruto': '100.00',
            'conta': self.conta.pk, 'tipo_desconto': '%', 'percentual_desconto': '150.00',
        })
        self.assertFalse(serializer.is_valid())
        self.assertIn('percentual_desconto', serializer.errors)


class DespesaSubcategoriaValidacaoTest(TestCase):
    """RF-03/RN-04/CA-11 -- subcategoria precisa ter pai e bater com a categoria."""

    def setUp(self):
        self.conta = _make_conta(nome='Conta Subcategoria89')
        self.categoria_pai = Categoria.objects.create(nome='Combustivel89', tipo='SAIDA')
        self.subcategoria = Categoria.objects.create(
            nome='Carro89', tipo='SAIDA', pai=self.categoria_pai,
        )
        self.outra_categoria = Categoria.objects.create(nome='Aluguel89', tipo='SAIDA')

    def test_subcategoria_sem_pai_e_rejeitada(self):
        from .serializers import DespesaSerializer
        categoria_sem_filhos = Categoria.objects.create(nome='RaizSemFilho89', tipo='SAIDA')
        serializer = DespesaSerializer(data={
            'descricao': 'X', 'valor_bruto': '10.00', 'conta': self.conta.pk,
            'subcategoria': categoria_sem_filhos.pk,
        })
        self.assertFalse(serializer.is_valid())
        self.assertIn('subcategoria', serializer.errors)

    def test_subcategoria_com_categoria_divergente_e_rejeitada(self):
        from .serializers import DespesaSerializer
        serializer = DespesaSerializer(data={
            'descricao': 'X', 'valor_bruto': '10.00', 'conta': self.conta.pk,
            'categoria': self.outra_categoria.pk, 'subcategoria': self.subcategoria.pk,
        })
        self.assertFalse(serializer.is_valid())
        self.assertIn('subcategoria', serializer.errors)

    def test_subcategoria_valida_e_aceita(self):
        from .serializers import DespesaSerializer
        serializer = DespesaSerializer(data={
            'descricao': 'X', 'valor_bruto': '10.00', 'conta': self.conta.pk,
            'categoria': self.categoria_pai.pk, 'subcategoria': self.subcategoria.pk,
        })
        self.assertTrue(serializer.is_valid(), serializer.errors)


class DespesaFornecedorFkFiltrosAPITest(APITestCase):
    """RF-06/CA-09/CA-10 -- filtros por fornecedor_fk, categoria e subcategoria."""

    def setUp(self):
        self.user = _make_user(email='despesa89@teste.com')
        self.client.force_authenticate(self.user)
        self.conta = _make_conta(nome='Conta Filtros89')
        self.fornecedor = Fornecedor.objects.create(nome_razao_social='Fornecedor Filtro89')
        self.categoria = Categoria.objects.create(nome='CategoriaFiltro89', tipo='SAIDA')
        self.subcategoria = Categoria.objects.create(
            nome='SubFiltro89', tipo='SAIDA', pai=self.categoria,
        )
        self.despesa_match = Despesa.objects.create(
            descricao='Despesa com fornecedor', valor_bruto=Decimal('10.00'),
            conta=self.conta, fornecedor_fk=self.fornecedor,
            categoria=self.categoria, subcategoria=self.subcategoria,
        )
        Despesa.objects.create(
            descricao='Despesa sem fornecedor', valor_bruto=Decimal('20.00'), conta=self.conta,
        )

    def test_filtro_fornecedor_fk(self):
        resp = self.client.get('/api/v1/financeiro/despesas/', {'fornecedor_fk': self.fornecedor.pk})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        ids = [d['id'] for d in resp.data['results']]
        self.assertEqual(ids, [self.despesa_match.pk])

    def test_filtro_categoria(self):
        resp = self.client.get('/api/v1/financeiro/despesas/', {'categoria': self.categoria.pk})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        ids = [d['id'] for d in resp.data['results']]
        self.assertEqual(ids, [self.despesa_match.pk])

    def test_filtro_subcategoria(self):
        resp = self.client.get('/api/v1/financeiro/despesas/', {'subcategoria': self.subcategoria.pk})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        ids = [d['id'] for d in resp.data['results']]
        self.assertEqual(ids, [self.despesa_match.pk])


class SugestaoCategoriaPorFornecedorAPITest(APITestCase):
    """RF-07/RN-05/CA (endpoint sugestao-categoria)."""

    def setUp(self):
        self.user = _make_user(email='sugestao89@teste.com')
        self.client.force_authenticate(self.user)
        self.conta = _make_conta(nome='Conta Sugestao89')
        self.fornecedor = Fornecedor.objects.create(nome_razao_social='Fornecedor Sugestao89')
        self.categoria = Categoria.objects.create(nome='CategoriaSugestao89', tipo='SAIDA')
        self.subcategoria = Categoria.objects.create(
            nome='SubSugestao89', tipo='SAIDA', pai=self.categoria,
        )

    def test_sem_fornecedor_fk_retorna_400(self):
        resp = self.client.get('/api/v1/financeiro/despesas/sugestao-categoria/')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_sem_despesa_anterior_retorna_nulls(self):
        resp = self.client.get(
            '/api/v1/financeiro/despesas/sugestao-categoria/',
            {'fornecedor_fk': self.fornecedor.pk},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIsNone(resp.data['categoria'])
        self.assertIsNone(resp.data['subcategoria'])

    def test_retorna_categoria_subcategoria_da_despesa_mais_recente(self):
        Despesa.objects.create(
            descricao='Antiga', valor_bruto=Decimal('10.00'), conta=self.conta,
            fornecedor_fk=self.fornecedor, categoria=self.categoria,
            pagamento=date(2026, 1, 10),
        )
        mais_recente = Despesa.objects.create(
            descricao='Recente', valor_bruto=Decimal('10.00'), conta=self.conta,
            fornecedor_fk=self.fornecedor, categoria=self.categoria,
            subcategoria=self.subcategoria, pagamento=date(2026, 6, 10),
        )
        resp = self.client.get(
            '/api/v1/financeiro/despesas/sugestao-categoria/',
            {'fornecedor_fk': self.fornecedor.pk},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['categoria'], self.categoria.pk)
        self.assertEqual(resp.data['subcategoria'], mais_recente.subcategoria_id)

    def test_sem_autenticacao_401(self):
        self.client.force_authenticate(None)
        resp = self.client.get(
            '/api/v1/financeiro/despesas/sugestao-categoria/',
            {'fornecedor_fk': self.fornecedor.pk},
        )
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)


# --- Manutencao #90: campo Cliente + endpoint sugestao-cliente ----------

import itertools as _itertools_m90
_contador_m90 = _itertools_m90.count(1)


def _make_cliente_m90(nome='Cliente Sugestao90'):
    return Cliente.objects.create(nome_razao_social=f'{nome} {next(_contador_m90)}', tipo_pessoa='PF')


def _make_plano_m90(nome=None, valor=Decimal('199.90'), categoria=None):
    # nome=None gera sufixo unico por chamada -- evita colisao de
    # UniqueConstraint (nome, tipo) em Categoria quando o chamador cria
    # mais de um Plano/Assinatura "padrao" (sem nome explicito) no mesmo teste.
    nome = nome or f'Plano Sugestao90 {next(_contador_m90)}'
    categoria = categoria or Categoria.objects.create(nome=f'Categoria {nome}', tipo='ENTRADA')
    return Plano.objects.create(
        nome=nome, valor=valor, periodicidade=Periodicidade.MENSAL, categoria=categoria,
    )


def _make_assinatura_m90(cliente, plano=None, conta=None, valor=None,
                          status_=StatusAssinatura.ATIVA, data_inicio=date(2026, 1, 15)):
    plano = plano or _make_plano_m90()
    return Assinatura.objects.create(
        cliente=cliente, plano=plano,
        valor=valor if valor is not None else plano.valor,
        dia_vencimento=10, data_inicio=data_inicio, status=status_,
        conta=conta or _make_conta(nome=f'Conta Assinatura {cliente.pk}-{plano.pk}'),
    )


class SugestaoClienteAPITest(APITestCase):
    """RF-06/RN-04/RN-05/RN-06/RN-11 (endpoint sugestao-cliente, Manutencao #90)."""

    def setUp(self):
        self.user = _make_user(email='sugestao90@teste.com')
        self.client.force_authenticate(self.user)
        self.conta = _make_conta(nome='Conta Sugestao90')
        self.cliente = _make_cliente_m90()

    def test_sem_cliente_id_retorna_400(self):
        resp = self.client.get('/api/v1/financeiro/receitas/sugestao-cliente/')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cliente_inexistente_retorna_400(self):
        resp = self.client.get(
            '/api/v1/financeiro/receitas/sugestao-cliente/', {'cliente_id': 999999},
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cliente_soft_deletado_retorna_400(self):
        self.cliente.is_active = False
        self.cliente.save()
        resp = self.client.get(
            '/api/v1/financeiro/receitas/sugestao-cliente/', {'cliente_id': self.cliente.pk},
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cliente_sem_assinatura_e_sem_venda_retorna_listas_vazias(self):
        resp = self.client.get(
            '/api/v1/financeiro/receitas/sugestao-cliente/', {'cliente_id': self.cliente.pk},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['assinaturas_ativas'], [])
        self.assertEqual(resp.data['vendas_abertas'], [])

    def test_cliente_com_uma_assinatura_ativa(self):
        plano = _make_plano_m90(valor=Decimal('150.00'))
        assinatura = _make_assinatura_m90(self.cliente, plano=plano, valor=Decimal('130.00'))
        resp = self.client.get(
            '/api/v1/financeiro/receitas/sugestao-cliente/', {'cliente_id': self.cliente.pk},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data['assinaturas_ativas']), 1)
        item = resp.data['assinaturas_ativas'][0]
        self.assertEqual(item['id'], assinatura.pk)
        # RF-03: valor sugerido e o snapshot da Assinatura, nunca o Plano.valor "ao vivo"
        self.assertEqual(item['valor'], '130.00')
        self.assertEqual(item['plano_id'], plano.pk)
        self.assertEqual(item['categoria_id'], plano.categoria_id)
        self.assertFalse(item['ja_tem_receita_mes_atual'])
        self.assertEqual(resp.data['vendas_abertas'], [])

    def test_cliente_com_duas_assinaturas_ativas(self):
        _make_assinatura_m90(self.cliente)
        _make_assinatura_m90(self.cliente, plano=_make_plano_m90(nome='Plano B'))
        resp = self.client.get(
            '/api/v1/financeiro/receitas/sugestao-cliente/', {'cliente_id': self.cliente.pk},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data['assinaturas_ativas']), 2)

    def test_assinatura_pausada_ou_encerrada_nao_conta_como_ativa(self):
        _make_assinatura_m90(self.cliente, status_=StatusAssinatura.PAUSADA)
        _make_assinatura_m90(self.cliente, status_=StatusAssinatura.ENCERRADA)
        resp = self.client.get(
            '/api/v1/financeiro/receitas/sugestao-cliente/', {'cliente_id': self.cliente.pk},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['assinaturas_ativas'], [])

    def test_assinatura_ativa_e_venda_aberta_prioriza_assinatura_rn11(self):
        _make_assinatura_m90(self.cliente)
        Pedido.objects.create(cliente=self.cliente, status='PENDENTE', valor_total=Decimal('80.00'))
        resp = self.client.get(
            '/api/v1/financeiro/receitas/sugestao-cliente/', {'cliente_id': self.cliente.pk},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data['assinaturas_ativas']), 1)
        self.assertEqual(resp.data['vendas_abertas'], [])

    def test_sem_assinatura_com_orcamento_aprovado_e_pedido_confirmado(self):
        orcamento = Orcamento.objects.create(
            cliente=self.cliente, status='APROVADO', valor_total=Decimal('200.00'),
        )
        pedido = Pedido.objects.create(
            cliente=self.cliente, status='CONFIRMADO', valor_total=Decimal('300.00'),
        )
        resp = self.client.get(
            '/api/v1/financeiro/receitas/sugestao-cliente/', {'cliente_id': self.cliente.pk},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['assinaturas_ativas'], [])
        tipos_ids = {(v['tipo'], v['id']) for v in resp.data['vendas_abertas']}
        self.assertIn(('ORCAMENTO', orcamento.pk), tipos_ids)
        self.assertIn(('PEDIDO', pedido.pk), tipos_ids)

    def test_orcamento_rejeitado_e_pedido_cancelado_nao_aparecem(self):
        Orcamento.objects.create(cliente=self.cliente, status='REJEITADO', valor_total=Decimal('10.00'))
        Pedido.objects.create(cliente=self.cliente, status='CANCELADO', valor_total=Decimal('10.00'))
        resp = self.client.get(
            '/api/v1/financeiro/receitas/sugestao-cliente/', {'cliente_id': self.cliente.pk},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['vendas_abertas'], [])

    def test_sem_autenticacao_401(self):
        self.client.force_authenticate(None)
        resp = self.client.get(
            '/api/v1/financeiro/receitas/sugestao-cliente/', {'cliente_id': self.cliente.pk},
        )
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)


class ReceitaAssinaturaVinculoAPITest(APITestCase):
    """RF-01/RN-07/RN-08/RN-09 (campo Receita.assinatura gravavel via API, Manutencao #90)."""

    def setUp(self):
        self.user = _make_user(email='receita-assinatura90@teste.com')
        self.client.force_authenticate(self.user)
        self.conta = _make_conta(nome='Conta ReceitaAssinatura90')
        self.cliente = _make_cliente_m90(nome='Cliente ReceitaAssinatura90')
        self.plano = _make_plano_m90(nome='Plano ReceitaAssinatura90')
        self.assinatura = _make_assinatura_m90(self.cliente, plano=self.plano)

    def _payload(self, **overrides):
        payload = {
            'tipo': 'MENSALIDADE', 'descricao': 'Mensalidade teste',
            'cliente': self.cliente.pk, 'assinatura': self.assinatura.pk,
            'valor_bruto': '199.90', 'desconto': '0', 'conta': self.conta.pk,
            'referencia_mes': '2026-11', 'status': 'PENDENTE',
        }
        payload.update(overrides)
        return payload

    def test_post_com_assinatura_valida_grava_vinculo(self):
        resp = self.client.post('/api/v1/financeiro/receitas/', self._payload(), format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        receita = Receita.objects.get(pk=resp.data['id'])
        self.assertEqual(receita.assinatura_id, self.assinatura.pk)

    def test_post_com_assinatura_de_outro_cliente_retorna_400_rn09(self):
        outro_cliente = _make_cliente_m90(nome='Outro Cliente90')
        resp = self.client.post(
            '/api/v1/financeiro/receitas/',
            self._payload(cliente=outro_cliente.pk),
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('assinatura', resp.data)

    def test_post_duplicado_mesma_assinatura_mesmo_mes_retorna_400_rn08(self):
        primeira = self.client.post('/api/v1/financeiro/receitas/', self._payload(), format='json')
        self.assertEqual(primeira.status_code, status.HTTP_201_CREATED, primeira.data)

        resp = self.client.post('/api/v1/financeiro/receitas/', self._payload(), format='json')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('assinatura', resp.data)
        self.assertIn(str(primeira.data['id']), str(resp.data['assinatura']))

    def test_post_duplicado_com_anterior_cancelada_mensagem_amigavel_rn08(self):
        # Nota (achado ao implementar): a UniqueConstraint de banco
        # 'uniq_assinatura_referencia_mes' (Receita.Meta.constraints) e
        # INCONDICIONAL quanto a status/is_active -- so exige
        # assinatura nao-nula, nunca distingue CANCELADO. Por isso, mesmo
        # com a receita anterior CANCELADO, uma 2a tentativa de criar
        # outra Receita para a mesma assinatura+mes SEMPRE colide no
        # banco (constraint pre-existente, fora do escopo desta
        # manutencao alterar/migrar). O que RN-08 garante aqui e que o
        # 400 chega com uma mensagem amigavel (validate() nao acha
        # conflito porque exclui CANCELADO, mas o guard de IntegrityError
        # em create() intercepta a colisao real de banco e devolve 400
        # tambem) em vez do IntegrityError generico de banco -- nao que a
        # criacao tenha sucesso.
        primeira = self.client.post('/api/v1/financeiro/receitas/', self._payload(), format='json')
        self.assertEqual(primeira.status_code, status.HTTP_201_CREATED, primeira.data)
        receita_anterior = Receita.objects.get(pk=primeira.data['id'])
        receita_anterior.status = 'CANCELADO'
        receita_anterior.save()

        resp = self.client.post('/api/v1/financeiro/receitas/', self._payload(), format='json')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST, resp.data)
        self.assertIn('assinatura', resp.data)

    def test_patch_tentando_trocar_assinatura_retorna_400_rn07(self):
        criada = self.client.post('/api/v1/financeiro/receitas/', self._payload(), format='json')
        self.assertEqual(criada.status_code, status.HTTP_201_CREATED, criada.data)
        outra_assinatura = _make_assinatura_m90(
            self.cliente, plano=_make_plano_m90(nome='Plano B ReceitaAssinatura90'),
        )
        resp = self.client.patch(
            f'/api/v1/financeiro/receitas/{criada.data["id"]}/',
            {'assinatura': outra_assinatura.pk}, format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('assinatura', resp.data)

    def test_patch_sem_tocar_assinatura_funciona_normalmente_rn07(self):
        criada = self.client.post('/api/v1/financeiro/receitas/', self._payload(), format='json')
        self.assertEqual(criada.status_code, status.HTTP_201_CREATED, criada.data)
        resp = self.client.patch(
            f'/api/v1/financeiro/receitas/{criada.data["id"]}/',
            {'observacoes': 'ajustado'}, format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK, resp.data)
        self.assertEqual(resp.data['observacoes'], 'ajustado')


class ReconstruirSaldoLivroCaixaTest(TestCase):
    def test_reordena_a_cadeia_e_inclui_estornados(self):
        from django.core.management import call_command
        conta = _make_conta(nome='Conta Reconstruir', saldo_inicial=Decimal('100.00'))
        # lancado por ultimo com data mais antiga: a cadeia gravada fica errada
        recente = LivroCaixa.objects.create(
            conta=conta, tipo='ENTRADA', origem='MANUAL', descricao='Recente', valor=Decimal('50.00'),
            data=date(2026, 7, 10), saldo_anterior=Decimal('100.00'), saldo_atual=Decimal('150.00'),
        )
        antigo = LivroCaixa.objects.create(
            conta=conta, tipo='SAIDA', origem='MANUAL', descricao='Retroativo', valor=Decimal('30.00'),
            data=date(2026, 7, 1), saldo_anterior=Decimal('150.00'), saldo_atual=Decimal('120.00'), estornado=True,
        )
        call_command('reconstruir_saldo_livro_caixa', verbosity=0, stdout=open(os.devnull, 'w'))
        antigo.refresh_from_db()
        recente.refresh_from_db()
        self.assertEqual((antigo.saldo_anterior, antigo.saldo_atual), (Decimal('100.00'), Decimal('70.00')))
        self.assertEqual((recente.saldo_anterior, recente.saldo_atual), (Decimal('70.00'), Decimal('120.00')))
