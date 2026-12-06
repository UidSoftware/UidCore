"""Parsers de extrato bancario em PDF para o modulo de conciliacao."""
import re
import subprocess
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

try:
    import pikepdf
except ImportError:  # pragma: no cover - dependencia sempre presente em runtime
    pikepdf = None


def _pdf_exige_senha(caminho_arquivo: str) -> bool:
    """Verifica via pikepdf se o PDF esta protegido por senha.

    RN-D07: PDFs com senha sem o campo senha informado devem ser rejeitados
    com uma mensagem clara, em vez de deixar o subprocess pdftotext falhar
    com uma mensagem generica de stderr.

    Retorna False se pikepdf nao estiver disponivel (falha aberta -- o
    proprio pdftotext ainda vai rejeitar o arquivo levantando RuntimeError).
    """
    if pikepdf is None:
        return False
    try:
        with pikepdf.open(caminho_arquivo):
            return False
    except pikepdf.PasswordError:
        return True
    except pikepdf.PdfError:
        return False


def extrair_texto_pdf(caminho_arquivo: str, senha: str | None = None) -> str:
    """Extrai texto de PDF usando pdftotext via subprocess.

    Args:
        caminho_arquivo: Caminho absoluto para o arquivo PDF.
        senha: Senha do PDF, ou None se nao tiver senha.

    Returns:
        Texto completo extraido do PDF.

    Raises:
        RuntimeError: Se o PDF exigir senha e nenhuma senha foi informada,
            ou se pdftotext retornar codigo diferente de 0.
    """
    if not senha and _pdf_exige_senha(caminho_arquivo):
        raise RuntimeError(
            'PDF protegido por senha. Informe o campo "senha" para continuar.'
        )

    cmd = ['pdftotext', '-layout']
    if senha:
        cmd += ['-upw', senha]
    cmd += [caminho_arquivo, '-']

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=30,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f'pdftotext falhou (codigo {result.returncode}): {result.stderr.strip()}'
        )

    return result.stdout


def _parse_valor_br(texto: str) -> Decimal:
    """Converte string de valor brasileiro para Decimal.

    Remove tudo exceto digitos e virgula, substitui virgula por ponto.

    Returns:
        Decimal do valor, ou Decimal('0') em caso de erro.
    """
    try:
        limpo = re.sub(r'[^\d,]', '', texto)
        limpo = limpo.replace(',', '.')
        return Decimal(limpo)
    except (InvalidOperation, ValueError):
        return Decimal('0')


def _parse_valor(s: str) -> tuple[Decimal, str]:
    """Converte string de valor (com sinal e/ou prefixo R$) em (valor, tipo).

    Porte literal de /root/SystemD/backend/financeiro/parsers.py (Manutencao
    #94) -- usado internamente por parse_c6 e parse_btg, que trabalham com
    valores que podem vir com sinal explicito ("-R$ 10,00").

    Args:
        s: string de valor (ex: "-R$ 10,00", "204,00", "0,01").

    Returns:
        tuple (Decimal absoluto, 'SAIDA' se negativo senao 'ENTRADA').

    Nao trata erro -- propaga InvalidOperation se a string nao for numerica
    apos a limpeza (quem chama ja filtra linhas sem valor numerico antes).
    """
    s = s.strip()
    negativo = s.startswith('-')
    limpo = re.sub(r'[R$\s\-]', '', s).replace('.', '').replace(',', '.')
    val = Decimal(limpo)
    tipo = 'SAIDA' if negativo else 'ENTRADA'
    return val, tipo


