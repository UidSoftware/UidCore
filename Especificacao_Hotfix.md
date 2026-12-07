# Especificação — Hotfix Manutenção #95 — UidCore

**Sistema:** UidCore | **Caminho:** `/var/www/uidcore` | **Modo:** Hotfix (manual, Luiz Eduardo)
**Data:** 07/12/2026 | **Analista responsável pela especificação:** Analista (modo hotfix)

> Pipeline desta tarefa: Hotfix → Analista (esta especificação) → Planner → Forge → Sentinel → Pilot.
> Não há frontend envolvido (Loom fora desta tarefa) — o bug é 100% de validação no backend;
> a tela já envia a máscara, quem precisa aceitar é a API.

---

## 1. Contexto / causa raiz confirmada

`PessoaBase` (`backend/common/models.py:52-70`) e `Colaborador`
(`backend/rh/models.py:30`) guardam CPF/CNPJ **só com dígitos**:

| Campo | Model | max_length | null | unique |
|---|---|---|---|---|
| `Cliente.documento` / `Fornecedor.documento` | `PessoaBase` | 14 | `True` | `True` |
| `Cliente.cpf` / `Fornecedor.cpf` | `PessoaBase` | 11 | `False` (default `''`) | não |
| `Cliente.cnpj` / `Fornecedor.cnpj` | `PessoaBase` | 14 | `False` (default `''`) | não |
| `AcionistaCliente.cpf` / `AcionistaFornecedor.cpf` | próprios | 11 | `False` (default `''`) | não |
| `Colaborador.cpf` | `rh/models.py` | 11 | `True` | `True` |

A tela envia com máscara: CPF `529.982.247-25` (14 caracteres) e CNPJ
`11.222.333/0001-81` (18 caracteres) — maior que o `max_length` do banco.

Em DRF, a ordem de validação por campo é: **field-level** (`max_length`,
etc. — roda dentro de `field.run_validation()`) **antes** de
**serializer-level** (`validate_<campo>`, chamado só depois do field-level
passar). Isso está confirmado em `ClienteSerializer.validate_documento` e
`FornecedorSerializer.validate_documento` (`backend/clientes/serializers.py:53-57`
e `backend/fornecedores/serializers.py:37-41`), que já tiram a máscara —
mas tarde demais, porque são chamados **depois** do `max_length` já ter
rejeitado o valor. Resultado: cadastro com máscara falha com "Certifique-se
de que este campo não tenha mais de 11 caracteres", e **nenhum CPF/CNPJ
jamais foi salvo via tela** nesse formato.

A única forma de remover a máscara **antes** do `max_length` rodar é
sobrescrever `to_internal_value` no serializer (que recebe o payload cru,
antes de cada campo ser validado individualmente).

## 2. Material de referência (backup descartado — revisar, não aplicar às cegas)

- `/root/backups/uidcore-descartado-0911-20261207.patch` — contém o núcleo
  correto da ideia (`DocumentoSemMascaraMixin` em `to_internal_value` +
  `validate_cpf`/`validate_cnpj`), mas **está incompleto** frente ao pedido
  desta Manutenção:
  - não remove o `validate_documento` (re.sub) duplicado de
    `ClienteSerializer`/`FornecedorSerializer` (pedido item 3);
  - não toca em `backend/rh/serializers.py` (`ColaboradorSerializer`),
    que também tem `cpf` com máscara quebrando hoje (pedido item 2);
  - **tem uma lacuna de regra de negócio que esta especificação corrige**
    — ver RN-04 abaixo. Aplicar o patch literalmente reintroduziria um
    bug de constraint única.
- `/root/backups/uidcore-descartado-0911-20261207-novos.tgz` →
  `backend/common/test_documento_mascara.py` — 6 testes aproveitáveis
  (cliente PF/PJ, acionista, fornecedor, CPF inválido, CPF vazio).
  `backend/test_whitelist_pdv.py` **não faz parte deste hotfix — descartar,
  não commitar** (fora de escopo, veio misturado no tgz do backup).

## 3. RN-04 — achado da análise, não estava no pedido original (revisar com Forge)

`Cliente.documento` e `Colaborador.cpf` são `null=True, unique=True`. O
`validate_documento` atual converte string vazia em `None` de propósito
(`backend/clientes/serializers.py:53-56` e equivalente em fornecedores) —
**sem isso, dois cadastros com documento vazio gravam `''` duas vezes e
batem na constraint única** (`IntegrityError`), porque `''` não é `None`
para efeito de unicidade no Postgres.