def parse_c6(texto: str, ano: int | None = None) -> list[dict]:
    """Parseia extrato de CONTA CORRENTE do banco C6 (Manutencao #94).

    Formato real (confirmado contra PDF real do cliente, via
    `pdftotext -layout`): duas colunas de data (lancamento + liquidacao),
    coluna de "Tipo" (Entrada PIX / Saida PIX / Debito de Cartao /
    Pagamento / Outros / etc.), descricao e valor com prefixo "R$"/"-R$".

    RF-H02: rotulos de tipo fora da lista fixa (ex: "Debito de Cartao") nao
    sao descartados em silencio -- cai no padrao generico, que deduz o tipo
    pelo SINAL do valor em vez do rotulo.

    Returns:
        Lista de dicts com chaves: data (date), descricao (str, max 500
        chars), valor (Decimal, sempre positivo), tipo ('ENTRADA'|'SAIDA').
    """
    if ano is None:
        ano = datetime.now().year

    resultados = []
    padrao = re.compile(
        r'(\d{2}/\d{2})\s+\d{2}/\d{2}\s+'
        r'(Entrada|Sa[ií]da|Pagamento|Outros)\s+\S+'  # tipo + primeira palavra da desc
        r'(.+?)'                               # resto da descricao (lazy)
        r'\s+(-?R\$\s*[\d.,]+)',              # valor
        re.IGNORECASE,
    )
    padrao_generico = re.compile(
        r'(\d{2}/\d{2})\s+\d{2}/\d{2}\s+'
        r'(\S.*?)\s{2,}'                       # coluna do tipo (qualquer rotulo)
        r'(\S.*?)'                             # descricao
        r'\s+(-?R\$\s*[\d.,]+)\s*$',           # valor no fim da linha
    )

    for linha in texto.splitlines():
        linha = linha.strip()
        if not linha:
            continue
        # Pular cabecalhos e totais
        if any(k in linha for k in ['Saldo', 'Entradas:', 'Saídas:', 'Data lançamento', 'Extrato']):
            continue

        m = padrao.search(linha)
        generico = None
        if not m:
            # Rotulo de tipo fora da lista acima (ex: "Debito de Cartao" --
            # compra no debito). Sem esse fallback a linha era descartada
            # em silencio e a conciliacao acusava o lancamento certo do
            # sistema como "Faltando no banco" (caso real: Posto Xodo
            # R$10 em 08/2026 e Auto Posto Jaragua R$20 em 09/2026). A
            # coluna do tipo e separada da descricao por 2+ espacos
            # (pdftotext -layout) e o sentido vem do SINAL do valor.
            generico = padrao_generico.search(linha)
        if m:
            data_str = m.group(1)
            tipo_txt = m.group(2).lower()
            desc = (m.group(2) + ' ' + m.group(3)).strip()
            valor_str = m.group(4)
        elif generico:
            data_str = generico.group(1)
            desc = (generico.group(2) + ' ' + generico.group(3)).strip()
            valor_str = generico.group(4)
            tipo_txt = 'saida' if valor_str.strip().startswith('-') else 'entrada'
        if m or generico:
            try:
                dia, mes = data_str.split('/')
                data = date(ano, int(mes), int(dia))
            except (ValueError, OverflowError):
                continue

            val, _ = _parse_valor(valor_str)
            tipo = 'ENTRADA' if 'entrada' in tipo_txt else 'SAIDA'

            resultados.append({
                'data': data,
                'descricao': desc[:500],
                'valor': val,
                'tipo': tipo,
            })

    return resultados


_MESES_PT = {
    'jan': 1, 'fev': 2, 'mar': 3, 'abr': 4, 'mai': 5, 'jun': 6,
    'jul': 7, 'ago': 8, 'set': 9, 'out': 10, 'nov': 11, 'dez': 12,
}


def parse_c6_fatura(texto: str, ano: int | None = None) -> list[dict]:
    """Parseia FATURA de cartao de credito C6 (Manutencao #94).

    Documento diferente do extrato de conta corrente (parse_c6): e a
    fatura mensal (compras, IOF, pagamentos), sem as colunas
    "Entrada/Saida" do extrato.

    Formato de cada linha, na secao "Transacoes do cartao principal":
        DD mmm   DESCRICAO   [info extra: USD .../Cotacao USD: ...]   VALOR
    Sem sinal -- tudo e debito na fatura (SAIDA), exceto linhas de
    pagamento/credito (descricao contem "pagamento"), que reduzem o valor
    devido (ENTRADA).

    RN-H03: esta funcao NAO filtra por mes de vencimento da fatura -- a
    data de cada transacao pode cair em mes anterior ao vencimento
    (settlement internacional atrasado). Quem chama (processar_extrato)
    decide a janela de comparacao com o Livro Caixa.

    Returns:
        Lista de dicts na mesma shape de parse_c6. Lista vazia se a secao
        "Transacoes do cartao principal" nao for encontrada no texto.
    """
    if ano is None:
        ano = datetime.now().year

    inicio = texto.find('Transações do cartão principal')
    if inicio == -1:
        return []
    trecho = texto[inicio:]

    padrao = re.compile(r'^\s*(\d{1,2})\s+([a-z]{3})\s+(.+?)\s{2,}([\d.,]+)\s*$')

    resultados = []
    for linha in trecho.splitlines():
        m = padrao.match(linha)
        if not m:
            continue

        dia_str, mes_str, desc, valor_str = m.groups()
        mes_num = _MESES_PT.get(mes_str.lower())
        if not mes_num:
            continue

        try:
            data = date(ano, mes_num, int(dia_str))
        except (ValueError, OverflowError):
            continue

        try:
            valor = Decimal(valor_str.replace('.', '').replace(',', '.'))
        except InvalidOperation:
            continue

        desc_limpa = re.sub(r'\s+', ' ', desc).strip()
        tipo = 'ENTRADA' if 'pagamento' in desc_limpa.lower() else 'SAIDA'

        resultados.append({
            'data': data,
            'descricao': desc_limpa[:500],
            'valor': valor,
            'tipo': tipo,
        })

    return resultados