Pedido item 3 diz para remover esse `validate_documento` "coberto pelo
mixin" — mas o mixin do patch de referência **só tira máscara, não
reproduz a conversão vazio→`None`**. Se o Forge remover o método e copiar
o mixin do backup literalmente, meses de cadastro sem documento (comum:
cliente PF que só tem CPF, ou nem isso) voltam a quebrar o primeiro
cadastro duplicado vazio — regressão silenciosa, sem teste do backup
cobrindo esse caso (o teste `test_cpf_vazio_continua_aceito` testa `cpf`,
que não é `unique`, não testa `documento` nem `Colaborador.cpf`).

**Decisão desta especificação:** o mixin não deve hardcodar o nome do
campo `documento` — deve perguntar ao próprio serializer se o campo
aceita `null` (`self.fields[campo].allow_null`, que o `ModelSerializer`
já preenche sozinho a partir de `null=True` do model) e, só então,
trocar string vazia por `None` após tirar a máscara. Isso cobre
`documento` (Cliente/Fornecedor) e `Colaborador.cpf` (também
`null=True, unique=True`) com a mesma linha de código, e **não** afeta
`cpf`/`cnpj` de Cliente/Fornecedor nem `AcionistaCliente/Fornecedor.cpf`
(esses não são `null=True` — ficam `''`, como já é hoje).

---

## 4. Requisitos Funcionais

```
RF01 - A API deve aceitar CPF/CNPJ com máscara nos campos documento/cpf/cnpj
       de Cliente, Fornecedor, AcionistaCliente, AcionistaFornecedor e
       Colaborador, persistindo só os dígitos.
RF02 - A API deve continuar rejeitando CPF/CNPJ com dígito verificador
       inválido, mascarado ou não, com mensagem clara no campo (cpf/cnpj).
RF03 - A API deve continuar aceitando CPF/CNPJ em branco nesses 5 cadastros
       (campo opcional/blank=True em todos os models envolvidos).
```

## 5. Regras de Negócio

```
RN01 - Tirar a máscara acontece em to_internal_value, antes do max_length
       nativo do DRF rodar (field-level roda antes de validate_<campo>).
RN02 - validate_cpf/validate_cnpj chamam validar_cpf/validar_cnpj de
       common/validators.py (dígito verificador) — mesma função já usada
       pelo validator do model em PessoaBase.documento, sem duplicar regra.
RN03 - CPF/CNPJ vazio continua aceito (não entra em validar_cpf/validar_cnpj
       se o valor, após tirar máscara, for string vazia).
RN04 - [achado nesta análise] Campo que aceita null=True (documento de
       Cliente/Fornecedor; cpf de Colaborador) grava None quando vazio,
       não string vazia — preserva a constraint unique já existente nesses
       3 campos. Campo que NÃO aceita null (cpf/cnpj de Cliente/Fornecedor,
       cpf de AcionistaCliente/Fornecedor) continua gravando '' como hoje.
```

---

## 6. Especificação backend — arquivo por arquivo

### 6.1 `backend/common/serializers.py` — novo mixin

**Antes (completo, 17 linhas):**
```python
from rest_framework import serializers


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
```

**Depois — adicionar (sem alterar `AuditFieldsMixin`):**
```python
import re

from rest_framework import serializers

from common.validators import validar_cnpj, validar_cpf


class AuditFieldsMixin(serializers.Serializer):
    ...  # inalterado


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
```

> Nota para o Forge: `DocumentoSemMascaraMixin` não herda
> `serializers.Serializer` (é mixin puro, cooperativo via `super()`) e
> **precisa vir antes** de `serializers.ModelSerializer` no MRO de quem
> o usa — por isso a ordem dos mixins nas classes abaixo importa.

### 6.2 `backend/clientes/serializers.py`

**Antes:**
```python
import re
from rest_framework import serializers
from common.serializers import AuditFieldsMixin
from .models import AcionistaCliente, Cliente, HistoricoCliente

...

class AcionistaClienteSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(source='pk', read_only=True)

    class Meta:
        model = AcionistaCliente
        fields = ['id', 'nome', 'email', 'cpf', 'telefone', 'whatsapp', 'principal', 'is_active', 'created_at']
        read_only_fields = ['created_at']


class ClienteSerializer(AuditFieldsMixin, serializers.ModelSerializer):
    ...
    def validate_documento(self, value):
        if value == '':
            return None
        if value:
            value = re.sub(r'\D', '', value)
        return value
```

**Depois:**
```python
from rest_framework import serializers
from common.serializers import AuditFieldsMixin, DocumentoSemMascaraMixin
from .models import AcionistaCliente, Cliente, HistoricoCliente

...

class AcionistaClienteSerializer(DocumentoSemMascaraMixin, serializers.ModelSerializer):
    id = serializers.IntegerField(source='pk', read_only=True)

    class Meta:
        model = AcionistaCliente
        fields = ['id', 'nome', 'email', 'cpf', 'telefone', 'whatsapp', 'principal', 'is_active', 'created_at']
        read_only_fields = ['created_at']


class ClienteSerializer(DocumentoSemMascaraMixin, AuditFieldsMixin, serializers.ModelSerializer):
    ...
    # validate_documento REMOVIDO — RN-04 (vazio→None para campo null=True)
    # agora é genérico no mixin; dígito verificador de documento já vem do
    # validator do model (PessoaBase.documento, validators=[validar_documento]),
    # que o ModelSerializer herda sozinho — não precisa de validate_documento
    # para isso.
```

- Remover `import re` do topo (deixa de ser usado neste arquivo).
- Remover o método `validate_documento` inteiro de `ClienteSerializer`.
- Acrescentar `DocumentoSemMascaraMixin` **primeiro** na lista de herança
  de `AcionistaClienteSerializer` e `ClienteSerializer`.

### 6.3 `backend/fornecedores/serializers.py`

Mesma mudança, espelhada:

**Antes:**
```python
import re
from rest_framework import serializers
from common.serializers import AuditFieldsMixin
from .models import AcionistaFornecedor, Fornecedor


class AcionistaFornecedorSerializer(serializers.ModelSerializer):
    ...

class FornecedorSerializer(AuditFieldsMixin, serializers.ModelSerializer):
    ...
    def validate_documento(self, value):
        if value == '':
            return None
        if value:
            value = re.sub(r'\D', '', value)
        return value
```

**Depois:**
```python
from rest_framework import serializers
from common.serializers import AuditFieldsMixin, DocumentoSemMascaraMixin
from .models import AcionistaFornecedor, Fornecedor


class AcionistaFornecedorSerializer(DocumentoSemMascaraMixin, serializers.ModelSerializer):
    ...

class FornecedorSerializer(DocumentoSemMascaraMixin, AuditFieldsMixin, serializers.ModelSerializer):
    ...
    # validate_documento REMOVIDO — mesma razão do item 6.2
```

- Remover `import re` do topo.
- Remover `validate_documento` de `FornecedorSerializer`.
- Acrescentar `DocumentoSemMascaraMixin` primeiro na herança das duas classes.

### 6.4 `backend/rh/serializers.py` — não está no backup, é novo nesta Manutenção

**Antes:**
```python
from rest_framework import serializers

from common.serializers import AuditFieldsMixin

from .models import Cargo, Colaborador, FolhaPagamento, RegistroFerias

...

class ColaboradorSerializer(AuditFieldsMixin, serializers.ModelSerializer):
    id           = serializers.IntegerField(source='pk', read_only=True)
    ...
```

**Depois:**
```python
from rest_framework import serializers

from common.serializers import AuditFieldsMixin, DocumentoSemMascaraMixin

from .models import Cargo, Colaborador, FolhaPagamento, RegistroFerias

...

class ColaboradorSerializer(DocumentoSemMascaraMixin, AuditFieldsMixin, serializers.ModelSerializer):
    id           = serializers.IntegerField(source='pk', read_only=True)
    ...
```

- `Colaborador.cpf` é `max_length=11, unique=True, null=True, blank=True`
  (`backend/rh/models.py:30`) — exatamente o caso do RN-04: mascarado
  hoje falha por `max_length`, e precisa continuar gravando `None` (não
  `''`) quando vazio por já ser `unique`.
- Nenhum outro campo de `Colaborador` muda. `Cargo`, `FolhaPagamento`,
  `RegistroFerias` não têm CPF/CNPJ — não entram no mixin.

---

## 7. Testes — `backend/common/test_documento_mascara.py` (novo)