# Realocacao automatica entre "bolsos" do mesmo BTG (Conta Corrente <->
# Conta Remunerada) sempre aparece como DUAS linhas no extrato (valor
# igual, sinal oposto, mesma data) -- e rendimento automatico varrendo
# dinheiro pra aplicacao e de volta, efeito liquido ZERO na conta, nao e
# uma transacao externa de verdade. Sem filtrar aqui, essas duas linhas
# roubam o match da transacao real do mesmo dia/valor.
_DESCRICOES_INTERNAS_BTG = (
    'aplicação conta remunerada',
    'débito na conta corrente',
    'resgate conta remunerada',
    'crédito na conta corrente',
)


def parse_btg(texto: str, ano: int | None = None) -> list[dict]:
    """Parseia extrato do banco BTG (Manutencao #94).

    Formato real: "DD/MM/AAAA   DESCRICAO   VALOR   SALDO" -- duas colunas
    numericas por lancamento ("Entradas/Saidas" e "Saldo" acumulado). O
    regex captura o PRIMEIRO numero apos a descricao (valor da transacao)
    e absorve um segundo numero opcional no fim da linha (saldo), sem
    captura-lo -- o saldo nunca e usado como valor da transacao.

    RN-H02: linhas de realocacao interna entre Conta Corrente e Conta
    Remunerada (ver _DESCRICOES_INTERNAS_BTG) sao descartadas.

    Returns:
        Lista de dicts na mesma shape de parse_c6.
    """
    if ano is None:
        ano = datetime.now().year

    resultados = []
    padrao = re.compile(
        r'(\d{2}/\d{2}(?:/\d{2,4})?)\s+'
        r'(.+?)\s+'
        r'(-?R?\$?\s*[\d.,]+)'
        r'(?:\s+-?R?\$?\s*[\d.,]+)?\s*$'
    )

    for linha in texto.splitlines():
        linha = linha.strip()
        if not linha or any(k in linha for k in ['Saldo', 'Total', 'Data', 'Extrato']):
            continue
        if any(p in linha.lower() for p in _DESCRICOES_INTERNAS_BTG):
            continue
        m = padrao.search(linha)
        if m:
            data_str = m.group(1)
            desc = m.group(2).strip()
            valor_str = m.group(3)

            try:
                partes = data_str.split('/')
                dia, mes = int(partes[0]), int(partes[1])
                data = date(ano, mes, dia)
            except (ValueError, OverflowError, IndexError):
                continue

            try:
                val, tipo = _parse_valor(valor_str)
            except InvalidOperation:
                continue

            resultados.append({
                'data': data,
                'descricao': desc[:500],
                'valor': val,
                'tipo': tipo,
            })

    return resultados


def parse_nubank(texto: str, ano: int | None = None) -> list[dict]:
    """Stub — Nubank nao implementado. Retorna lista vazia."""
    return []


def parse_inter(texto: str, ano: int | None = None) -> list[dict]:
    """Stub — Inter nao implementado. Retorna lista vazia."""
    return []


def parse_caixa(texto: str, ano: int | None = None) -> list[dict]:
    """Stub — Caixa nao implementado. Retorna lista vazia."""
    return []


def parse_itau(texto: str, ano: int | None = None) -> list[dict]:
    """Stub — Itau nao implementado. Retorna lista vazia."""
    return []


_PARSERS = {
    'C6': parse_c6,
    'BTG': parse_btg,
    'NUBANK': parse_nubank,
    'INTER': parse_inter,
    'CAIXA': parse_caixa,
    'ITAU': parse_itau,
}


def get_parser(nome_conta: str):
    """Retorna a funcao parser correspondente ao nome da conta.

    A busca e feita por substring case-insensitive no nome da conta.
    `parse_c6_fatura` NAO entra neste dict (RF-H07): e selecionada
    explicitamente por `processar_extrato` quando `conta.tipo == 'CARTEIRA'`,
    nunca por busca de substring (o nome da conta cartao tambem contem
    "C6", cairia em parse_c6 por engano se entrasse aqui).

    Args:
        nome_conta: Nome da conta bancaria (ex: 'Conta C6 PJ').

    Returns:
        Funcao parser callable.

    Raises:
        ValueError: Se nenhum parser for encontrado para o nome da conta.
    """
    nome_upper = nome_conta.upper()
    for chave, parser in _PARSERS.items():
        if chave in nome_upper:
            return parser

    chaves_disponiveis = ', '.join(_PARSERS.keys())
    raise ValueError(
        f'Nenhum parser encontrado para a conta "{nome_conta}". '
        f'Bancos suportados: {chaves_disponiveis}.'
    )