Aproveitar os 6 casos do backup (
`/root/backups/uidcore-descartado-0911-20261207-novos.tgz`) **tal como
estão** — já cobrem RF01/RF02/RF03 para Cliente/Fornecedor/Acionista — e
adicionar o 7º caso exigido pelo pedido (item 4) cobrindo RH:

```
1. test_cliente_pf_cpf_mascarado        — CPF '529.982.247-25' → salva '52998224725'
2. test_cliente_pj_cnpj_mascarado       — CNPJ '11.222.333/0001-81' → salva '11222333000181'
3. test_cpf_invalido_recusado_com_mensagem — dígito verificador errado → 400, msg "inválido" em cpf
4. test_cpf_vazio_continua_aceito       — cpf='' → 201
5. test_acionista_cpf_mascarado         — CPF mascarado em AcionistaCliente → salva sem máscara
6. test_fornecedor_cnpj_mascarado       — CNPJ mascarado em Fornecedor → salva sem máscara
7. test_colaborador_cpf_mascarado (NOVO) — CPF mascarado em Colaborador (POST /api/v1/rh/colaboradores/
   ou endpoint equivalente — Forge confirma a rota exata em rh/urls.py) → 201, salva só dígitos
```

Caso 7, no mesmo estilo dos demais:
```python
def test_colaborador_cpf_mascarado(self):
    r = self.api.post('/api/v1/rh/colaboradores/', {
        'nome': 'Novo Colaborador', 'cpf': CPF_OK, 'regime': 'CLT',
    }, format='json')
    self.assertEqual(r.status_code, 201, r.data)
    self.assertEqual(Colaborador.objects.get(pk=r.data['id']).cpf, '52998224725')
```

> Recomendação (não bloqueante): acrescentar um 8º caso cobrindo RN-04
> diretamente — dois POSTs de `Cliente` com `documento=''` em sequência
> devem retornar 201 nos dois (hoje colidiria em `''` se o mixin não
> convertesse para `None`). O backup não tem esse caso porque a lacuna
> RN-04 não existia na versão dele.

**Descartar, não commitar:** `backend/test_whitelist_pdv.py` (vem no
mesmo `.tgz`, fora do escopo desta Manutenção #95).

---

## 8. Fora do escopo (Won't, nesta Manutenção)

```
- Qualquer mudança em frontend/tela de cadastro (a tela já envia a máscara
  certa — RF da Manutenção é só o backend aceitar).
- Qualquer mudança no formato de EXIBIÇÃO do documento (a API continua
  devolvendo só dígitos; reaplicar máscara na tela é responsabilidade do
  Loom, se for pedido separadamente).
- backend/test_whitelist_pdv.py e qualquer coisa relacionada a PDV/whitelist.
```

## 9. Riscos / dependências

```
- Risco principal já identificado e endereçado: RN-04 (ver seção 3) — se
  o Forge aplicar o mixin do backup literalmente (hardcoded em 'documento')
  em vez da versão genérica desta especificação (self.fields[campo].allow_null),
  Colaborador.cpf vazio duplicado quebra com IntegrityError em produção.
- MRO: DocumentoSemMascaraMixin precisa vir ANTES de AuditFieldsMixin e de
  serializers.ModelSerializer na lista de herança — checar isso em code
  review do Sentinel, não só rodar os testes felizes.
- Sem migration — nenhum model muda, só serializers. Nenhuma reconstrução
  de dado histórico necessária (o bug sempre IMPEDIU o salvamento mascarado;
  não existe registro em produção salvo errado por causa dele).
```

---

## 10. Passagem de bastão

```
✅ Especificação concluída — UidCore, Manutenção #95 (hotfix)
   tipo: bug (validação de API)
   RFs: 3 | RNs: 4 (1 achado nesta análise — RN-04, não estava no pedido original)
   Arquivos afetados: backend/common/serializers.py (novo mixin),
     backend/clientes/serializers.py, backend/fornecedores/serializers.py,
     backend/rh/serializers.py, backend/common/test_documento_mascara.py (novo)
   Backup de referência: parcialmente aproveitável — ver seção 2 e 3 para o
     que NÃO deve ser copiado às cegas.
➡️  Planner: rotear para Forge com esta especificação. Sem Loom (não há
    mudança de frontend). Sentinel deve conferir especificamente a RN-04
    (documento/cpf vazio duplicado não deve quebrar com IntegrityError) e
    a ordem do MRO dos mixins, além dos 7 testes unitários.
```
