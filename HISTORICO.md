# Histórico de execuções — uidcore

> Registro do Pilot após cada deploy, mais recente primeiro.
> NÃO é carregado automaticamente: consultar só quando precisar do
> contexto de uma Manutenção antiga (`grep -n "#<N>" HISTORICO.md`).

### [2026-12-22] — Cor de texto padrão no body (fora da esteira, autorização do Luiz)
- Commit: ebe6bc0 · CI ✅
- `body` não tinha cor de texto: todo texto sem classe ficava preto no tema escuro. Achado no LifeStyle (herdado daqui); agora gray-900 no claro e slate-200 no escuro. Validado no LifeStyle: 302 → 0 textos ilegíveis em 25 telas.

### [2026-12-07] — Manutenção #95 — CPF/CNPJ com máscara aceitos pela API (clientes, fornecedores, RH)
- Commits: `0045689` (feat: `DocumentoSemMascaraMixin`) + `96c9a03` (fix: CPFs válidos nos testes de `rh/tests.py`) · URL: https://uidcore.uidsoftware.com.br/ · Sentinel: APROVADO (679/679 testes, 8/8 critérios, 2ª rodada — 1ª reprovou por 3 fixtures de CPF inválido em `rh/tests.py`, corrigido e revalidado)
- O que mudou: novo `DocumentoSemMascaraMixin` (`common/serializers.py`) tira máscara em `to_internal_value` (antes do `max_length` do DRF rodar) e valida dígito verificador; aplicado em `ClienteSerializer`/`AcionistaClienteSerializer`, `FornecedorSerializer`/`AcionistaFornecedorSerializer` e `ColaboradorSerializer` (RH); `validate_documento` duplicado removido dos serializers de clientes/fornecedores
- RN-04 (achado do Analista, não estava no pedido original): campo `null=True` (`documento` de Cliente/Fornecedor, `cpf` de Colaborador) grava `None` quando vazio em vez de `''`, preservando a constraint `unique` — mixin usa `self.fields[campo].allow_null`, não hardcoda nome de campo
- Sem migration (nenhum model mudou) — só serializers + 8 testes novos (`common/test_documento_mascara.py`)
- CI/CD: GitHub Actions run 47773456999, sucesso (build cacheado, migrate sem pendências, collectstatic ok). `uidcore-backend-1` recriado e saudável (`/` → 200, `/admin/` → 302, mixin confirmado presente na imagem nova via `docker exec`)
- Gotcha para o próximo agente: a 1ª rodada do Sentinel reprovou porque a validação nova de dígito verificador em `Colaborador.cpf` (correta, pedida pelo RF02) expôs fixtures antigos de `rh/tests.py` com CPF sem dígito verificador válido — não é bug da feature, é teste desatualizado; sempre que adicionar validação de checksum a um campo já existente, checar fixtures de teste que usam esse campo em outros apps

### [2026-12-06] — Manutenção #94 — parsers de conciliação bancária leem PDFs reais
- Commit: `5cd5b2d` · URL: https://uidcore.uidsoftware.com.br/ · Sentinel: APROVADO (152 testes, 4/4 parsers validados contra PDFs reais)
- O que mudou: fix nos parsers de conciliação bancária (financeiro) para ler PDFs reais de extrato, em vez de formato simulado/mock
- CI/CD: GitHub Actions run 47623075682, sucesso. Container `uidcore-backend-1` recriado e saudável (`/admin/` → 302, imagem buildada no mesmo horário do push)
- Observação: havia mudanças não commitadas no working tree da VPS (serializers de clientes/fornecedores, Especificacao_Hotfix.md, testes novos) fora do escopo deste commit — não tocadas pelo Pilot, seguem pendentes para o próximo ciclo

### [2026-11-03] — Manutenção #92 — Profissional FK Colaborador (Agenda) + vagas em perform_update + campo canal (Compromisso)

**Contexto:** manutenção de backend+frontend no módulo Agendamento + RH —
`Agenda.profissional` deixou de ser texto livre e passou a ser FK real para
`rh.Colaborador` (com migração de dado dos registros existentes); controle
de vagas por horário movido para dentro do `perform_update` do fluxo de
agendamento; novo campo `canal` em `Compromisso` (origem do contato — ex.:
WhatsApp, telefone, presencial), com nova aba "Pendentes" no frontend
filtrando por canal.

**Tarefas executadas:**
- Backend (`agendamento`): `Agenda.profissional` convertido de `CharField`
  para FK de `rh.Colaborador`; migrations `0011_agenda_profissional_colaborador`
  (AddField nullable), `0012_migra_profissional_para_colaborador` (RunPython —
  backfill dos registros existentes, resolvendo/criando o Colaborador
  correspondente ao texto livre antigo) e `0013_agenda_remove_profissional_rename`
  (remove o campo texto antigo e renomeia a FK para `profissional`);
  `0014_compromisso_canal` (campo `Compromisso.canal`); vagas por horário
  verificadas dentro do `perform_update` (evita corrida entre leitura e
  escrita no mesmo request)
- Backend (`rh`): endpoint `colaboradores/opcoes/` para popular o select de
  profissional no frontend
- Frontend: seletor de profissional (Colaborador real, via `opcoes/`) na
  tela de Agendamento; aba "Pendentes" filtrando compromissos por `canal`
- Analista/Loom atualizaram `Especificacao_Hotfix.md` e
  `Especificacao_UI_Hotfix.md`

**Arquivos alterados:**
- backend/agendamento/, backend/rh/ (Agenda.profissional FK Colaborador,
  migrations 0011/0012/0013/0014, vagas em perform_update, endpoint
  colaboradores/opcoes/, campo canal — commit 75fa5a1)
- frontend/src/ (seletor de profissional real, vagas no compromisso, aba
  Pendentes por canal — commit 12deda6)
- Especificacao_Hotfix.md, Especificacao_UI_Hotfix.md (commit 780b95b)

**Commits:**
- 75fa5a1 — feat(agendamento+rh): profissional FK Colaborador + vagas perform_update + campo canal - Manutencao 92
- 12deda6 — feat(frontend): profissional do RH + vagas compromisso + aba Pendentes canal - Manutencao 92
- 780b95b — docs: atualiza specs - Manutencao 92 (profissional FK Colaborador + vagas compromisso + canal)

**Sentinel:**
- 649/649 testes Django passando (0 falhas)
- 8/8 critérios de aceite verificados
- npm run build limpo (2176 módulos)
- Status: APROVADO

**Deploy:**
- Data: 2026-11-03T08:02:21Z UTC (05:02:21 -03)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml) — run 41600337986, sucesso em 41s
- Push confirmado: 17c5a34..780b95b main -> main (3 commits: 75fa5a1 e 12deda6 já existiam localmente + 780b95b de docs desta execução)
- Container uidcore-backend-1 recriado: 2026-11-03T08:02:55Z (StartedAt confirmado via docker inspect, comparado contra baseline pré-deploy da Manutenção #91, 2026-11-03T03:25:25Z); gunicorn 3 workers up sem crash (log confirmado)
- Container uidcore-nginx-1 não recriado (sem mudança de infra nesta manutenção — esperado; StartedAt ainda 2026-10-28, herdado da Manutenção #71)
- Migrations `agendamento.0011_agenda_profissional_colaborador`, `0012_migra_profissional_para_colaborador`, `0013_agenda_remove_profissional_rename` e `0014_compromisso_canal` aplicadas em produção (showmigrations confirmado); `makemigrations --check --dry-run`: "No changes detected" — 0 pendências
- Frontend rebuildado: bundle novo `index-BbgA9gLV.js` (738 KB) + `index-DtNf8WId.css`, mtime 2026-11-03 08:02 UTC batendo exatamente com a recriação do backend; referenciado em `index.html`; bundle confirmado contendo a string "canal"
- Health check: HTTP 200 em https://uidcore.uidsoftware.com.br/; HTTP 401 em /api/v1/agendamento/horarios-disponiveis/ e /api/v1/rh/colaboradores/opcoes/ (esperado, requer auth — rotas confirmadas ativas)
- SystemD: Manutenção #92 marcada `feito=True` via `docker exec sytemd-backend-1 python manage.py disparar_hotfix --concluir 92`
- URL: https://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção

---

### [2026-11-03] — Manutenção #91 — Produto com tipo PRODUTO|SERVICO (cadastro de Serviço, sem baixa de estoque)

**Contexto:** Produtos ganha o conceito de `tipo` (PRODUTO ou SERVICO), para
que o cadastro passe a aceitar serviço (ex.: corte de cabelo, sessão,
consultoria) sem gerar movimento de estoque. Replicado no template UidCore a
partir da Manutenção #84 do fork LifeStyle (pedido do Luiz Eduardo,
29/10/2026), implementado de forma genérica (multi-nicho, sem nada
específico de estúdio), para todo fork novo já nascer com isso.

**Tarefas executadas:**
- Backend (`produtos`): campo `Produto.tipo` (choices `PRODUTO`|`SERVICO`,
  default `PRODUTO` — tudo que já existia virou `PRODUTO` automaticamente);
  migration `produtos.0008_produto_tipo_servico`; serializer e views com
  filtro por tipo
- Backend (`pdv`+`vendas`): serviço vendido no PDV ou adicionado em
  Orçamento/Pedido nunca gera `MovimentoEstoque` nem alerta de estoque
  mínimo — estoque só vale para `tipo=PRODUTO`
- Frontend: botão "+ Novo Item" (antes "+ Novo Produto") em `Produtos.jsx`,
  com seletor Produto/Serviço mudando os campos do form; abas de filtro
  Produtos | Serviços | Todos; badge "Serviço" no dropdown do PDV
  (`FrenteDeCaixa.jsx`) e na busca rápida de `Vendas.jsx`
- Analista/Loom atualizaram `Especificacao_Hotfix.md` e
  `Especificacao_UI_Hotfix.md` (já incluídos no commit de frontend)

**Arquivos alterados:**
- backend/produtos/ (campo tipo, migration 0008, serializer, views —
  commit eb9ec70)
- backend/pdv/, backend/vendas/ (serviço sem MovimentoEstoque — commit
  eb9ec70)
- frontend/src/pages/Produtos.jsx, Vendas.jsx, pdv/FrenteDeCaixa.jsx,
  pdv/components/CarrinhoItem.jsx (botão + Novo Item, abas, badges —
  commit a0fd340)
- Especificacao_Hotfix.md, Especificacao_UI_Hotfix.md (incluídos no commit
  a0fd340)

**Commits:**
- eb9ec70 — feat(produtos): tipo PRODUTO|SERVICO + sem estoque para servico - Manutencao 91
- a0fd340 — feat(frontend): tipo PRODUTO|SERVICO + filtro abas + PDV/Vendas vendem servico - Manutencao 91

**Sentinel:**
- 632/632 testes Django passando (0 falhas)
- 12/12 critérios de aceite atendidos
- Status: APROVADO

**Deploy:**
- Data: 2026-11-03T03:25:25Z UTC (00:25:25 -03)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml) — run 41572051198, sucesso em 37s
- Push confirmado: 17ac048..1a52fe4 main -> main (3 commits: eb9ec70 e a0fd340 já existiam localmente + 1a52fe4 de docs desta execução)
- Container uidcore-backend-1 recriado: 2026-11-03T03:25:25Z (StartedAt confirmado via docker inspect, comparado contra baseline pré-deploy da Manutenção #90, 2026-11-02T19:22:58Z); gunicorn 3 workers up sem crash (log confirmado)
- Container uidcore-nginx-1 não recriado (sem mudança de infra nesta manutenção — esperado; StartedAt ainda 2026-10-28, herdado da Manutenção #71)
- Migration `produtos.0008_produto_tipo_servico` aplicada em produção (showmigrations confirmado); `makemigrations --check --dry-run`: "No changes detected" — 0 pendências
- Campo `Produto.tipo` confirmado via shell: choices `[('PRODUTO', 'Produto'), ('SERVICO', 'Serviço')]`
- Frontend rebuildado: bundle novo `index-KfGixn9R.js` (736 KB) + `index-Dq4f-VdS.css`, mtime 2026-11-03 03:25 UTC batendo exatamente com a recriação do backend; referenciado em `index.html`; confirmado contendo as strings "SERVICO" e "Novo Item"
- Health check: HTTP 200 em https://uidcore.uidsoftware.com.br/; HTTP 401 em /api/v1/produtos/ e /api/v1/financeiro/dashboard/ (esperado, requer auth — rotas confirmadas ativas)
- SystemD: Manutenção #91 marcada `feito=True` via `docker exec sytemd-backend-1 python manage.py disparar_hotfix --concluir 91`
- URL: https://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção

---

### [2026-11-02] — Manutenção #90 — Campo cliente + preenchimento automático no form Nova Receita

**Contexto:** manutenção de backend+frontend no módulo Financeiro — form de
Nova Receita ganhou vínculo a `Cliente` com sugestão/preenchimento
automático (autocomplete), reduzindo digitação manual e amarrando a
Receita a um cadastro real de cliente.

**Tarefas executadas:**
- Backend (`financeiro`): campo `cliente` no form de Receita + endpoint de
  sugestão (`sugestao-cliente`) usado pelo autocomplete
- Frontend: campo cliente com busca/autocomplete e preenchimento
  automático dos dados relacionados no formulário de Nova Receita
- Analista/Brush atualizaram `Especificacao_Hotfix.md` e
  `Especificacao_UI_Hotfix.md`

**Arquivos alterados:**
- backend/financeiro/ (campo cliente + endpoint sugestao-cliente —
  commit f5622dd)
- frontend/src/ (campo cliente + preenchimento automático no form Nova
  Receita — commit 8158ece)
- Especificacao_Hotfix.md, Especificacao_UI_Hotfix.md (commit 2818d02)

**Commits:**
- f5622dd — feat(financeiro): campo cliente + sugestao-cliente no form Nova Receita - Manutencao 90
- 8158ece — feat(frontend): campo cliente + preenchimento automatico no form Nova Receita - Manutencao 90
- 2818d02 — docs: atualiza specs - Manutencao 90 (campo cliente + preenchimento automatico no form Nova Receita)

**Sentinel:**
- 611/611 testes Django passando (0 falhas)
- 13/13 critérios de aceite atendidos
- 0 migrations pendentes
- Status: APROVADO

**Deploy:**
- Data: 2026-11-02T19:22:58Z UTC (16:22:58 -03)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml) — run 41509316404, sucesso
- Push confirmado: 6783798..2818d02 main -> main (3 commits: f5622dd e 8158ece já existiam localmente + 2818d02 de docs desta execução)
- Container uidcore-backend-1 recriado: 2026-11-02T19:22:58Z (StartedAt confirmado via docker inspect, comparado contra baseline pré-deploy da Manutenção #89, 2026-11-02T07:17:28Z); gunicorn 3 workers up sem crash (log confirmado)
- Container uidcore-nginx-1 não recriado (sem mudança de infra nesta manutenção — esperado; StartedAt ainda 2026-10-28, herdado da Manutenção #71)
- `makemigrations --check --dry-run`: "No changes detected" — 0 pendências
- Frontend rebuildado: bundle novo `index-2gDUrRPK.js` (731 KB) + `index-Dq4f-VdS.css`, mtime 2026-11-02 19:22 UTC batendo exatamente com a recriação do backend; referenciado em `index.html`; confirmado contendo a string "sugestao-cliente"
- Health check: HTTP 200 em https://uidcore.uidsoftware.com.br/; HTTP 401 em /api/v1/financeiro/dashboard/ e /api/v1/financeiro/receitas/ (esperado, requer auth — rotas confirmadas ativas)
- SystemD: Manutenção #90 marcada `feito=True` via `docker exec sytemd-backend-1 python manage.py disparar_hotfix --concluir 90`
- URL: https://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção

---

### [2026-11-02] — Manutenção #89 — Despesa.fornecedor_fk + subcategoria + desconto_tipo/percentual

**Contexto:** manutenção de backend+frontend no módulo Financeiro — vínculo
real de `Despesa` a `Fornecedor` (antes só texto livre), uso de
subcategoria (herdada da hierarquia de `Categoria` introduzida na
Manutenção #88) e tipo de desconto configurável (valor fixo ou percentual)
no lançamento.

**Tarefas executadas:**
- Backend (`financeiro`): `Despesa.fornecedor_fk` (FK para
  `fornecedores.Fornecedor`, nullable); `Despesa.subcategoria` (FK para
  `Categoria`, usando a hierarquia pai/subcategoria da Manutenção #88);
  `desconto_tipo`/`desconto_percentual` no lançamento; migrations
  `financeiro.0014_despesa_fornecedor_fk` (AddField) e
  `financeiro.0015_despesa_fornecedor_fk_backfill` (RunPython — backfill
  dos registros existentes)
- Frontend: busca de fornecedor (autocomplete) no formulário de Despesa;
  seletor de subcategoria dependente da categoria escolhida; campo de
  desconto com alternância valor fixo/percentual calculado ao vivo

**Arquivos alterados:**
- backend/financeiro/ (Despesa.fornecedor_fk, Despesa.subcategoria,
  desconto_tipo/desconto_percentual, migrations 0014 e 0015 — commit
  f777806)
- frontend/src/ (busca de fornecedor, subcategoria, desconto tipo/pct —
  commit ca25b58)

**Commits:**
- f777806 — feat(financeiro): fornecedor_fk + subcategoria + desconto_tipo/percentual - Manutencao 89
- ca25b58 — feat(frontend): fornecedor busca + subcategoria + desconto tipo/pct - Manutencao 89

**Sentinel:**
- 594/594 testes Django passando (0 falhas)
- 15/15 critérios de aceite atendidos
- Status: APROVADO

**Deploy:**
- Data: 2026-11-02T07:17:28Z UTC (04:17:28 -03)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml) — run 41405274867, sucesso em 37s
- Push confirmado: 62f049e..ca25b58 main -> main (2 commits: f777806 e ca25b58, ambos de código, já existiam localmente prontos antes desta execução do Pilot)
- Container uidcore-backend-1 recriado: 2026-11-02T07:17:28Z (StartedAt confirmado via docker inspect, comparado contra baseline pré-deploy da Manutenção #88, 2026-11-01T15:26:14Z); gunicorn 3 workers up sem crash (log confirmado)
- Container uidcore-nginx-1 não recriado (sem mudança de infra nesta manutenção — esperado; StartedAt ainda 2026-10-28, herdado da Manutenção #71)
- Migrations `financeiro.0014_despesa_fornecedor_fk` e `financeiro.0015_despesa_fornecedor_fk_backfill` aplicadas em produção (showmigrations confirmado); `makemigrations --check --dry-run`: "No changes detected" — 0 pendências
- Frontend rebuildado: bundle novo `index-CqjCWDww.js` (723 KB), mtime 2026-11-02 07:17 UTC batendo exatamente com a recriação do backend; referenciado em `index.html`; confirmado contendo as strings "fornecedor_fk" e "subcategoria"
- Health check: HTTP 200 em https://uidcore.uidsoftware.com.br/; HTTP 401 em /api/v1/financeiro/despesas/ (esperado, requer auth — rota confirmada ativa)
- SystemD: Manutenção #89 marcada `feito=True` via `docker exec sytemd-backend-1 python manage.py disparar_hotfix --concluir 89`
- URL: https://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção

---

### [2026-11-01] — Manutenção #88 — Categoria com pai/subcategoria + carregar_categorias_padrao

**Contexto:** `Categoria` (Financeiro) ganha hierarquia de 1 nível (pai →
subcategorias) e um management command de carga inicial idempotente,
pensado para novo fork/cliente nascer com um conjunto padrão de
categorias de Receita/Despesa sem precisar cadastrar manualmente. Até
esta manutenção o campo `categoria` existia em `Receita`/`Despesa`/`Plano`
mas nunca era exposto no formulário de criação/edição, e não existia tela
própria de Categorias.

**Tarefas executadas:**
- Backend (`financeiro`): `Categoria.pai` (FK nullable para `self`,
  `on_delete=PROTECT`, `related_name='subcategorias'`); migration
  `financeiro.0013_categoria_pai` (`AddField`, sem `RunPython`);
  `perform_destroy` custom em `CategoriaViewSet` — soft delete bloqueado
  se houver subcategoria ativa ou uso em `Plano`/`Receita`/`Despesa`
  (`is_active=True`), retornando 400 com mensagem clara; management
  command `carregar_categorias_padrao` (idempotente via `get_or_create`
  por `(nome, tipo, pai)`, nunca sobrescreve registro editado
  manualmente, suporta `--dry-run`)
- Frontend: nova aba/tela **Financeiro → Categorias** (Card + Modal,
  hierarquia visual pai→subcategorias, CRUD completo, filtro por tipo,
  ativar/desativar); atalho "+ Nova categoria" nos forms de Plano,
  Receita e Despesa
- Analista/Loom atualizaram `Especificacao_Hotfix.md` e
  `Especificacao_UI_Hotfix.md` (já commitados junto do código, dentro do
  commit de frontend — nada pendente para o Pilot commitar)

**Arquivos alterados:**
- backend/financeiro/ (Categoria.pai, migration 0013_categoria_pai,
  perform_destroy custom, management command carregar_categorias_padrao
  — commit a98b859)
- frontend/src/ (tela Categorias + campo categoria em Receita/Despesa/
  Plano — commit 46624fb)
- Especificacao_Hotfix.md, Especificacao_UI_Hotfix.md (já incluídos no
  commit 46624fb)

**Commits:**
- a98b859 — feat(financeiro): categoria com pai + subcategoria + carregar_categorias_padrao - Manutencao 88
- 46624fb — feat(frontend): tela Categorias + campo categoria em Receita/Despesa/Plano - Manutencao 88

**Sentinel:**
- 575/575 testes Django passando (0 falhas)
- 10/10 critérios de aceite verificados, incluindo CA-04 (comando rodado
  2x sem duplicar)
- 0 migrations pendentes
- Status: APROVADO

**Deploy:**
- Data: 2026-11-01T15:26:14Z UTC (12:26:14 -03)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml) — run 41321181631, sucesso
- Push confirmado: 922d93c..46624fb main -> main (os 2 commits de código já existiam localmente, prontos antes desta execução do Pilot; specs já estavam dentro do commit 46624fb, nada adicional para commitar)
- Container uidcore-backend-1 recriado: 2026-11-01T15:26:14Z (StartedAt confirmado via docker inspect, comparado contra baseline pré-deploy anterior — Manutenção #87, 2026-10-30T07:14:57Z); gunicorn 3 workers up sem crash (log confirmado)
- Container uidcore-nginx-1 não recriado (sem mudança de infra nesta manutenção — esperado; StartedAt ainda 2026-10-28, herdado da Manutenção #71)
- Migration `financeiro.0013_categoria_pai` aplicada em produção (showmigrations confirmado); `makemigrations --check --dry-run`: "No changes detected" — 0 pendências
- Management command `carregar_categorias_padrao` executado pelo Pilot após o deploy (conforme RF-07/spec — "comando é chamado manualmente pelo Pilot após o deploy, não é migration de dado automática"): `--dry-run` confirmou 15 categorias a criar; execução real criou as 15 (4 ENTRADA, 9 SAIDA sem pai, 2 SAIDA com pai=Combustível: Carro e Moto); rodado uma 2ª vez para confirmar idempotência (RN-05) — 0 criadas, 15 já existiam, nenhuma duplicata
- Frontend rebuildado: bundle novo `index-BaURz8E3.js` (713 KB) + `index-DXx1wQGW.css`, mtime 2026-11-01 15:26 UTC batendo exatamente com a recriação do backend; referenciado em `index.html`; confirmado contendo string "Categoria"
- Health check: HTTP 200 em https://uidcore.uidsoftware.com.br/; HTTP 401 em /api/v1/financeiro/categorias/ (esperado, requer auth — rota confirmada ativa) e /api/v1/financeiro/dashboard/ (esperado)
- SystemD: Manutenção #88 marcada `feito=True` via `docker exec sytemd-backend-1 python manage.py disparar_hotfix --concluir 88`
- URL: https://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção

---

### [2026-10-30] — Manutenção #87 — APP_NAME configurável via .env

**Contexto:** centraliza o nome do sistema em variável de ambiente, em vez
de "UidCore" hardcoded em múltiplos pontos (e-mails, admin Django, PDFs/
relatórios no backend; título, manifest/PWA no frontend) — prepara o núcleo
para forks com nome próprio sem precisar tocar em código.

**Tarefas executadas:**
- Backend: `APP_NAME = config('APP_NAME', default='UidCore')` em
  `backend/core/settings.py`, consumido em e-mails, admin Django e
  PDFs/relatórios
- Frontend: `VITE_APP_NAME` lido via `import.meta.env`, com fallback
  `'UidCore'`; `frontend/.env.example` documentando a variável; manifest/PWA
  também passou a usar `VITE_APP_NAME`
- Analista/Brush atualizaram `Especificacao_Hotfix.md` e
  `Especificacao_UI_Hotfix.md`

**Arquivos alterados:**
- backend/core/settings.py (+ pontos de consumo de APP_NAME em e-mails,
  admin, PDFs/relatórios — commit e96646e)
- frontend/ (VITE_APP_NAME com fallback 'UidCore', manifest/PWA,
  .env.example — commit b30eabf)
- Especificacao_Hotfix.md, Especificacao_UI_Hotfix.md (commit 0e9fd7c)

**Commits:**
- e96646e — feat(backend): APP_NAME configuravel via .env - Manutencao 87
- b30eabf — feat(frontend): VITE_APP_NAME configuravel via .env - Manutencao 87
- 0e9fd7c — docs: atualiza specs - Manutencao 87 (APP_NAME configuravel via .env)

**Sentinel:**
- 562/562 testes Django passando (0 falhas)
- 10/10 critérios de aceite verificados
- Build frontend: 2175 módulos, 0 erros
- 0 migrations pendentes
- Status: APROVADO

**Deploy:**
- Data: 2026-10-30T07:14:57Z UTC (04:14 -03)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml) — run 41018856465, sucesso em 38s
- Push confirmado: f8def38..0e9fd7c main -> main (3 commits: e96646e e b30eabf já existiam localmente + 0e9fd7c de docs desta execução)
- Nota: a run anterior (40996880201, commit f8def38 "DRE por competencia") havia falhado com "fatal: Need to specify how to reconcile divergent branches" no `git pull origin main` da VPS — estado já estava consistente (fast-forward limpo) no início desta execução, sem necessidade de intervenção; a run desta Manutenção #87 (que inclui o mesmo commit f8def38 na cadeia) completou sem erro
- Container uidcore-backend-1 recriado: 2026-10-30T07:14:57Z (StartedAt confirmado via docker inspect); gunicorn 3 workers up sem crash (log confirmado)
- `makemigrations --check --dry-run`: "No changes detected" — 0 pendências (esperado, sem migration nesta manutenção)
- `APP_NAME` confirmado via Django shell: `settings.APP_NAME` → `"UidCore"` (fallback default, variável não setada no `.env.prod` — comportamento esperado e correto)
- Frontend rebuildado: bundle novo `index-BW5gNJFL.js` (686 KB), mtime 2026-10-30 07:14 UTC batendo exatamente com a recriação do backend; referenciado em `index.html`; confirmado contendo string "UidCore" (fallback do `VITE_APP_NAME`)
- Health check: HTTP 200 em https://uidcore.uidsoftware.com.br/; HTTP 401 em /api/v1/financeiro/dashboard/ (esperado, requer auth)
- SystemD: Manutenção #87 marcada `feito=True` via `docker exec sytemd-backend-1 python manage.py disparar_hotfix --concluir 87`
- URL: https://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção

---

### [2026-10-29] — Manutenção #72 — Foto de perfil do usuário

**Contexto:** adiciona foto de perfil ao usuário (avatar), aproveitando a
infraestrutura de media persistente e storage configurável introduzida na
Manutenção #71 (volume `uidcore_media_volume` + `STORAGE_BACKEND`) — nenhum
trabalho de infra novo foi necessário, só o campo e os endpoints.

**Tarefas executadas:**
- Backend (`accounts`+`common`+`portal`): `User.foto` (ImageField,
  `avatars/<uuid>.webp`); migration `accounts.0006_user_foto`; helper
  `processar_foto()` em `common/` (Pillow — redimensiona para 256x256,
  converte para WebP, remove metadados EXIF); endpoints
  `POST`/`DELETE /api/v1/accounts/me/foto/` (`FotoPerfilView`, registrada em
  `backend/accounts/urls.py`); exportação LGPD (Manutenção #66) passou a
  incluir `foto_url` no payload do titular
- Frontend: `Avatar.jsx` (exibe foto quando existe, senão iniciais do nome);
  `Header` passou a usar `Avatar`; modal "Alterar foto" com preview antes de
  salvar; coluna de avatar na tela de Usuários
- Analista/Brush atualizaram `Especificacao_Hotfix.md` e
  `Especificacao_UI_Hotfix.md`

**Nota de rota (mesmo padrão da Manutenção #44):** o briefing desta
manutenção citava `/api/v1/auth/me/foto/` como path a validar — rota real
confirmada é **`/api/v1/accounts/me/foto/`** (`FotoPerfilView` registrada
dentro de `accounts.urls`, montada sob o prefixo `api/v1/accounts/` em
`backend/core/urls.py`, mesmo padrão de `/api/v1/accounts/usuarios/` já
documentado). `/api/v1/auth/me/foto/` retorna 404 (rota inexistente, não é
falha da feature); `/api/v1/accounts/me/foto/` retorna 401 sem token
(esperado, requer auth — rota nova confirmada ativa).

**Arquivos alterados:**
- backend/accounts/, backend/common/, backend/portal/ (User.foto,
  processar_foto(), FotoPerfilView, migration accounts.0006_user_foto,
  foto_url na exportação LGPD — commit cba6463)
- frontend/src/ (Avatar.jsx, Header com Avatar, modal Alterar foto, coluna
  avatar em Usuários — commit 3d0fe99)
- Especificacao_Hotfix.md, Especificacao_UI_Hotfix.md (commit 79538e1)

**Commits:**
- cba6463 — feat(accounts+common+portal): foto de perfil - Manutencao 72
- 3d0fe99 — feat(frontend): Avatar.jsx + modal alterar foto + coluna avatar em Usuarios - Manutencao 72
- 79538e1 — docs: atualiza specs - Manutencao 72 (foto de perfil do usuario)

**Sentinel:**
- 556/556 testes Django passando (0 falhas)
- 11/11 critérios de aceite verificados
- Build frontend: 2174 módulos, 0 erros
- 0 migrations pendentes
- Status: APROVADO

**Deploy:**
- Data: 2026-10-29T03:19:24Z UTC (00:19 -03)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml) — run 40811484451, sucesso
- Push confirmado: 6efcea4..79538e1 main -> main (3 commits: cba6463 e 3d0fe99 já existiam localmente + 79538e1 de docs desta execução)
- Container uidcore-backend-1 recriado: 2026-10-29T03:19:43Z (StartedAt confirmado via docker inspect, comparado contra baseline pré-deploy de 2026-10-28T07:32:48Z); gunicorn 3 workers up sem crash (log confirmado)
- Migration accounts.0006_user_foto aplicada em produção (showmigrations confirmado); `makemigrations --check --dry-run`: "No changes detected" — 0 pendências
- Pillow confirmado presente e funcional no container: `pip show Pillow` → 10.4.0
- Volume `uidcore_media_volume` confirmado montado `rw` em `/app/media` no backend (herdado da Manutenção #71, sem mudança nesta execução) — foto de perfil grava automaticamente nele
- `nginx -t` dentro do container: "syntax is ok" / "test is successful"
- Health check: HTTP 200 em https://uidcore.uidsoftware.com.br/; HTTP 401 em /api/v1/financeiro/dashboard/ (esperado, requer auth); HTTP 401 em /api/v1/accounts/me/foto/ (esperado, requer auth — rota nova confirmada ativa, ver nota de rota acima); HTTP 404 em /api/v1/auth/me/foto/ (path citado no briefing não existe — rota real é /api/v1/accounts/me/foto/)
- SystemD: Manutenção #72 marcada `feito=True` via `docker exec sytemd-backend-1 python manage.py disparar_hotfix --concluir 72`
- URL: https://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção

---

### [2026-10-28] — Manutenção #71 — Media persistente (volume Docker) + STORAGE_BACKEND configurável (local/S3)

**Contexto:** até esta manutenção, `/app/media` do backend vivia só na camada
gravável do container (nunca num volume Docker nomeado) — qualquer recriação
do container (deploy normal via CI/CD) apagava silenciosamente comprovantes e
documentos administrativos já enviados por cliente real. Esta manutenção
introduz volume Docker nomeado para `/app/media` e um backend de storage
configurável por `.env` (local, padrão; ou S3-compatível), sem precisar
tocar em `settings.py` para trocar.

**Achado crítico pré-deploy (Pilot, antes de qualquer `git push`):** o
Sentinel havia confirmado `backend/media/` **no host/repo** com 0 arquivos
(resíduos de teste limpos), mas isso não significava que a produção estivesse
vazia — o container `uidcore-backend-1` rodando (imagem antiga, sem volume
nenhum para `/app/media`) tinha **338 arquivos reais de cliente**
(`comprovantes/` + `docs/`) gravados só na camada do container, prontos para
serem perdidos no próximo `docker compose up` que recriasse o backend. Pilot
extraiu tudo via `docker cp uidcore-backend-1:/app/media/. /tmp/...` **antes**
do `git push`, confirmou a contagem (338) e só então seguiu com o deploy.

**Tarefas executadas:**
- Backend: `Pillow` e `django-storages[s3]` adicionados ao `requirements.txt`; `settings.py` com `STORAGE_BACKEND=local` (padrão) ou `s3`, lido do `.env`
- Infra: `docker-compose.prod.yml` — novo volume nomeado `media_volume`, montado em `/app/media` no backend (rw) e `/media` no nginx (ro); `nginx/nginx.conf` com `location /media/ { alias /media/; }`
- `backend/.dockerignore` criado (exclui `media/` do contexto de build — evita reintroduzir arquivo de teste na imagem)
- Testes: passaram a usar `MEDIA_ROOT` temporário (sem resíduo em disco)
- `.env.prod`: `STORAGE_BACKEND=local` confirmado presente

**Procedimento de migração de dado real executado pelo Pilot (fora do código, direto na VPS):**
1. `docker cp uidcore-backend-1:/app/media/. /tmp/uidcore_media_backup_m71/` — backup dos 338 arquivos reais da imagem antiga (container sem volume) ANTES do push
2. `git push origin main` → CI/CD (run 40650751402, sucesso em 18s) → `docker compose up -d` recriou `backend`+`nginx` com o volume `uidcore_media_volume` novo (nasceu vazio, como esperado — volume novo não herda a camada antiga do container)
3. `docker cp /tmp/uidcore_media_backup_m71/. uidcore-backend-1:/app/media/` — restaurado o backup dentro do volume novo já montado no container recriado
4. Conferido: 338 arquivos no volume novo (contagem idêntica ao backup); md5 de amostra idêntico entre backup e volume; backup temporário em `/tmp` removido só depois dessa confirmação

**Arquivos alterados:**
- backend/requirements.txt, backend/core/settings.py, backend/.dockerignore (commit 8d81298)
- docker-compose.prod.yml, nginx/nginx.conf (commit 8d81298)
- CLAUDE.md (este registro — commit a seguir)

**Commits:**
- 8d81298 — feat(infra+backend): media persistente + STORAGE_BACKEND configuravel - Manutencao 71

**Sentinel:**
- 533/533 testes Django passando (0 falhas), 10/10 critérios de aceite verificados
- Status: APROVADO

**Deploy:**
- Data: 2026-10-28T07:32:36Z UTC (04:32 -03)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml) — run 40650751402, sucesso em 18s
- Container `uidcore-backend-1` recriado: 2026-10-28 07:32:46 -03; `uidcore-nginx-1` recriado: 2026-10-28 07:32:47 -03; gunicorn 3 workers up sem crash (log confirmado)
- Volume Docker real confirmado: **`uidcore_media_volume`** (`docker volume ls`), montado `rw` em `/app/media` no backend e `ro` em `/media` no nginx (`docker inspect --format '{{json .Mounts}}'` confirmado nos dois containers)
- `nginx -t` dentro do container: "syntax is ok" / "test is successful"
- Migração de dado real: 338 arquivos (comprovantes + docs) restaurados no volume novo — ver procedimento acima; 0 arquivo perdido
- `STORAGE_BACKEND=local` confirmado carregado no container (`docker exec ... env`)
- Health check: HTTP 200 em https://uidcore.uidsoftware.com.br/; HTTP 401 em /api/v1/financeiro/dashboard/ (esperado, requer auth); `GET /media/comprovantes/<arquivo real>` → HTTP 200 com `Content-Type: application/pdf` (não `text/html` — confirma que o nginx está servindo o volume, não um fallback de SPA/404)
- Procedimento de migração local→bucket (S3) documentado na seção "Armazenamento de mídia" acima — nome do volume usado nesta execução (`uidcore_media_volume`) confirmado idêntico ao exemplo já documentado
- Todo novo `FileField`/`ImageField` futuro herda persistência e storage configurável automaticamente — nenhum trabalho de infra a repetir
- SystemD: Manutenção #71 marcada `feito=True` via `docker exec sytemd-backend-1 python manage.py disparar_hotfix --concluir 71`
- URL: https://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção / ✅ Dado real de cliente preservado (338/338 arquivos)

---

### [2026-10-24] — Manutenção #69 — Upgrade Django 4.2 LTS → 5.2 LTS + dependências pinadas

**Contexto:** manutenção 100% backend/infra, sem tela/endpoint/model/migration nova — atualização de framework e pinagem de dependências transitivas para a próxima LTS do Django.

**Tarefas executadas:**
- `backend/requirements.txt`: Django 4.2.30 → 5.2.18 (LTS); djangorestframework 3.17.2 → 3.18.0; djangorestframework-simplejwt mantido em 5.5.1; django-cors-headers mantido em 4.9.0; django-filter pinado em 25.1. Demais dependências (psycopg2-binary, python-decouple, gunicorn, pikepdf, weasyprint) sem mudança.
- Analista atualizou `Especificacao_Hotfix.md`.

**Arquivos alterados:**
- backend/requirements.txt (upgrade Django 4.2→5.2 LTS + pins — commit eafbca6)
- Especificacao_Hotfix.md (commit 937d190)

**Commits:**
- eafbca6 — feat(infra): upgrade Django 4.2->5.2 LTS + dependencias pinadas - Manutencao 69
- 937d190 — docs: atualiza specs - Manutencao 69 (upgrade Django 4.2->5.2 LTS)

**Sentinel:**
- 533/533 testes Django passando (0 falhas), suite completa com `-W default::DeprecationWarning`
- `pip show` confirmado em ambiente isolado: Django 5.2.18, DRF 3.18.0, simplejwt 5.5.1, cors-headers 4.9.0, django-filter 25.1
- `makemigrations --check --dry-run`: "No changes detected" — 0 migrations de ruído
- Login JWT (200 com tokens), senha errada (401), endpoint protegido sem token (401) — todos confirmados
- WeasyPrint e pikepdf confirmados funcionais via endpoint real `/api/v1/clientes/{id}/exportar/?formato=pdf` (LGPD, Manutenção #66): PDF válido gerado (15277 bytes)
- Nota não bloqueante: o `DeprecationWarning` esperado para `unique_together` (RN-02 da spec) não apareceu no log — inspeção do código-fonte do Django 5.2.18 confirmou que `unique_together` não está marcado com nenhum `RemovedInDjangoXXWarning` nessa versão; premissa da spec sobre esse warning está desatualizada (0 impacto funcional, recomendado à Analista corrigir em spec futura)
- 0 uso de `@skip`/`@unittest.skip`/`xfail` no projeto (grep completo)
- Status: APROVADO — 10/10 critérios de aceite atendidos

**Deploy:**
- Data: 2026-10-24T07:25:47Z UTC (04:25 -03)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml) — run 40074068031, sucesso
- Push confirmado: 2b61ea4..937d190 main -> main (2 commits: eafbca6 já existia localmente + 937d190 de docs desta execução)
- Container uidcore-backend-1 recriado: 2026-10-24T07:25:47Z (StartedAt confirmado via docker inspect, comparado contra baseline pré-deploy de 2026-10-24T02:48:30Z, que ainda reportava Django 4.2.30); gunicorn 3 workers up sem crash (log confirmado)
- Versão confirmada em produção via `pip show` dentro do container: Django 5.2.18, djangorestframework 3.18.0, djangorestframework-simplejwt 5.5.1, django-cors-headers 4.9.0, django-filter 25.1
- Migrations: 0 pendentes pós-deploy (`makemigrations --check --dry-run` → "No changes detected"; nenhuma migration nova nesta manutenção)
- Health check: HTTP 200 em https://uidcore.uidsoftware.com.br/, HTTP 401 em /api/v1/financeiro/dashboard/ e /api/v1/clientes/ (esperado, requer auth)
- SystemD: Manutenção #69 marcada `feito=True` via `docker exec sytemd-backend-1 python manage.py disparar_hotfix --concluir 69`
- URL: https://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção

---

### [2026-10-13] — Manutenção #66 [NUCLEO 5/5] — LGPD: exportar dados do titular + anonimizar

**Contexto:** quinta e última fase de um pacote de 5 fases de melhoria de núcleo (fases 1 a 4 nas Manutenções #62-65 acima). Fecha o pacote [NUCLEO] completo. Introduz conformidade LGPD no núcleo: exportação dos dados do titular (JSON ou PDF, agregando Cliente + Receitas vinculadas no financeiro) e anonimização do cadastro, com guarda-corpo que exige exportação prévia antes de anonimizar (RN-02) e confirmação explícita (`confirmo: true`). Lançamentos financeiros já vinculados ao cliente permanecem intactos após anonimização (guarda legal LGPD art. 16, I).

**Tarefas executadas:**
- Backend (`common`): novo model `ExportacaoTitular` (registro de cada exportação: cliente, formato, conteúdo_resumo, usuário, timestamp) — migration `common.0001_initial`
- Backend (`clientes`): campos `anonimizado`, `anonimizado_em`, `anonimizado_por` no model `Cliente` — migration `clientes.0008_cliente_anonimizado_cliente_anonimizado_em_and_more`; actions `exportar/` (JSON ou PDF via WeasyPrint) e `anonimizar/` (exige exportação prévia + `confirmo=true`) no `ClienteViewSet`, `permission_classes=[IsAdmin]` (tem_acesso_total)
- Backend (`financeiro`+`vendas`+`pdv`+`agendamento`+`portal`+`assinaturas`): cada app expôs ao `common` os dados do titular vinculados ao cliente (ex.: Receitas no financeiro) para agregação no payload de exportação, sem duplicar lógica de serialização
- Frontend: nova aba "Exportar dados" (botões JSON/PDF) + botão "Anonimizar titular" com fluxo de confirmação na ficha do Cliente
- Analista/Brush atualizaram `Especificacao_Hotfix.md` e `Especificacao_UI_Hotfix.md`
- `backend/test_whitelist_pdv.py` (resíduo vazio da Manutenção #22) ignorado, conforme instrução — segue untracked

**Arquivos alterados:**
- backend/common/, backend/clientes/, backend/financeiro/, backend/vendas/, backend/pdv/, backend/agendamento/, backend/portal/, backend/assinaturas/ (ExportacaoTitular, campos anonimização, actions exportar/anonimizar, migrations common.0001_initial e clientes.0008 — commit 5fa2591)
- frontend/src/ (aba Exportar dados + Anonimizar titular na ficha do Cliente — commit 7c9f78f)
- Especificacao_Hotfix.md, Especificacao_UI_Hotfix.md (commit 8c68d2e)

**Commits:**
- 5fa2591 — feat(common+clientes+financeiro+vendas+pdv+agendamento+portal+assinaturas): LGPD exportar/anonimizar titular - Manutencao 66 [NUCLEO 5/5]
- 7c9f78f — feat(frontend): LGPD aba Exportar dados + Anonimizar titular na ficha do Cliente - Manutencao 66 [NUCLEO 5/5]
- 8c68d2e — docs: atualiza specs - Manutencao 66 [NUCLEO 5/5] (LGPD exportar/anonimizar titular)

**Sentinel:**
- 533/533 testes Django passando (0 falhas)
- 8/8 critérios de aceite atendidos via API real (JWT real, usuário ADMIN real, cliente de teste real com Receita vinculada): exportar JSON (CA-01), exportar PDF via WeasyPrint real (CA-02, 15973 bytes confirmados), ExportacaoTitular persistido no banco (CA-03), bloqueio de anonimizar sem exportação prévia (CA-04), bloqueio sem confirmação explícita (CA-05), anonimização efetiva com nome/cpf/telefone/email limpos (CA-06), busca por dados originais retornando 0 resultados pós-anonimização (CA-07), Receita vinculada preservada intacta pós-anonimização — guarda legal LGPD art. 16, I (CA-08)
- 401 sem token, 403 para perfil OPERACIONAL em exportar/anonimizar (IsAdmin confirmado)
- 0 migrations pendentes (`makemigrations --check --dry-run`)
- Build frontend limpo: 2173 módulos, 0 erros
- Status: APROVADO

**Deploy:**
- Data: 2026-10-13T11:46:40Z UTC (08:46 -03)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml) — run 38392492452, sucesso em 43s
- Push confirmado: ccee552..8c68d2e main -> main (3 commits: 5fa2591 e 7c9f78f já existiam localmente + 8c68d2e de docs desta execução)
- Container uidcore-backend-1 recriado: 2026-10-13T11:46:40Z (StartedAt confirmado via docker inspect, comparado contra baseline pré-deploy de 2026-10-13T03:49:29Z); gunicorn 3 workers up sem crash (log confirmado)
- Migrations aplicadas em produção (showmigrations confirmado): common.0001_initial (ExportacaoTitular) + clientes.0008_cliente_anonimizado_cliente_anonimizado_em_and_more; `makemigrations --check --dry-run`: 0 pendências
- WeasyPrint confirmado funcional na imagem de produção: `import weasyprint` OK (v70.0), libs de sistema presentes no container (libpango, libcairo, libgdk-pixbuf, shared-mime-info, fonts-liberation)
- Health check: HTTP 200 em https://uidcore.uidsoftware.com.br/, HTTP 401 em /api/v1/clientes/1/exportar/ e POST /api/v1/clientes/1/anonimizar/ (esperado, requer auth — rotas novas confirmadas ativas), HTTP 401 em /api/v1/financeiro/dashboard/ (esperado)
- Frontend rebuildado: bundle novo `index-m5t2eP1m.js` (693 KB) + `index-BHUvJZqB.css`, mtime 2026-10-13 11:46 UTC batendo exatamente com a recriação do backend; referenciado em `index.html`; confirmado contendo string "anonimizar"
- SystemD: Manutenção #66 marcada `feito=True` via `docker exec sytemd-backend-1 python manage.py disparar_hotfix --concluir 66` (fase 5/5 — ÚLTIMA fase do pacote [NUCLEO], que fecha com esta execução as 5 fases iniciadas na Manutenção #62)
- URL: https://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção (fase 5/5 — pacote [NUCLEO] completo)

---

### [2026-10-13] — Manutenção #65 [NUCLEO 4/5] — Agendamento com vagas + página pública /agendar/{slug}

**Contexto:** quarta de um pacote de 5 fases de melhoria de núcleo (fase independente das demais do pacote). Introduz controle de vagas por horário disponível (`HorarioDisponivel`) no Agendamento e uma página pública de agendamento acessível via `/agendar/{slug}` sem autenticação, para que clientes finais possam agendar diretamente. Inclui endpoint público `/api/v1/publico/agenda/{slug}/disponibilidade/` (sem auth) e endpoint autenticado `/api/v1/agendamento/horarios-disponiveis/`.

**Tarefas executadas:**
- Backend (`agendamento`): novo model `HorarioDisponivel` com vagas; campo `slug_publico` em `Agenda`; migration `0008_agenda_slug_publico`, `0009_horariodisponivel` e `0010_compromisso_horario_origem_contato`; endpoint público `/api/v1/publico/agenda/{slug}/disponibilidade/` (sem auth); viewset `HorarioDisponivelViewSet` com controle de vagas
- Frontend: tela de Agendamento atualizada com vagas; nova página pública `/agendar/{slug}` (sem autenticação, rota pública fora do ProtectedRoute); fluxo de agendamento self-service pelo cliente final
- `backend/test_whitelist_pdv.py` (resíduo vazio da Manutenção #22) ignorado, conforme instrução — segue untracked

**Arquivos alterados:**
- backend/agendamento/ (model HorarioDisponivel, migrations 0008/0009/0010, viewset, urls — commit 3d86970)
- frontend/src/ (tela Agendamento com vagas + página pública /agendar/{slug} — commit f3aaec6)
- Especificacao_Hotfix.md, Especificacao_UI_Hotfix.md (commit e9825fa)

**Commits:**
- 3d86970 — feat(agendamento): HorarioDisponivel + vagas + agendamento publico - Manutencao 65 [NUCLEO 4/5]
- f3aaec6 — feat(frontend): Agendamento com vagas + pagina publica /agendar/{slug} - Manutencao 65 [NUCLEO 4/5]
- e9825fa — docs: atualiza specs - Manutencao 65 [NUCLEO 4/5] (Agenda com vagas + agendamento publico)

**Sentinel:**
- 503/503 testes Django passando (0 falhas)
- 16/16 critérios de aceite atendidos
- 0 migrations pendentes
- Build frontend limpo (2173 módulos)
- Status: APROVADO

**Deploy:**
- Data: 2026-10-13T03:48:27Z UTC (00:48 -03)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml) — run 38343395295, sucesso em 37s
- Push confirmado: 892d40c..e9825fa main -> main (3 commits: 3d86970 e f3aaec6 já existiam localmente + e9825fa de docs desta execução)
- Container uidcore-backend-1 recriado: 2026-10-13T03:48:27Z (StartedAt confirmado via docker inspect); gunicorn 3 workers up sem crash (log confirmado)
- Migrations aplicadas em produção (showmigrations confirmado): agendamento.0008_agenda_slug_publico + agendamento.0009_horariodisponivel + agendamento.0010_compromisso_horario_origem_contato; `makemigrations --check --dry-run`: 0 pendências
- Health check: HTTP 200 em https://uidcore.uidsoftware.com.br/, HTTP 401 em /api/v1/agendamento/horarios-disponiveis/ (esperado, requer auth — rota nova confirmada ativa), HTTP 404 em /api/v1/publico/agenda/test-slug/disponibilidade/ (slug não existe, mas rota ativa — não é 404 de rota inexistente)
- SystemD: Manutenção #65 marcada `feito=True` via `docker exec sytemd-backend-1 python manage.py disparar_hotfix --concluir 65` (fase 4/5 do pacote [NUCLEO] — fase independente, marcada como concluída; fase 5 ainda virá em ciclo futuro)
- URL: https://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção (fase 4/5 — fase independente concluída)

---

### [2026-10-12] — Manutenção #64 [NUCLEO 3/5] — Assinaturas: mensalidade recorrente com contrato ativo

**Contexto:** terceira de um pacote de 5 fases de melhoria de núcleo, originada da análise do NosFluir (Studio Fluir). Introduz o conceito de assinatura/contrato ativo com cobrança recorrente (mensal/trimestral/semestral/anual) — diferente do padrão antigo `Despesa.recorrente` que só gerava N parcelas fixas de uma vez. Requisito-chave vindo de bug real do NosFluir: o cron de geração de mensalidades continuou cobrando 2 meses depois do contrato do aluno ter sido encerrado — por isso a rotina desta fase só gera cobrança para assinatura `ATIVA` dentro da janela `data_inicio..data_fim`, nunca para `ENCERRADA`/`PAUSADA`, e é idempotente.

**Tarefas executadas:**
- Backend: novo app `assinaturas` — models `Plano` e `Assinatura`; migration `assinaturas.0001_initial`; serviço + management command `gerar_cobrancas_assinaturas` (idempotente, respeita periodicidade e status/janela da assinatura, nunca escreve direto no `LivroCaixa` — cria `financeiro.Receita` `PENDENTE`, o signal existente da Receita cuida do caixa quando ela for recebida); `financeiro` ganhou FK `Receita.assinatura` (migration `financeiro.0011_receita_assinatura_and_more`) para rastrear a origem da cobrança
- Frontend: tela Assinaturas (CRUD de Planos + Assinaturas) + nova aba na ficha do Cliente mostrando as assinaturas vinculadas
- Analista/Brush atualizaram `Especificacao_Hotfix.md` e `Especificacao_UI_Hotfix.md`
- Pilot corrigiu pendência da Manutenção #63: a entrada de histórico daquela execução havia sido escrita localmente no CLAUDE.md mas não foi incluída no commit de docs anterior (`c278ae0` só trouxe os arquivos de spec) — incluída agora junto com as specs da #64 no mesmo commit de docs
- `backend/test_whitelist_pdv.py` (resíduo vazio da Manutenção #22) ignorado, conforme instrução — segue untracked

**Arquivos alterados:**
- backend/assinaturas/ (app nova: models, migration 0001, services, management command, tests — commit 19d51d4)
- backend/financeiro/ (FK Receita.assinatura + migration 0011 — commit 19d51d4)
- frontend/src/ (tela Assinaturas + aba na ficha do Cliente — commit 1c8e909)
- CLAUDE.md, Especificacao_Hotfix.md, Especificacao_UI_Hotfix.md (commit 7f9555f — inclui também o histórico pendente da Manutenção #63)

**Commits:**
- 19d51d4 — feat(assinaturas+financeiro): mensalidade recorrente com contrato ativo - Manutencao 64 [NUCLEO 3/5]
- 1c8e909 — feat(frontend): tela Assinaturas (planos+assinaturas) e aba na ficha do Cliente - Manutencao 64 [NUCLEO 3/5]
- 7f9555f — docs: atualiza specs - Manutencao 64 [NUCLEO 3/5] (assinaturas mensalidade recorrente) + registra historico pendente da Manutencao 63 no CLAUDE.md

**Sentinel:**
- 476/476 testes Django passando (0 falhas)
- 10/10 critérios de aceite atendidos via API real + JWT real + management command real
- Build frontend limpo (2172 módulos, 0 erros)
- 0 migrations pendentes
- Status: APROVADO

**Deploy:**
- Data: 2026-10-12T23:48:46Z UTC (20:48 -03)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Push confirmado: c278ae0..7f9555f main -> main (3 commits: 19d51d4 e 1c8e909 já existiam localmente + 7f9555f de docs desta execução)
- Container uidcore-backend-1 recriado: 2026-10-12T23:48:46Z (StartedAt confirmado via docker inspect, comparado contra baseline pré-deploy de 2026-10-12T20:03:12Z); gunicorn 3 workers up sem crash (log confirmado)
- Migrations aplicadas em produção (showmigrations confirmado): assinaturas.0001_initial + financeiro.0011_receita_assinatura_and_more; `makemigrations --check --dry-run`: 0 pendências
- Comando `gerar_cobrancas_assinaturas` confirmado presente e funcional no container (--help exibe --mes e --dry-run)
- Frontend rebuildado: bundle novo `index-DEhmxjn4.js` (646 KB) + `index-VgpdKh7h.css`, mtime 2026-10-12 23:48 UTC batendo exatamente com a recriação do backend; referenciado em `index.html`; confirmado contendo string "Assinatura"
- Health check: HTTP 200 em https://uidcore.uidsoftware.com.br/, HTTP 401 em /api/v1/assinaturas/planos/ (esperado, requer auth)
- Cron criado: `/etc/cron.d/uidcore-assinaturas` — `0 6 1 * * root docker compose -f /var/www/uidcore/docker-compose.prod.yml exec -T backend python manage.py gerar_cobrancas_assinaturas >> /var/log/uidcore-assinaturas.log 2>&1` (gera cobranças de assinaturas ativas todo dia 1 de cada mês às 06:00); `/var/log/uidcore-assinaturas.log` criado
- SystemD: Manutenção #64 marcada `feito=True` via `docker exec sytemd-backend-1 python manage.py disparar_hotfix --concluir 64` (fase 3/5 do pacote [NUCLEO] — fases 4 e 5 ainda virão em ciclos futuros)
- URL: https://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção (fase 3/5 — aguardando fases seguintes)

---

### [2026-10-12] — Manutenção #63 [NUCLEO 2/5] — Perfis FINANCEIRO e PROFISSIONAL com permissão real

**Contexto:** segunda de um pacote de 5 fases de melhoria de núcleo (sequência iniciada na Manutenção #62). Introduz dois novos perfis de usuário (`FINANCEIRO`, `PROFISSIONAL`) com visibilidade e permissão real no backend e no frontend, além de vincular `profissional` à `Agenda`. Sentinel reprovou na 1ª rodada (CA-05 sem cobertura via API real) e aprovou na 2ª após correção.

**Tarefas executadas:**
- Backend (`accounts`+`common`+`financeiro`+`compras`+`agendamento`+`clientes`): perfis `FINANCEIRO` e `PROFISSIONAL` adicionados a `PerfilUsuario`; migration `accounts.0005_alter_user_perfil_financeiro_profissional`; permissões reais aplicadas nos módulos afetados (financeiro, compras, agendamento, clientes) conforme o novo perfil
- Backend (`agendamento`): `AgendaSerializer` passou a expor `profissional`; migration `agendamento.0007_agenda_profissional`
- Fix pós-1ª rodada do Sentinel (CA-05): endpoint real exposto para vincular `profissional` a `Agenda` (antes só coberto por teste indireto) — `d70d558`
- Frontend: visibilidade e rotas condicionadas aos novos perfis FINANCEIRO/PROFISSIONAL (`b79cb6b`); vínculo de `profissional` à Agenda via select-remoto, fechando CA-05 na ponta do usuário (`5a9924f`)
- Analista/Brush atualizaram `Especificacao_Hotfix.md` e `Especificacao_UI_Hotfix.md` (não estavam commitados — incluídos pelo Pilot no commit de docs desta execução)

**Arquivos alterados:**
- backend/accounts/, backend/common/, backend/financeiro/, backend/compras/, backend/agendamento/, backend/clientes/ (perfis FINANCEIRO/PROFISSIONAL + permissão real — commit bf7977e)
- frontend/src/ (visibilidade e rotas por perfil — commit b79cb6b)
- backend/agendamento/ (AgendaSerializer expõe profissional + migration 0007 — commit d70d558)
- frontend/src/ (vínculo profissional↔Agenda via select-remoto, CA-05 — commit 5a9924f)
- Especificacao_Hotfix.md, Especificacao_UI_Hotfix.md (commit c278ae0)

**Commits:**
- bf7977e — feat(accounts+common+financeiro+compras+agendamento+clientes): perfis FINANCEIRO e PROFISSIONAL com permissao real - Manutencao 63 [NUCLEO 2/5]
- b79cb6b — feat(frontend): perfis FINANCEIRO e PROFISSIONAL - visibilidade e rotas - Manutencao 63 [NUCLEO 2/5]
- d70d558 — fix(agendamento): expoe profissional em AgendaSerializer e converte CA-05 para API real - Manutencao 63
- 5a9924f — fix(frontend): vincula profissional a Agenda via select-remote (CA-05) - Manutencao 63 [NUCLEO 2/5]
- c278ae0 — docs: atualiza specs - Manutencao 63 [NUCLEO 2/5] (perfis FINANCEIRO e PROFISSIONAL com permissao real)

**Sentinel:**
- 1ª rodada: REPROVADO (CA-05 sem cobertura via API real)
- 2ª rodada: APROVADO — 433/433 testes Django passando, 16/16 critérios de aceite (CA-05 corrigido e confirmado via API real), 0 pendências de migration, build frontend limpo (2171 módulos)

**Deploy:**
- Data: 2026-10-12T20:03:12Z UTC (17:03 -03)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml) — run 38301621156, sucesso
- Push confirmado: fd99aca..c278ae0 main -> main (5 commits: 4 de código já existiam localmente + 1 de docs desta execução)
- Container uidcore-backend-1 recriado: 2026-10-12T20:03:12Z (StartedAt confirmado via docker inspect, comparado contra baseline pré-deploy de 2026-10-12T07:42:37Z); gunicorn 3 workers up sem crash (log confirmado)
- Migrations aplicadas em produção (showmigrations confirmado): accounts.0005_alter_user_perfil_financeiro_profissional + agendamento.0007_agenda_profissional; `makemigrations --check --dry-run`: 0 pendências
- Frontend rebuildado: bundle novo `index-ioeHIxZH.js` (621 KB), mtime 2026-10-12 20:03 UTC batendo exatamente com a recriação do backend; referenciado em `index.html`; confirmado contendo string "PROFISSIONAL"
- Health check: HTTP 200 em https://uidcore.uidsoftware.com.br/, HTTP 401 em /api/v1/financeiro/dashboard/ (esperado, requer auth)
- SystemD: Manutenção #63 marcada `feito=True` via `docker exec sytemd-backend-1 python manage.py disparar_hotfix --concluir 63` (fase 2/5 do pacote [NUCLEO] — fases 3 a 5 ainda virão em ciclos futuros)
- URL: https://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção (fase 2/5 — aguardando fases seguintes)

---

### [2026-10-12] — Manutenção #62 [NUCLEO 1/5] — Auditoria BaseModel (created_by/updated_by/deleted_by/deleted_at)

**Contexto:** primeira de um pacote de 5 fases de melhoria de núcleo, originada da análise do NosFluir (Studio Fluir). Toca o `BaseModel` abstrato herdado por quase todo model do sistema — mudança de núcleo, não de tela isolada. Por ser fase 1/5, esta Manutenção **não foi marcada como concluída** no SystemD — fases seguintes ainda virão.

**Tarefas executadas:**
- Backend (`common`): `BaseModel` ganhou `created_by`/`updated_by`/`deleted_by` (FK para `accounts.User`, nullable) além do `deleted_at` já existente; `AuditMixin` novo para ViewSets preencherem esses campos automaticamente a partir de `request.user`; `AuditModelAdmin` usa `all_objects` (mostra registros soft-deletados), API normal continua usando `objects`
- `AuditMixin` aplicado em 14/14 apps de negócio com ViewSets (clientes, compras, administrativo, portal, fornecedores, marketing, pdv, vendas, financeiro, agendamento, accounts, produtos, pagamentos, rh)
- 3 pontos que criavam `Model.objects.create()` direto (contornando `AuditMixin`) corrigidos com `created_by` explícito: `VendaViewSet.create()`, `abrir_sessao()` (SessaoCaixa), `MovimentoCaixa` no PDV
- 8 migrations de consolidação (`*_consolida_criado_por.py`, uma por app com histórico de `criado_por`) usando `.update(created_by_id=F('criado_por_id'))` em lote/atômico para os 16 models esperados (Conta, Aporte, Receita, Despesa, EstornoReceita, ConciliacaoExtrato, PadraoSeguroConciliacao, Compra, Documento, Compromisso, Cobranca, RecebivelCartao, Orcamento, Pedido, Combo, MovimentoEstoque) — preserva histórico, não reseta autoria
- Serializers: payload forjando `created_by`/`updated_by`/`deleted_by` no POST/PATCH é ignorado (campos fora de `Meta.fields`, DRF descarta)
- Frontend: rodapé `AuditFooter` (created_by_nome/updated_by_nome) adicionado nos modais/telas com `ResourceCrud`/modal próprio (Clientes, Fornecedores, Produtos, Vendas, Financeiro, Compras)
- Analista/Brush atualizaram `Especificacao_Hotfix.md` e `Especificacao_UI_Hotfix.md` (não estavam commitados — incluídos pelo Pilot no commit de docs desta execução)
- `backend/test_whitelist_pdv.py` (resíduo vazio da Manutenção #22) ignorado, conforme instrução — segue untracked

**Pendência técnica conhecida (NÃO bloqueante, levantada pelo Sentinel):**
`ComboSerializer.update()` em `backend/produtos/serializers.py` faz `instance.itens.all().delete()` — um HARD DELETE real de `ItemCombo` (confirmado via teste: item antigo desaparece até de `all_objects`). Comportamento PRÉ-EXISTENTE (não alterado por esta manutenção) e explicitamente fora de escopo em `Especificacao_Hotfix.md` RF-13 ("ItemCompra/ItemCombo... continuam sem soft delete próprio"). Resultado: colunas `deleted_at`/`deleted_by` de `ItemCombo` nunca serão preenchidas de verdade — "mortas" para esse sub-model. Recomendação: Manutenção futura trocando o hard delete por soft delete real em `ComboSerializer.update()`, já que o model agora herda `BaseModel`.

**Arquivos alterados:**
- backend/common/ (BaseModel com created_by/updated_by/deleted_by, AuditMixin, AuditModelAdmin — commit 831d53b)
- backend/*/migrations/*_consolida_criado_por.py (8 apps — commit 831d53b)
- backend/{clientes,compras,administrativo,portal,fornecedores,marketing,pdv,vendas,financeiro,agendamento,accounts,produtos,pagamentos,rh}/ (AuditMixin aplicado — commit 831d53b)
- backend/test_whitelist_pdv.py removido do commit (resíduo da Manutenção #22 — commit 79d2005)
- frontend/src/ (componente AuditFooter + integração nos modais/telas — commit 7c263fa)
- Especificacao_Hotfix.md, Especificacao_UI_Hotfix.md (commit d8cb697)

**Commits:**
- 831d53b — feat(common): auditoria BaseModel - created_by/updated_by/deleted_by/deleted_at - Manutencao 62
- 79d2005 — chore: remove test_whitelist_pdv.py do commit da Manutencao 62
- 7c263fa — feat(frontend): rodape AuditFooter (created_by/updated_by) - Manutencao 62
- d8cb697 — docs: atualiza specs - Manutencao 62 [NUCLEO 1/5] (auditoria BaseModel created_by/updated_by/deleted_by/deleted_at)

**Sentinel:**
- 380/380 testes Django passando (0 falhas)
- 10/10 critérios de aceite (CA-01 a CA-10) verificados via HTTP real + JWT real + Django shell, incluindo payload forjando campos de auditoria sendo ignorado (CA-07)
- `makemigrations --check --dry-run`: 0 pendências
- `npm run build` limpo: 2171 módulos, 0 erros
- grep completo `criado_por` fora de migrations: 1 ocorrência, é comentário (não uso de negócio)
- Status: APROVADO

**Deploy:**
- Data: 2026-10-12T07:39:37Z UTC (04:39 -03)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml) — run 38218979517, concluído em 58s
- Push confirmado: 8b8c8a6..d8cb697 main -> main (4 commits: 3 de código já existiam localmente + 1 de docs desta execução)
- Container uidcore-backend-1 recriado: 2026-10-12T07:40:16Z (StartedAt confirmado via docker inspect, comparado contra baseline pré-deploy de 2026-09-08T00:02:34Z); gunicorn 3 workers up sem crash (log confirmado)
- 8 migrations `*_consolida_criado_por` aplicadas em produção (showmigrations confirmado); `created_by`/`updated_by`/`deleted_by`/`deleted_at` confirmados presentes no model `clientes.Cliente` via shell; 0 migrations pendentes pós-deploy
- Frontend rebuildado: bundle novo `index-B50XeYF_.js` (620 KB) + `index-BcVYD5rW.css`, mtime 2026-10-12 07:40 UTC batendo exatamente com a recriação do backend; referenciado em `index.html`
- Health check: HTTP 200 em https://uidcore.uidsoftware.com.br/, HTTP 401 em /api/v1/clientes/ (esperado, requer auth)
- URL: https://uidcore.uidsoftware.com.br (porta interna 8006)
- SystemD: Manutenção #62 **NÃO** marcada `--concluir` — é a fase 1/5 do pacote [NUCLEO] (achado da análise do NosFluir); fases 2 a 5 ainda virão em ciclos futuros. Marcar `feito=True` agora enganaria o monitoramento e impediria o cron de disparar as fases restantes.
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção (fase 1/5 — aguardando fases seguintes)

---

### [2026-09-07] — Manutenção #60 — Perfil SUPERADMIN e RBAC tem_acesso_total

**Tarefas executadas:**
- Backend (`accounts`): novo perfil `SUPERADMIN` em `PerfilUsuario`; `User.tem_acesso_total` (property: `is_staff OR perfil in [ADMIN, SUPERADMIN]`); `IsAdmin`/`IsMarketing`, `SessaoCaixaViewSet` e `ColaboradorViewSet` migrados de `is_staff` para `tem_acesso_total`; `UserAdminSerializer` sem `is_staff` editável + `validate()` bloqueando atribuição de `perfil=SUPERADMIN` por quem não é SUPERADMIN; `UserViewSet._bloquear_edicao_superadmin()` retornando 403 em PATCH/DELETE de conta SUPERADMIN por não-SUPERADMIN; migration `0003_alter_user_perfil` (choices) + `0004_seed_superadmin_perfil` (RunPython idempotente — promove contas `is_staff+is_superuser` para SUPERADMIN e força `editoresdesucessos@gmail.com` para ADMIN/is_staff=False)
- Frontend: `selectTemAcessoTotal` centralizado em `authStore.js`; `Sidebar`/`routes`/`HistoricoVendas`/`RelatorioSessoesCaixa` migrados para `tem_acesso_total`; `Usuarios.jsx` sem checkbox `is_staff`, dropdown Perfil com 4 opções, coluna "Acesso total", `onBeforeSubmit` corrigido (RN-05) para não disparar aviso de autobloqueio indevidamente
- Analista/Brush atualizaram `Especificacao_Hotfix.md` e `Especificacao_UI_Hotfix.md` (não estavam commitados — incluídos pelo Pilot no commit de docs desta execução)
- `backend/test_whitelist_pdv.py` (resíduo vazio da Manutenção #22) ignorado, conforme instrução — segue untracked

**Arquivos alterados:**
- backend/accounts/ (perfil SUPERADMIN, tem_acesso_total, permissions, serializers, migrations 0003/0004 — commit 8512975)
- backend/pdv/, backend/rh/ (SessaoCaixaViewSet e ColaboradorViewSet migrados para tem_acesso_total — commit 8512975)
- frontend/src/ (selectTemAcessoTotal centralizado, Sidebar/routes/HistoricoVendas/RelatorioSessoesCaixa, Usuarios.jsx RBAC — commit 7695aa0)
- Especificacao_Hotfix.md, Especificacao_UI_Hotfix.md (commit 48568ec)

**Commits:**
- 8512975 — feat(accounts): perfil SUPERADMIN e User.tem_acesso_total (RBAC) - Manutencao 60
- 7695aa0 — feat(frontend): centraliza temAcessoTotal e atualiza Usuarios.jsx RBAC - Manutencao 60
- 48568ec — docs: atualiza specs - Manutencao 60 (SUPERADMIN e tem_acesso_total RBAC)

**Sentinel:**
- 365/365 testes Django passando (0 falhas), 21 testes novos/atualizados em accounts
- npm run build limpo: 2170 módulos, 0 erros
- 25/25 critérios de aceite (CA-01 a CA-25) verificados, vários via chamadas HTTP reais (JWT real, usuários de teste reais)
- makemigrations --check --dry-run: 0 pendentes
- 0 uso remanescente de is_staff para regra de negócio (grep completo backend+frontend, exceto infraestrutura Django e ponto intencional da RN-05)
- Status: APROVADO

**Deploy:**
- Data: 2026-09-08T00:00:58Z UTC (2026-09-07 21:00:58 -03)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Push confirmado: 79846b3..48568ec main -> main (3 commits: 8512975 e 7695aa0 já existiam localmente + 48568ec de docs desta execução)
- Container uidcore-backend-1 recriado: 2026-09-08T00:00:58Z (StartedAt confirmado via docker inspect, comparado contra baseline pré-deploy de 2026-09-07T17:17:55Z); gunicorn 3 workers up sem crash (log confirmado)
- Migrations accounts.0003_alter_user_perfil e accounts.0004_seed_superadmin_perfil aplicadas em produção (showmigrations confirmado); 0 migrations pendentes pós-deploy
- Risco documentado pelo Sentinel verificado e resolvido: `User.objects.filter(perfil='SUPERADMIN').exists()` → True em produção (conta uidsoftwaretecnologia@gmail.com promovida a SUPERADMIN/is_staff/is_superuser pela migration 0004); conta editoresdesucessos@gmail.com confirmada ajustada para ADMIN/is_staff=False
- Frontend rebuildado: bundle novo `index-IoYc6l-l.js` (605 KB), mtime 2026-09-08 00:00 UTC batendo exatamente com a recriação do backend; referenciado em `index.html`; confirmado contendo `tem_acesso_total`
- Health check: HTTP 200 em https://uidcore.uidsoftware.com.br/, HTTP 401 em /api/v1/accounts/usuarios/ (esperado, requer auth)
- URL: https://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção

---

### [2026-09-07] — Manutenção #59 — Markup % ao vivo e nota_fiscal_inicial no cadastro de produto

**Tarefas executadas:**
- Backend: campo `nota_fiscal_inicial` adicionado ao serializer `create` do app `produtos` (commit 42167a4)
- Frontend: markup percentual calculado ao vivo no cadastro de produto + campo `nota_fiscal_inicial` no formulário de cadastro (commit 3e746c5)

**Arquivos alterados:**
- backend/produtos/ (nota_fiscal_inicial no serializer create — commit 42167a4)
- frontend/src/ (markup pct ao vivo e nota_fiscal_inicial no cadastro — commit 3e746c5)

**Commits:**
- 42167a4 — feat(produtos): nota_fiscal_inicial no serializer create - Manutencao 59
- 3e746c5 — feat(frontend): markup pct ao vivo e nota_fiscal_inicial no cadastro de produto - Manutencao 59

**Deploy:**
- Data: 2026-09-07T17:15:38Z UTC (14:15 -03)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Container uidcore-backend-1 recriado: 2026-09-07T17:15:38Z (StartedAt confirmado via docker inspect, posterior ao baseline exigido de 2026-09-07T17:15:38Z); gunicorn 3 workers up sem crash (log confirmado)
- Migrations: 0 pendentes pós-deploy (showmigrations --plan confirmado)
- Health check: HTTP 200 em https://uidcore.uidsoftware.com.br/, HTTP 401 em /api/v1/compras/ (esperado, requer auth)
- URL: https://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Deploy confirmado em produção

---

### [2026-09-06] — Manutenção #58 (Fase 2) — Módulo Compras/Faturamento (Fornecedor-Estoque-Financeiro)

**Tarefas executadas:**
- Backend: novo módulo `compras` integrando Fornecedor, Estoque (MovimentoEstoque da Fase 1) e Financeiro — fluxo de faturamento de compras
- Frontend: tela Compras + integração com backend
- Analista/Brush atualizaram `Especificacao_Hotfix.md` e `Especificacao_UI_Hotfix.md` (não estavam commitados — incluídos pelo Pilot no commit de docs desta execução)

**Arquivos alterados:**
- backend/compras/ (módulo Compras/Faturamento Fornecedor-Estoque-Financeiro — commit 68aeab3)
- frontend/src/ (tela Compras + integração com backend — commit 050b063)
- Especificacao_Hotfix.md, Especificacao_UI_Hotfix.md (commit d6dbfc7)

**Commits:**
- 68aeab3 — feat(compras): modulo Compras/Faturamento Fornecedor-Estoque-Financeiro - Manutencao 58
- 050b063 — feat(frontend): tela Compras e integracao com backend - Manutencao 58
- d6dbfc7 — docs: atualiza specs - Manutencao 58 Fase 2 (modulo Compras/Faturamento)

**Deploy:**
- Data: 2026-09-06T15:42:52Z UTC (12:42 -03)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Push confirmado: eba2237..d6dbfc7 main -> main (3 commits: 68aeab3 e 050b063 já existiam localmente + d6dbfc7 de docs desta execução)
- Container uidcore-backend-1 recriado: 2026-09-06T15:42:52Z (StartedAt confirmado via docker inspect, comparado contra baseline pré-deploy de 2026-09-06T11:35:07Z); gunicorn 3 workers up sem crash (log confirmado)
- Migrations: 0 pendentes pós-deploy (showmigrations --plan confirmado)
- Health check: HTTP 200 em https://uidcore.uidsoftware.com.br/, HTTP 401 em /api/v1/compras/ (esperado, requer auth — rota nova confirmada ativa)
- URL: http://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Deploy confirmado em produção (relatório de aprovação formal do Sentinel para esta fase não recebido pelo Pilot nesta execução — commit/push/verificação de CI feitos por instrução direta; recomendação: confirmar registro formal do Sentinel para Manutenção #58 Fase 2)

---

### [2026-09-06] — Manutenção #58 (Fase 1) — Estoque auditável (MovimentoEstoque) + modal MovimentarEstoque

**Tarefas executadas:**
- Backend: novo model `MovimentoEstoque` (histórico auditável de entradas/saídas) no app `produtos`, com bloqueio de saldo negativo; migration `produtos.0004_movimentoestoque`; endpoint `/api/v1/produtos/movimentos-estoque/`
- Frontend: modal `MovimentarEstoque` + campo de estoque inicial no cadastro de produto
- Analista/Brush atualizaram `Especificacao_Hotfix.md` e `Especificacao_UI_Hotfix.md` (não estavam commitados — incluídos pelo Pilot no commit de docs desta execução)
- `backend/test_whitelist_pdv.py` (resíduo vazio da Manutenção #22) ignorado, conforme instrução — segue untracked

**Arquivos alterados:**
- backend/produtos/ (model MovimentoEstoque, migration 0004, bloqueio saldo negativo — commit ac5ec88)
- frontend/src/ (modal MovimentarEstoque + estoque inicial no cadastro — commit 7cc6d81)
- Especificacao_Hotfix.md, Especificacao_UI_Hotfix.md (commit 6fb04c3)

**Commits:**
- ac5ec88 — feat(produtos): estoque auditavel MovimentoEstoque + bloqueio negativo - Manutencao 58
- 7cc6d81 — feat(frontend): modal MovimentarEstoque e estoque inicial no cadastro - Manutencao 58
- 6fb04c3 — docs: atualiza specs - Manutencao 58 (estoque auditavel + modal MovimentarEstoque)

**Sentinel:**
- 303/303 testes passando (0 falhas)
- 21/21 critérios de aceite verificados
- Status: APROVADO

**Deploy:**
- Data: 2026-09-06T11:32:03Z UTC (08:32 -03)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Push confirmado: ab23650..6fb04c3 main -> main (3 commits: ac5ec88 e 7cc6d81 já existiam localmente + 6fb04c3 de docs desta execução)
- Container uidcore-backend-1 recriado: 2026-09-06T11:32:03Z (StartedAt confirmado via docker inspect, comparado contra baseline pré-deploy de 2026-09-04T11:31:54Z); gunicorn 3 workers up sem crash (log confirmado)
- Migration produtos.0004_movimentoestoque aplicada em produção (showmigrations confirmado); 0 migrations pendentes pós-deploy
- Frontend rebuildado: bundle novo `index-CnNax4Yk.js` (598 KB) + `index-D2Qcen35.css`, mtime 2026-09-06 11:32 batendo exatamente com a recriação do backend; referenciado em `index.html`; confirmado contendo string "estoque_inicial"
- Health check: HTTP 200 em https://uidcore.uidsoftware.com.br/, HTTP 401 em /api/v1/produtos/ e /api/v1/produtos/movimentos-estoque/ (esperado, requer auth — rota nova confirmada ativa)
- SystemD: Manutenção #58 marcada feito=True via `docker exec sytemd-backend-1 python manage.py disparar_hotfix --concluir 58` (etapa final: DEPLOYADO)
- URL: http://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção

---

### [2026-09-04] — Manutenção #57 — Gráfico pizza Gastos por Categoria

**Tarefas executadas:**
- Backend: novo campo `despesas_por_categoria` no endpoint do dashboard financeiro (`financeiro/relatorios.py` + `financeiro/views.py`)
- Frontend: gráfico de pizza "Gastos por Categoria" no Dashboard
- Analista/Brush atualizaram `Especificacao_Hotfix.md` e `Especificacao_UI_Hotfix.md` (não estavam commitados — incluídos pelo Pilot no commit de docs desta execução)
- `backend/test_whitelist_pdv.py` (resíduo vazio da Manutenção #22) ignorado, conforme instrução — segue untracked

**Arquivos alterados:**
- backend/financeiro/ (despesas_por_categoria no dashboard — commit 368d46f)
- frontend/src/ (gráfico pizza Gastos por Categoria — commit 80d6c6f)
- Especificacao_Hotfix.md, Especificacao_UI_Hotfix.md (commit bce2c68)

**Commits:**
- 368d46f — feat(financeiro): adiciona despesas_por_categoria no dashboard - Manutencao 57
- 80d6c6f — feat(frontend): grafico pizza Gastos por Categoria - Manutencao 57
- bce2c68 — docs: atualiza specs - Manutencao 57 (grafico pizza Gastos por Categoria)

**Sentinel:**
- 290/290 testes passando (0 falhas)
- 15/15 critérios de aceite verificados
- Status: APROVADO

**Deploy:**
- Data: 2026-09-04T11:30:21Z UTC (08:30 -03)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Push confirmado: 37e909a..bce2c68 main -> main (3 commits: 368d46f e 80d6c6f já existiam localmente + bce2c68 de docs desta execução)
- Container uidcore-backend-1 recriado: 2026-09-04T11:30:21Z (StartedAt confirmado via docker inspect, comparado contra baseline pré-deploy de 2026-08-27T01:05:31Z); gunicorn 3 workers up sem crash (log confirmado)
- Migrations: 0 pendentes pós-deploy (showmigrations --plan confirmado; nenhuma migration nesta manutenção)
- Backend: `despesas_por_categoria` confirmado presente em produção (relatorios.py, views.py, tests.py)
- Frontend rebuildado: bundle novo `index-C015Kfn1.js` (596 KB) + `index-DjoUblQD.css`, mtime 2026-09-04 11:30 batendo exatamente com a recriação do backend; referenciado em `index.html`; confirmado contendo referências a "categoria"
- Health check: HTTP 200 na raiz, HTTP 401 em /api/v1/financeiro/dashboard/ (esperado, requer auth)
- SystemD: Manutenção #57 marcada feito=True via `disparar_hotfix --concluir 57`
- URL: http://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção

---

### [2026-08-27] — Manutenção #55 — Aba Calendário no Agendamento

**Tarefas executadas:**
- Frontend: nova aba Calendário no módulo Agendamento (visualização de compromissos em formato calendário)
- Analista/Brush atualizaram `Especificacao_Hotfix.md` e `Especificacao_UI_Hotfix.md` (não estavam commitados — incluídos pelo Pilot no commit de docs desta execução)
- `backend/test_whitelist_pdv.py` (resíduo vazio da Manutenção #22) ignorado, conforme instrução — segue untracked

**Arquivos alterados:**
- frontend/src/ (aba Calendário no Agendamento — commit 1dd31f2)
- Especificacao_Hotfix.md, Especificacao_UI_Hotfix.md (commit ed49612)

**Commits:**
- 1dd31f2 — feat(frontend): aba Calendario no Agendamento - Manutencao 55
- ed49612 — docs: atualiza specs - Manutencao 55

**Sentinel:**
- 281/281 testes Django passando (0 falhas)
- Status: APROVADO

**Deploy:**
- Data: 2026-08-27 01:04:16 UTC (2026-08-26 22:04:16 -03)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Push confirmado: 82aaa06..ed49612 main -> main (2 commits: 1dd31f2 já existia localmente + ed49612 de docs desta execução)
- Container uidcore-backend-1 recriado: 2026-08-27T01:04:16Z (StartedAt confirmado via docker inspect, comparado contra baseline pré-deploy de 2026-08-26T07:20:51Z); gunicorn 3 workers up sem crash (log confirmado)
- Migrations: 0 pendentes pós-deploy (showmigrations --plan confirmado; nenhuma migration nesta manutenção)
- Frontend rebuildado: bundle novo `index-C71yvCUR.js` (594 KB), mtime 2026-08-27 01:04 batendo exatamente com a recriação do backend; referenciado em `index.html`; confirmado contendo referências a "calendario"/"Calendário"
- Health check: HTTP 200 na raiz (https), HTTP 401 em /api/v1/agendamento/compromissos/ (esperado, requer auth)
- SystemD: Manutenção #55 marcada feito=True via `disparar_hotfix --concluir 55`
- URL: http://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção

---

### [2026-08-26] — Manutenção #54 — Módulo Marketing (Campanhas + Leads + ROI/CAC) + perfil Marketing

**Tarefas executadas:**
- Backend (`marketing`): novo app criado — models Campanha, Lead; migration `marketing.0001_initial`; endpoint ROI/CAC; ação `converter` (Lead → Cliente); perfil MARKETING em accounts.User (campo choices)
- Frontend: novo menu Marketing na Sidebar com subpáginas Campanhas e Leads (listagem, criação, detalhe + formulário de conversão + dashboard ROI)
- Fix RN08 (pos-Sentinel): permission_classes = [IsAdmin] em todos os ViewSets de Financeiro, RH e PDV — a carve-out antiga liberava leitura para qualquer autenticado, inclusive perfil=MARKETING
- Fix RN01 (pos-Sentinel): campos Decimal (orcamento, receita_fechada, cac, roi) serializados como str() no endpoint ROI — encoder DRF default convertia Decimal em float
- `backend/test_whitelist_pdv.py` (resíduo vazio da Manutenção #22) ignorado, conforme instrução — segue untracked

**Arquivos alterados:**
- backend/marketing/ (app completa: models, serializers, views, urls, admin, tests — commits ed596fb + 6227455)
- backend/accounts/models.py (campo perfil com choices ADMIN/OPERACIONAL/FINANCEIRO/MARKETING — commit ed596fb)
- backend/financeiro/views.py, backend/pdv/views.py, backend/rh/views.py (IsAdmin em todos os ViewSets — commit 6227455)
- backend/financeiro/tests.py, backend/rh/tests.py (_make_user com is_staff=True — commit 6227455)
- frontend/src/pages/Marketing/ (Campanhas.jsx, Leads.jsx, RoiCampanha.jsx — commit d65ab4b)
- frontend/src/components/layout/Sidebar.jsx (menu Marketing — commit d65ab4b)
- Especificacao_Hotfix.md, Especificacao_UI_Hotfix.md (atualizados)

**Commits:**
- ed596fb — feat(marketing): modulo Marketing Campanhas+Leads+ROI/CAC e perfil - Manutencao 54
- d65ab4b — feat(frontend): paginas Marketing Campanhas+Leads+ROI - Manutencao 54
- 6227455 — fix(marketing+financeiro+pdv+rh): permissoes RN08 e Decimal string ROI - Manutencao 54

**Sentinel:**
- 281/281 testes Django passando (0 falhas)
- 9/9 critérios de aceite verificados via API real
- npm run build limpo (2168 módulos, 0 erros)
- Status: APROVADO

**Deploy:**
- Data: 2026-08-26T07:18:04Z (04:18 -03)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Push confirmado: commits ed596fb, d65ab4b, 6227455 em origin/main
- Container uidcore-backend-1 recriado: 2026-08-26T07:18:04.904521465Z (StartedAt confirmado via docker inspect); gunicorn 3 workers up sem crash (log confirmado)
- Migration marketing.0001_initial aplicada em produção (showmigrations confirmado)
- Health check: HTTP 200 na raiz, HTTP 401 em /api/v1/marketing/campanhas/ (esperado, requer auth — endpoint novo confirmado ativo)
- SystemD: Manutenção #54 marcada feito=True via `disparar_hotfix --concluir 54`
- URL: http://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção

---

### [2026-08-25] — Manutenção #53 — Sistema de Combos em Produtos

**Tarefas executadas:**
- Backend (`produtos`): sistema de combos — novos models `Combo` e `ItemCombo`, migration `0003_combo_itemcombo` (10 novos testes cobrindo o módulo)
- Frontend: nova seção Combos em `Produtos.jsx`
- Analista/Brush atualizaram `Especificacao_Hotfix.md` e `Especificacao_UI_Hotfix.md` (não estavam commitados — incluídos pelo Pilot no commit de docs desta execução)
- `backend/test_whitelist_pdv.py` (resíduo vazio da Manutenção #22) ignorado, conforme instrução — segue untracked

**Arquivos alterados:**
- backend/produtos/ (models Combo + ItemCombo, migration 0003, testes — commit ac5907f)
- frontend/src/pages/Produtos.jsx (seção Combos — commit a9a2e6c)
- Especificacao_Hotfix.md, Especificacao_UI_Hotfix.md (commit f655feb)

**Commits:**
- ac5907f — feat(produtos): sistema de combos - Manutencao 53
- a9a2e6c — feat(frontend): secao Combos em Produtos.jsx - Manutencao 53
- f655feb — docs: atualiza specs - Manutencao 53 (sistema de combos)

**Sentinel:**
- 254/254 testes Django passando (42 em produtos, 10 novos de Combo)
- 13/13 fluxos de integração via API real
- 11/11 critérios de aceite atendidos
- npm run build limpo (2166 módulos, 0 erros)
- Status: APROVADO

**Deploy:**
- Data: 2026-08-25 08:33:22 -03 (2026-08-25T11:33:22Z UTC)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Push confirmado: 3d15019..f655feb main -> main (3 commits: 2 de código já existentes localmente + 1 de docs desta execução)
- Container uidcore-backend-1 recriado: 2026-08-25T11:33:22Z (StartedAt confirmado via docker inspect, comparado contra baseline pré-deploy de 2026-08-19T09:33:14Z); gunicorn 3 workers up sem crash (log confirmado)
- Migration produtos.0003_combo_itemcombo aplicada em produção (showmigrations confirmado); 0 migrations pendentes pós-deploy
- Frontend rebuildado: bundle novo `index-DGu0V1ZB.js` (566 KB), mtime 2026-08-25 11:33 batendo exatamente com a recriação do backend; referenciado em `index.html`; confirmado contendo referências a "combo"
- Health check: HTTP 200 na raiz, HTTP 401 em /api/v1/produtos/combos/ (esperado, requer auth)
- SystemD: Manutenção #53 marcada feito=True via `disparar_hotfix --concluir 53`
- URL: http://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção

---

### [2026-08-19] — Manutenção #45 — perform_update com criar acesso + refatora ColaboradorViewSet

**Tarefas executadas:**
- Backend (`rh`): `ColaboradorViewSet` refatorada — `perform_update` passou a permitir criar acesso (vínculo `Colaborador` → `Usuario`) no momento da edição do colaborador, sem exigir um passo separado
- Frontend: fluxo de edição de colaborador passou a permitir criar acesso diretamente quando o colaborador ainda não tem usuário vinculado
- Analista/Brush atualizaram `Especificacao_Hotfix.md` e `Especificacao_UI_Hotfix.md` (não estavam commitados — incluídos pelo Pilot no commit de docs desta execução)
- `backend/test_whitelist_pdv.py` (resíduo vazio da Manutenção #22) ignorado, conforme instrução — segue untracked

**Arquivos alterados:**
- backend/rh/ (perform_update + refatoração ColaboradorViewSet — commit b375c62)
- frontend/src/ (criar acesso ao editar colaborador sem acesso — commit 8559381)
- Especificacao_Hotfix.md, Especificacao_UI_Hotfix.md (commit 795e635)

**Commits:**
- b375c62 — feat(rh): perform_update com criar acesso e refatora ColaboradorViewSet - Manutencao 45
- 8559381 — feat(frontend): permite criar acesso ao editar colaborador sem acesso - Manutencao 45
- 795e635 — docs: atualiza specs - Manutencao 45

**Sentinel:**
- Status: APROVADO

**Deploy:**
- Data: 2026-08-19 06:31:53 -03 (2026-08-19T09:31:53Z UTC)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Push confirmado: 2785928..795e635 main -> main (3 commits: 2 de código já existentes localmente + 1 de docs desta execução)
- Container uidcore-backend-1 recriado: 2026-08-19T09:31:53Z (Created confirmado via docker inspect, comparado contra baseline pré-deploy de 2026-08-19T07:21:00Z); gunicorn 3 workers up sem crash (log confirmado)
- Migrations: 0 pendentes pós-deploy (showmigrations --plan confirmado)
- Frontend rebuildado: bundle novo `index-B4BbvTHF.js` (555 KB) + `index-CaLx6oz9.css`, mtime 2026-08-19T09:31Z batendo com a recriação do backend; referenciado em `index.html`; confirmado contendo referências a "colaborador"
- Health check: HTTP 200 na raiz, HTTP 401 em /api/v1/rh/colaboradores/ (esperado, requer auth)
- SystemD: Manutenção #45 marcada feito=True via `disparar_hotfix --concluir 45`
- URL: http://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção

---

### [2026-08-19] — Manutenção #44 — Gestão de Usuários + vínculo Colaborador→Usuário

**Tarefas executadas:**
- Backend (`accounts` + `rh`): gestão de Usuários (CRUD via `UserViewSet`, rota `usuarios` registrada em `accounts/urls.py`, exposta em `/api/v1/accounts/usuarios/`) + vínculo `Colaborador` → `Usuario` no app `rh`
- Frontend: nova tela de Usuários + fluxo de vínculo colaborador-usuário
- Analista/Brush atualizaram `Especificacao_Hotfix.md` e `Especificacao_UI_Hotfix.md` (não estavam commitados — incluídos pelo Pilot no commit de docs desta execução)
- `backend/test_whitelist_pdv.py` (resíduo vazio da Manutenção #22) ignorado, conforme instrução — segue untracked

**Nota de rota:** a instrução original apontava `/api/v1/usuarios/` como endpoint a validar — rota real confirmada é `/api/v1/accounts/usuarios/` (router `usuarios` incluído dentro de `accounts.urls`, montado sob o prefixo `api/v1/accounts/` em `backend/core/urls.py`). Documentado aqui para próximos ciclos não repetirem a checagem no path errado.

**Arquivos alterados:**
- backend/accounts/, backend/rh/ (gestão de Usuários + vínculo Colaborador→Usuário — commit bae1fcf)
- frontend/src/ (tela Usuários + vínculo colaborador-usuário — commit 3bb1cae)
- Especificacao_Hotfix.md, Especificacao_UI_Hotfix.md (commit e346f45)

**Commits:**
- bae1fcf — feat(accounts+rh): gestao de Usuarios e vinculo Colaborador->Usuario - Manutencao 44
- 3bb1cae — feat(frontend): tela Usuarios e vinculo colaborador-usuario — Manutencao 44
- e346f45 — docs: atualiza specs - Manutencao 44

**Sentinel:**
- 242/242 testes Django passando (0 falhas)
- 15/15 testes de integração via API real
- 15/15 critérios de aceite verificados
- Build frontend limpo
- Status: APROVADO

**Deploy:**
- Data: 2026-08-19 04:19:16 -03 (2026-08-19T07:19:16Z UTC)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Push confirmado: 5a66927..e346f45 main -> main (3 commits: 2 de código já existentes localmente + 1 de docs desta execução)
- Container uidcore-backend-1 recriado: 2026-08-19T07:19:16Z (StartedAt confirmado via docker inspect, comparado contra baseline pré-deploy de 2026-08-19T02:46:13Z); gunicorn 3 workers up sem crash (log confirmado)
- Migrations: 0 pendentes pós-deploy (showmigrations --plan confirmado)
- Frontend rebuildado: bundle novo `index-DHSOWex6.js` (555 KB) + `index-CaLx6oz9.css`, mtime 2026-08-19T07:19:08Z batendo com a recriação do backend; bundle confirmado contendo referências a "usuario" e "colaborador"
- Health check: HTTP 200 na raiz, HTTP 401 em /api/v1/financeiro/dashboard/ (esperado, requer auth), HTTP 401 em /api/v1/accounts/usuarios/ (esperado, requer auth — rota nova confirmada ativa)
- SystemD: Manutenção #44 marcada feito=True via `disparar_hotfix --concluir 44`
- URL: http://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção

---

### [2026-08-18] — Manutenção #40 — Fix converteParaOptions dependente de ordem em Produtos

**Tarefas executadas:**
- RF-01: `converteParaOptions` em `Produtos.jsx` deixou de depender da ordem de criação das linhas de conversão no estado local — passa a oferecer todas as unidades de `UNIDADE_OPTIONS` (exceto a base e a própria linha) como destino, em vez de só as unidades que já tinham linha criada em `conversoes`. Corrige o caso relatado: 1 CX = 6 PT, 1 PT = 50 UN — usuário criava a linha CX primeiro e PT não aparecia como opção porque ainda não existia outra linha com PT
- RF-02: `handleSubmit` passou a ordenar as conversões por dependência topológica (`ordenarConversoesPorDependencia`) antes de persistir via POST/PATCH, garantindo que uma linha que referencia outra linha nova (ex.: CX → PT, ambas sem id ainda) seja salva na ordem correta independente da ordem de criação na tela
- RN-03: ciclo de dependência detectado aborta só a seção de conversões com toast de erro — não desfaz o produto já salvo
- RN-04: backend investigado e confirmado sem bug — `services.py::_resolver_fator` exigir que a unidade referenciada já esteja persistida no POST é comportamento intencional (necessário para resolver a cadeia até a unidade base sem estado inconsistente); removê-la quebraria a validação. Coberto com teste novo em vez de alterado
- Analista/Brush atualizaram `Especificacao_Hotfix.md` e `Especificacao_UI_Hotfix.md` (zero mudança visual — só lógica, mesmo `Select.jsx` existente com mais opções)
- Pilot commitou os arquivos de spec (não estavam commitados) junto com o push de deploy
- `backend/test_whitelist_pdv.py` (resíduo vazio da Manutenção #22) ignorado, conforme instrução — segue untracked

**Arquivos alterados:**
- backend/produtos/tests.py (teste cobrindo RN-04 — nenhuma alteração de código de produção no backend — commit d8f0cf1)
- frontend/src/pages/Produtos.jsx (`converteParaOptions` + `ordenarConversoesPorDependencia` + `handleSubmit` — commit 4a2a978)
- Especificacao_Hotfix.md, Especificacao_UI_Hotfix.md (commit e18570c)

**Commits:**
- d8f0cf1 — test(produtos): cobre cenario CX antes de PT sem PT cadastrada - Manutencao 40
- 4a2a978 — fix(frontend): converteParaOptions independente de ordem + reordenacao topologica no submit - Manutencao 40
- e18570c — docs: atualiza Especificacao_Hotfix e UI - Manutencao 40 (converteParaOptions independente de ordem)

**Sentinel:**
- Status: APROVADO

**Deploy:**
- Data: 2026-08-18 00:30:56 -03 (2026-08-18T03:30:56Z UTC)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Push confirmado: c49c3bd..e18570c main -> main (3 commits: 2 de código + 1 de docs) — commits d8f0cf1 e 4a2a978 já existiam localmente, não enviados antes desta execução do Pilot
- Container uidcore-backend-1 recriado: 2026-08-18T03:30:56Z (Created confirmado via docker inspect, comparado contra baseline pré-deploy)
- Migrations: 0 pendentes pós-deploy (showmigrations --plan confirmado); nenhuma migration nova nesta manutenção (RN-04 não alterou models)
- Frontend rebuildado: bundle novo `index-Bz_gQu_2.js` (542 KB) + `index-CzcWD_9z.js` + `index-CaLx6oz9.css`, mtime dentro do container nginx batendo exatamente com a recriação do backend (03:30 UTC); `index.html` referenciando o hash novo; fonte confirmada com `ordenarConversoesPorDependencia` em `Produtos.jsx`
- Health check: HTTP 200 na raiz, HTTP 401 em /api/v1/produtos/ (esperado, requer auth); gunicorn 3 workers up sem crash (log confirmado, sem erro)
- SystemD: Manutenção #40 marcada feito=True via `disparar_hotfix --concluir 40`
- URL: http://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção

---

### [2026-08-17] — Manutenção #39 — Fix sessao_atual PDV Caixas + navegação

**Tarefas executadas:**
- Backend: `/pdv/sessoes/atual/` normalizado para sempre aninhar a resposta em `{"sessao": ...}` (contrato consistente, sem variar formato conforme sessão existir ou não)
- Frontend: telas do PDV alinhadas ao novo contrato — `FrenteDeCaixa.jsx` lê `res.data.sessao` e redireciona para `/pdv/abertura` também quando `sessao` vier `null` (não só no catch, fechando o bug por completo); `AberturaCaixa.jsx` e `FechamentoCaixa.jsx` leem `res?.data?.sessao` com guard de null; item top-level "PDV / Caixa" removido da Sidebar; botões "PDV" e "Caixas" adicionados no header de Vendas.jsx (fora das tabs), navegando via `useNavigate`
- Analista/Brush atualizaram `Especificacao_Hotfix.md` e `Especificacao_UI_Hotfix.md`
- Pilot commitou os arquivos de spec (não estavam commitados) junto com o push de deploy
- `backend/test_whitelist_pdv.py` (resíduo vazio da Manutenção #22) ignorado, conforme instrução — segue untracked

**Arquivos alterados:**
- backend/pdv/views.py, backend/pdv/tests.py (normalização sessao_atual — commit 71ec83d)
- frontend/src/pages/pdv/FrenteDeCaixa.jsx, AberturaCaixa.jsx, FechamentoCaixa.jsx, frontend/src/components/layout/Sidebar.jsx, frontend/src/pages/Vendas.jsx (commit 4f45d65)
- Especificacao_Hotfix.md, Especificacao_UI_Hotfix.md (commit 08e7801)

**Commits:**
- 71ec83d — fix(pdv): normaliza sessao_atual para sempre aninhar em sessao - Manutencao 39
- 4f45d65 — feat(frontend): fix sessao_atual e navegacao PDV Caixas - Manutencao 39
- 08e7801 — docs: atualiza Especificacao_Hotfix e UI - Manutencao 39 (sessao_atual PDV Caixas)

**Sentinel:**
- 215/215 testes Django passando (0 falhas)
- 12/12 critérios de aceite verificados (CA-01 a CA-09 citados no commit + demais)
- Status: APROVADO

**Deploy:**
- Data: 2026-08-17 22:36:53 -03 (2026-08-18T01:36:53Z UTC)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Push confirmado: 77106c5..08e7801 main -> main (3 commits: 2 de código + 1 de docs)
- Container uidcore-backend-1 recriado: 2026-08-17 22:36:53 -03 (CreatedAt confirmado via docker ps/inspect)
- Migrations pdv e produtos já aplicadas anteriormente (nenhuma migration nova nesta manutenção — mudança é normalização de resposta, não de model); showmigrations confirmado sem pendências
- Frontend rebuildado: bundle novo `index-DZz-swbV.js` (541 KB) + `index-CaLx6oz9.css`, mtime 2026-08-18 01:36 UTC batendo com o deploy
- Health check: HTTP 200 na raiz, HTTP 401 em /api/v1/financeiro/dashboard/ e /api/v1/pdv/sessoes/ (esperado, requer auth); gunicorn 3 workers up sem crash (log confirmado, sem erro)
- SystemD: Manutenção #39 marcada feito=True via `disparar_hotfix --concluir 39`
- URL: http://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção

---

### [2026-08-17] — Manutenção #37 — Conversões em cadeia e fix cálculos de unidade em Produtos

**Tarefas executadas:**
- Backend: conversões de unidade em cadeia no módulo produtos + fix de cálculos por unidade + fix de soft delete incompleto em conversão (nova migration `produtos.0002_conversaounidade_converte_para_and_more`)
- Frontend: seleção de unidade de venda e conversões em cadeia
- Analista/Brush atualizaram `Especificacao_Hotfix.md` e `Especificacao_UI_Hotfix.md`
- Pilot commitou os arquivos de spec (não estavam commitados) junto com o push de deploy
- `backend/test_whitelist_pdv.py` (resíduo vazio da Manutenção #22) ignorado, conforme instrução — segue untracked

**Arquivos alterados:**
- backend/produtos/ (models, migration 0002, cálculos de conversão — commits 6e09e24 + 478f1ce)
- frontend/src/ (seleção de unidade de venda e conversões em cadeia — commit dc1a946)
- Especificacao_Hotfix.md, Especificacao_UI_Hotfix.md (commit a383a62)

**Commits:**
- 6e09e24 — feat(produtos): conversoes em cadeia e fix calculos unidade — Manutencao 37
- dc1a946 — feat(frontend): selecao unidade venda e conversoes em cadeia — Manutencao 37
- 478f1ce — fix(produtos): soft delete conversao incompleto - Manutencao 37
- a383a62 — docs: atualiza Especificacao_Hotfix e UI - Manutencao 37 (conversoes em cadeia)

**Sentinel:**
- 212+ testes Django passando (0 falhas)
- 12/12 critérios de aceite verificados
- Status: APROVADO

**Deploy:**
- Data: 2026-08-17 19:34:34 UTC (16:34 -03)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Push confirmado: 0a8255b..a383a62 main -> main (4 commits: 3 de código + 1 de docs)
- Container uidcore-backend-1 recriado: 2026-08-17T19:34:34Z (CreatedAt confirmado via docker ps/inspect — imagem nova, mesma hash de build)
- Migration produtos.0002_conversaounidade_converte_para_and_more aplicada (showmigrations confirmado)
- Frontend rebuildado: bundle novo index-emLDKmSY.js referenciado em index.html (mtime 19:34, batendo com o deploy)
- Health check: HTTP 200 na raiz, HTTP 401 em /api/v1/financeiro/dashboard/ e /api/v1/produtos/ (esperado, requer auth); gunicorn 3 workers up sem crash (log confirmado, sem erro)
- SystemD: Manutenção #37 marcada feito=True via disparar_hotfix --concluir 37
- URL: http://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção

---

### [2026-08-17] — Manutenção #36 — Gestão de caixas PDV + fix sessão

**Tarefas executadas:**
- Backend: gestão de caixas no módulo PDV — nova constraint `pdv.0002_sessaocaixa_uniq_sessao_aberta_por_operador` (impede operador abrir duas sessões de caixa simultâneas) + fix relacionado ao fluxo de sessão
- Frontend: telas/fluxo de gestão de caixas e fix de sessão do PDV
- Analista/Brush atualizaram `Especificacao_Hotfix.md` e `Especificacao_UI_Hotfix.md`
- Pilot commitou os arquivos de spec (não estavam commitados) junto com o push de deploy
- `backend/test_whitelist_pdv.py` (resíduo vazio da Manutenção #22) ignorado, conforme instrução — segue untracked

**Arquivos alterados:**
- backend/pdv/ (models, migration 0002, testes — commit b5cc19d)
- frontend/src/pages/pdv/ (gestão de caixas + fix sessão — commit 74cfedb)
- Especificacao_Hotfix.md, Especificacao_UI_Hotfix.md (commit 23a9667)

**Commits:**
- b5cc19d — feat(pdv): gestao de caixas e fix sessao — Manutencao 36
- 74cfedb — feat(frontend): gestao de caixas e fix sessao pdv — Manutencao 36
- 23a9667 — docs: atualiza Especificacao_Hotfix e UI - Manutencao 36 (gestao de caixas PDV)

**Sentinel:**
- 194/194 testes Django passando (31/31 módulo pdv)
- Migration `pdv.0002_sessaocaixa_uniq_sessao_aberta_por_operador` aplicada sem erro
- npm run build: 2164 modules, 0 erros
- 10/10 critérios de aceite (CA-01 a CA-10) confirmados via API real
- Status: APROVADO

**Deploy:**
- Data: 2026-08-17 07:33:02 UTC (04:33 -03)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Push confirmado: 65fbc9f..23a9667 main -> main (3 commits: 2 de código + 1 de docs)
- GitHub Actions run 32006254441 (commit 23a9667): status completed, conclusion success (07:32:20Z → 07:33:08Z)
- Container uidcore-backend-1 recriado: 2026-08-17T07:33:02Z (StartedAt confirmado via docker inspect)
- Migrations pdv: 0001_initial e 0002_sessaocaixa_uniq_sessao_aberta_por_operador aplicadas (showmigrations confirmado)
- Health check: HTTP 200 na raiz, HTTP 401 em /api/v1/financeiro/dashboard/ e /api/v1/pdv/sessoes/ (esperado, requer auth); gunicorn 3 workers up sem crash
- SystemD: Manutenção #36 marcada feito=True via disparar_hotfix --concluir 36
- URL: http://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção

---

### [2026-08-15] — Manutenção #33 — Renomeia Funcionario → Colaborador

**Tarefas executadas:**
- Backend: renomeação de `Funcionario` → `Colaborador` no app `rh` (model, serializer, viewset, urls, migrations, testes)
- Frontend: renomeação de todas as referências `Funcionario`/`funcionario` → `Colaborador`/`colaborador` em `Rh.jsx` (labels, variáveis, chamadas de API)
- Analista atualizou `Especificacao_Hotfix.md`; Brush atualizou `Especificacao_UI_Hotfix.md`

**Arquivos alterados:**
- backend/rh/ (model, serializer, viewset, urls, migration, tests — commit 982757b)
- frontend/src/pages/Rh.jsx (commit 31b1c96)
- Especificacao_Hotfix.md (Analista)
- Especificacao_UI_Hotfix.md (Brush)

**Commits:**
- 982757b — feat(rh): renomeia Funcionario → Colaborador — Manutencao 33
- 31b1c96 — feat(frontend): renomeia Funcionario→Colaborador em Rh.jsx — Manutencao 33
- 1af6215 — docs: Especificacao_Hotfix e UI gerados pelo Analista/Brush — Manutencao 33

**Sentinel:**
- 13/13 testes backend rh passando (0 falhas)
- 9/9 critérios de aceite verificados (CA-01 a CA-09)
- 0 resíduos "funcionari" no frontend
- npm run build: 2164 modules, 0 erros
- Status: APROVADO

**Deploy:**
- Data: 2026-08-15 23:17:44 UTC (20:17 -03)
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Push confirmado: d5f4ed6..1af6215 main -> main
- Container uidcore-backend-1 recriado: 2026-08-15T23:17:44Z (StartedAt confirmado via docker inspect)
- Health check: HTTP 200 na raiz, HTTP 401 em /api/v1/financeiro/dashboard/ (esperado, requer auth)
- SystemD: Manutenção #33 marcada feito=True via disparar_hotfix --concluir 33
- URL: http://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção

---

### [2026-08-15] — Manutenção #32 — Busca rápida de produto em Orçamento e Pedido

**Tarefas executadas:**
- RF-01: fix de posicionamento do dropdown ProdutoAutocomplete — `position: fixed` + `getBoundingClientRect()` resolve corte pelo `overflow-y-auto` do Modal (mesmo padrão das Manutenções #23/#24 no PDV)
- RF-02: novo componente `BuscaProdutoRapida` dentro de `SecaoItens` — campo de busca único no topo da seção de itens, igual ao PDV; busca `/api/v1/produtos/?search=` com debounce 300ms; dropdown com nome, preço BRL e badge "Sem estoque" quando `quantidade_estoque <= 0`; dark mode com tokens navy-*/violet-*
- RF-03: clicar num resultado do campo novo cria linha de item automaticamente (sem precisar de "+ Adicionar Item" antes) — mesmo fluxo do PDV: buscar → clicar → item na lista
- RF-04: botão "+ Adicionar Item" preservado para linhas manuais/avulsas
- RF-05: autocomplete por linha (ProdutoAutocomplete) preservado para troca de produto em linha já criada
- RF-06: atalho Enter com match exato de código de barras adiciona item direto (paridade com RF-17 do PDV)
- Backend: zero alterações — FK produto já correto em ItemOrcamento e ItemPedido desde o início

**Diagnóstico do Analista:**
O vínculo técnico com o banco já funcionava (produto_id salvo corretamente via API). O problema era o modelo de interação: PDV = buscar → clicar → item criado; Orçamento/Pedido = criar linha vazia → buscar dentro dela → clicar. Usuário sentia que "não vinculava direto". Fix é UX, não backend.

**Arquivos alterados:**
- frontend/src/pages/Vendas.jsx (+237 linhas — BuscaProdutoRapida + fix posicionamento dropdown)
- Especificacao_Hotfix.md (atualizado pelo Analista e Loom)
- Especificacao_UI_Hotfix.md (gerado pelo Brush)

**Commits:**
- fb3f437 — feat(frontend): busca rapida de produto em Orcamento e Pedido — Manutencao 32

**Sentinel:**
- Testes Django: 188/188 passando (0 falhas — backend não alterado)
- npm run build: 2164 modules, 0 erros
- CA-01 a CA-08: todos verificados (dropdown sem corte, busca rápida, criação automática de linha, persistência via API, edição de existentes sem regressão)
- Status: APROVADO

**Deploy:**
- Data: 2026-08-15 12:32:25 -03
- Método: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Push confirmado: 982757b..fb3f437 main -> main (2 commits: Manutenção #33 + #32)
- Container uidcore-backend-1 recriado: 2026-08-15 12:32:25 -03
- Health check: HTTP 200 na raiz, HTTP 401 em /api/v1/vendas/orcamentos/ (esperado, requer auth)
- SystemD: Manutenção #32 marcada feito=True via disparar_hotfix --concluir 32
- URL: http://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em produção

---

### [2026-08-14] — Manutencao #31 — Dark Mode + Toggle Dia/Noite

**Tarefas executadas:**
- RF-01: nova paleta navy (60%) + violet (30%) + red (10%) em frontend/tailwind.config.js — darkMode: 'class' habilitado; tokens navy-950/900/800/700/600/500 para superficies e violet-700/600/500/400 para interacao
- RF-02: migração completa para dark mode em 36 arquivos (AppLayout, Header, Sidebar, Button, Card, Input, Select, Modal, Loading, Pagination, ResourceCrud, todas as pages — Dashboard, Financeiro, Clientes, Conciliacao, Vendas, Produtos, Fornecedores, Rh, Administrativo, Agendamento, Portal, Pagamentos, Login — e PDV completo: FrenteDeCaixa, AberturaCaixa, FechamentoCaixa, HistoricoVendas, RelatorioSessoesCaixa e 5 componentes pdv)
- RF-03: toggle ☀️/🌙 no Header (hook useTheme.js com localStorage chave uidcore-theme; padrão escuro na 1ª visita; anti-FOUC script em index.html)
- Fontes Plus Jakarta Sans + DM Sans confirmadas e importadas via index.css (DIV-UI01 resolvida)
- Fix: select option no Linux Chrome/Opera via webkit-appearance em index.css

**Arquivos alterados:**
- frontend/tailwind.config.js (paleta navy/violet, darkMode: 'class')
- frontend/index.html (anti-FOUC script)
- frontend/src/index.css (fontes Google Fonts + fix select option)
- frontend/src/hooks/useTheme.js (novo)
- frontend/src/components/layout/AppLayout.jsx, Header.jsx, Sidebar.jsx
- frontend/src/components/ui/ (Button, Card, Input, Loading, Modal, Pagination, ResourceCrud, Select)
- frontend/src/pages/ (Dashboard, Financeiro, Clientes, Conciliacao, Vendas, Produtos, Fornecedores, Rh, Administrativo, Agendamento, Portal, Pagamentos, Login)
- frontend/src/pages/pdv/ (AberturaCaixa, FechamentoCaixa, FrenteDeCaixa, HistoricoVendas, RelatorioSessoesCaixa + 5 componentes)
- Especificacao_Hotfix.md, Especificacao_UI_Hotfix.md (atualizados pelo Loom/Sentinel)

**Commits:**
- f2db52b — feat(frontend): dark mode + toggle dia/noite — Manutencao 31

**Sentinel:**
- Testes Django: 182/182 passando (0 falhas — backend nao alterado)
- npm run build: limpo (0 erros)
- Criterios de aceite verificados: app abre escuro por padrao, toggle persiste apos reload, contraste legivel nas telas principais (Login, Dashboard, Financeiro com graficos, PDV Frente de Caixa, Clientes, Agendamento)
- Status: APROVADO

**Deploy:**
- Data: 2026-08-14
- Metodo: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Push confirmado: af425f9..f2db52b main -> main
- URL: http://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy via CI/CD (push f2db52b)

---

### [2026-08-06] — Manutencao #24 — 3 bugs de frontend (dropdown overflow, nome_razao_social, grid pagamento)

**Tarefas executadas:**
- Fix overflow de dropdown (conteúdo cortado/escondido em componente de seleção)
- Fix relacionado ao campo `nome_razao_social`
- Fix no grid de pagamento (layout)

**Commits:**
- 7aa7fc2

**Sentinel:**
- 182/182 testes passando (0 falhas)
- 8/8 critérios de aceite verificados
- Status: APROVADO

**Deploy:**
- Data: 2026-08-06 00:17:53 -03
- Metodo: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Push confirmado: commit 7aa7fc2 em origin/main
- Container uidcore-backend-1 recriado as 2026-08-06 00:17:53 -03 — deploy confirmado
- SystemD: Manutencao #24 marcada feito=True via disparar_hotfix --concluir 24
- URL: http://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em producao / ✅ Manutencao fechada

---

### [2026-08-05] — Manutencao #23 — Fix path duplicado na busca de produto e cliente no PDV

**Tarefas executadas:**
- Corrigido path duplicado que causava 404 sempre nas buscas do PDV
- GET /api/v1/produtos/?search=... e GET /api/v1/clientes/?search=... passaram a retornar 200 com resultados reais

**Arquivos alterados:**
- (path duplicado corrigido nas rotas/views do PDV — identificado pelo Sentinel com teste real nos endpoints)

**Commits:**
- 262bc31 — fix(pdv): corrige path duplicado na busca de produto e cliente - Manutencao 23
- 0107426 — docs: registra deploy Manutencao 23 no CLAUDE.md (fix path duplicado PDV)
- 082f8af — docs: registra Especificacao_Hotfix retroativa da Manutencao 23 (fix path duplicado PDV)

**Sentinel:**
- 182/182 testes Django passando (0 falhas)
- GET /api/v1/produtos/?search=Rel → 200, produto real retornado
- GET /api/v1/clientes/?search=Maria → 200, cliente real retornado
- Status: APROVADO

**Deploy:**
- Data: 2026-08-05 19:01:05 UTC (16:01 -03)
- Metodo: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Push confirmado: eef6c69..262bc31 main -> main

**Fechamento formal do ciclo (Pilot, 2026-08-05 ~19:38 UTC):**
- Estado ao assumir: apenas `Especificacao_Hotfix.md` com alteracoes locais
  nao commitadas (documento retroativo da Manutencao 23, escrito pelo
  Sentinel/Analista como roteiro de verificacao); `backend/test_whitelist_pdv.py`
  untracked ignorado por instrucao explicita (residuo da Manutencao 22)
- Commit: 082f8af — apenas `Especificacao_Hotfix.md`
- Push confirmado: 0107426..082f8af main -> main
- CI/CD disparou automaticamente: `uidcore-backend-1` recriado 2026-08-05T19:38:30Z,
  poucos segundos apos o push — deploy real confirmado, sem intervencao manual
- Health check: HTTP 200 na raiz, HTTP 401 em `/api/v1/financeiro/dashboard/` (esperado, requer auth)
- SystemD: Manutencao #23 marcada `feito=True` via `disparar_hotfix --concluir 23`
  (1 notificacao IMPEDIMENTO_ESTEIRA resolvida junto)
- URL: http://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em producao / ✅ Manutencao fechada
- Container uidcore-backend-1 recriado as 2026-08-05T19:01:05Z (16:01 -03)
- Health check: HTTP 401 em /api/v1/financeiro/dashboard/ (esperado, requer auth)
- SystemD: Manutencao #23 marcada feito=True via disparar_hotfix --concluir 23
- URL: http://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em producao

---

### [2026-08-05] — Manutencao #22 — Fix PATCH 405 em VendaViewSet (vincular cliente + editar item PDV)

**Tarefas executadas:**
- Fix PATCH 405 em VendaViewSet: acoes `vincular_cliente` e `editar_item` nao aceitavam PATCH (metodo nao declarado)
- Whitelist de campos protegidos no PATCH generico: tentativa de alterar status/operador via PATCH e bloqueada
- vincular/desvincular cliente confirmado no banco (Sentinel testou de verdade)
- editar quantidade de item: valor_total recalculado corretamente

**Arquivos alterados:**
- backend/pdv/views.py (VendaViewSet — declaracao PATCH + whitelist)
- backend/pdv/tests.py (testes cobrindo vincular, desvincular, editar, whitelist)

**Commits:**
- 03a85a9 — fix(pdv): PATCH 405 em vincularCliente e editarItem — Manutencao 22

**Sentinel:**
- 182/182 testes Django passando (0 falhas)
- vincular/desvincular cliente confirmado no banco
- editar quantidade com valor_total recalculado confirmado
- whitelist bloqueando PATCH de campos protegidos (status/operador) confirmada
- Status: APROVADO

**Deploy:**
- Data: 2026-08-05 17:33:58 UTC (14:33 -03)
- Metodo: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Push confirmado: 0d96a8b..03a85a9 main -> main
- Container uidcore-backend-1 recriado as 2026-08-05T17:33:56Z (14:33 -03)
- Gunicorn: 3 workers up, sem crash
- Health check: HTTP 401 em /api/v1/financeiro/dashboard/ (esperado, requer auth)
- SystemD: Manutencao #22 marcada feito=True via disparar_hotfix --concluir 22
- URL: http://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em producao

---

### [2026-08-05] — Manutencao #21 — Ajustes PDV pos-lancamento (RF-17 a RF-23)

**Tarefas executadas:**
- RF-17: Enter no campo de busca da FrenteDeCaixa com match exato de codigo_barras adiciona produto ao carrinho sem clique (+ fix de race condition com debounce cancelado)
- RF-18/19/20: ModalScannerCamera.jsx — botao camera, leitura via @zxing/library, permissao negada trata com toast
- RF-21/22: AberturaCaixa exibe operador logado + data/hora atual + label Fundo de Troco
- RF-23: bug sessao_caixa — criarVenda() redireciona para /pdv/abertura com mensagem amigavel em vez de erro cru
- Grupo 5 UI: Card Carrinho com altura reduzida + SplitPagamento com espacamento aumentado
- Fix pontual pos-Sentinel: RF-17 leitor fisico de codigo de barras nao adicionava produto ao carrinho

**Arquivos alterados:**
- frontend/src/pages/pdv/FrenteDeCaixa.jsx
- frontend/src/pages/pdv/AberturaCaixa.jsx
- frontend/src/pages/pdv/components/SplitPagamento.jsx
- frontend/src/pages/pdv/components/ModalScannerCamera.jsx (novo)
- frontend/package.json + package-lock.json (@zxing/library adicionada)

**Commits:**
- a762efb — feat(frontend): ajustes PDV pos-lancamento (RF-17 a RF-23) - Manutencao 21
- 3d649d4 — fix(pdv): RF-17 leitor fisico de codigo de barras nao adicionava produto ao carrinho

**Sentinel:**
- 179/179 testes Django passando (0 falhas, backend nao alterado)
- npm run build limpo (2163 modules, 0 erros)
- 8/8 criterios de aceite verificados
- Status: APROVADO

**Deploy:**
- Data: 2026-08-05 16:34:53 UTC (13:34 -03)
- Metodo: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Push confirmado: origin/main em 3d649d4
- Container uidcore-backend-1 recriado as 2026-08-05T16:34:53Z
- SystemD: Manutencao #21 marcada feito=True via disparar_hotfix --concluir 21
- URL: http://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em producao

---

### [2026-08-05] — Manutencao #15 — Modulo PDV completo

**Tarefas executadas:**
- RF-01 a RF-16: modulo PDV implementado do zero (backend + frontend)
- Backend: app `pdv` criada com models SessaoCaixa, VendaPDV, ItemVendaPDV, EstornoReceita; migrations geradas; testes unitarios (22 testes cobrindo todos os RFs)
- Frontend: telas AberturaCaixa, FrenteDeCaixa, FechamentoCaixa, HistoricoVendas, RelatorioSessoes; componentes; rotas; item de sidebar
- Fix pontual pos-Sentinel: limpeza de prefetch cache stale em finalizar e cancelar venda

**Arquivos alterados:**
- backend/pdv/ (app completa: models, serializers, views, urls, signals, tests, admin)
- backend/config/settings.py (pdv adicionado em INSTALLED_APPS)
- backend/config/urls.py (rotas pdv registradas)
- frontend/src/pages/ (AberturaCaixa, FrenteDeCaixa, FechamentoCaixa, HistoricoVendas, RelatorioSessoes)
- frontend/src/routes/index.jsx
- frontend/src/components/layout/Sidebar.jsx

**Commits:**
- 69b4c6e — feat(frontend): PDV Manutencao 15 — HistoricoVendas, RelatorioSessoes, rotas, sidebar
- 95e30b1 — feat(backend): PDV Manutencao 15 — EstornoReceita, fiacao pdv app, migrations, tests
- ccc2b3e — feat(frontend): PDV Manutencao 15 — telas AberturaCaixa, FrenteDeCaixa, FechamentoCaixa e componentes
- b01eb4f — fix(pdv): limpa prefetch cache stale em finalizar e cancelar venda

**Sentinel:**
- 179/179 testes passando (0 falhas)
- 22 testes do modulo pdv cobrindo RF-01 a RF-16
- 0 regressao em modulos existentes
- Status: APROVADO

**Deploy:**
- Data: 2026-08-05 14:43 UTC (11:43 -03)
- Metodo: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Push confirmado: bbbd27e..b01eb4f main -> main
- Container uidcore-backend-1 recriado as 2026-08-05T14:42:50Z
- Health check: HTTP 401 em /api/v1/financeiro/dashboard/ (esperado, requer auth)
- SystemD: Manutencao #15 marcada feito=True via disparar_hotfix --concluir 15
- URL: http://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em producao

---

### [2026-08-03] — Manutencao #13 — Correcao de 3 bugs contabeis de CARTEIRA

**Tarefas executadas:**
- Bug 1: _saldo_total_contas() incluia contas do tipo CARTEIRA no saldo disponivel, inflando o patrimonio — corrigido com filtro excludindo CARTEIRA
- Bug 2: calcular_balanco() nao calculava nem exibia a divida de cartao de credito — corrigido com nova funcao _divida_cartao_credito() e inclusao em passivo.circulante
- Bug 3: NameError em views.py linha 675 (indicadores['saldo_total'] referenciava variavel inexistente) — corrigido para o campo correto

**Arquivos alterados:**
- backend/financeiro/relatorios.py (_saldo_total_contas exclui CARTEIRA, nova _divida_cartao_credito, calcular_balanco inclui cartao_credito_a_pagar)
- backend/financeiro/views.py (linha 675 corrigida, bloco inline morto removido)
- backend/financeiro/tests.py (9 novos testes CA-01 a CA-06)

**Commits:**
- 47c7830 — fix(financeiro): corrige 3 bugs contabeis de CARTEIRA - Manutencao 13
- 1fa75a2 — fix(financeiro): corrige NameError saldo_total e teste delete CARTEIRA - Manutencao 13

**Sentinel:**
- 157 testes passando (0 falhas)
- 9/9 criterios de aceite verificados (CA-01 a CA-06 + testes adicionais)
- Status: APROVADO

**Deploy:**
- Data: 2026-08-03 21:31:36 UTC (18:31 -03)
- Metodo: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Push confirmado: 450ce11..1fa75a2 main -> main
- Container uidcore-backend-1 recriado as 2026-08-03T21:31:36Z
- Health check: HTTP 200 na raiz, HTTP 401 em /api/v1/financeiro/dashboard/ (esperado, requer auth)
- URL: http://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: Aprovado por Sentinel / Deploy confirmado em producao

---

### [2026-07-31] — Manutencao #12 — Correcao de autocomplete de produto em Orcamento e Pedido

**Tarefas executadas:**
- Fix de autocomplete de produto nas telas de Orcamento e Pedido (puramente frontend)
- Backend nao alterado nesta manutencao

**Arquivos alterados:**
- frontend (componentes de Orcamento e Pedido — autocomplete de produto)

**Commit:**
- 8e32224 — fix(frontend): corrige autocomplete de produto em Orcamento e Pedido - Manutencao 12

**Sentinel:**
- 148 testes Django passando (0 falhas)
- npm run build limpo (1942 modules, 0 erros)
- 4/4 criterios de aceite atendidos
- Status: APROVADO

**Deploy:**
- Data: 2026-07-31 17:39:59 UTC (14:39 -03)
- Metodo: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Push confirmado: 688ce98..8e32224 main -> main
- Container uidcore-backend-1 recriado as 2026-07-31T17:39:59Z
- Health check: HTTP 200 na raiz, HTTP 401 em /api/v1/financeiro/dashboard/ (esperado, requer auth)
- Fix e puramente frontend — bundle reconstruido pelo CI/CD a partir do commit 8e32224
- SystemD: Manutencao #12 nao possui ID proprio no banco (fix tratado como continuacao do ciclo #11, ID banco 11 ja marcado feito=True)
- URL: http://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: Aprovado por Sentinel / Deploy confirmado em producao

### [2026-07-31] — Manutencao #11 — Fases A/B/C/D backend + frontend

**Tarefas executadas:**
- Fases A, B, C e D implementadas no backend e frontend
- 14 migrations geradas e aplicadas (0 pendentes pos-deploy)
- Frontend reconstruido com 1942 modules, 0 erros de build

**Commits:**
- 665fa2f — feat(backend): Manutencao #11 — Fases A/B/C/D backend
- 300c240 — feat(frontend): Manutencao 11 - Fases A/B/C/D

**Sentinel:**
- 148 testes unitarios + 48 testes de integracao passando (0 falhas)
- 14 migrations aplicadas
- 7/7 criterios de aceite atendidos
- npm run build limpo (1942 modules, 0 erros)
- Status: APROVADO

**Deploy:**
- Data: 2026-07-31 15:29 UTC (12:29 -03)
- Metodo: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml)
- Container uidcore-backend-1 recriado as 2026-07-31T15:29:30Z
- Bundle frontend: index-ZvF2W9qN.js (429 KB, Jul 31 15:29) — rebuild confirmado
- Health check: HTTP 200 na raiz, HTTP 401 em /api/v1/financeiro/dashboard/ (esperado)
- Migrations pendentes pos-deploy: 0
- Ponto critico: imagem Docker reconstruida pelo CI/CD a partir dos commits 665fa2f e 300c240 (nao imagem antiga)
- SystemD: Manutencao #11 marcada feito=True via disparar_hotfix --concluir 11
- URL: http://uidcore.uidsoftware.com.br (porta interna 8006)
- Status: Aprovado por Sentinel / Deploy confirmado em producao

---

### [2026-07-30] — Manutencao #10 — Tela de Conciliacao Bancaria (frontend)

**Tarefas executadas:**
- Tela de Conciliacao Bancaria implementada em React (historico de conciliacoes + upload de extrato + detalhe/confirmar item pendente + CRUD de Padroes Seguros)
- Rota /conciliacao registrada dentro do ProtectedRoute
- Item de menu "Conciliação" (🔄) adicionado na Sidebar logo apos "Financeiro" (emoji intencional — DIV-UI03 ja documentada como decisao de projeto, nao lucide-react)
- Backend nao foi alterado nesta manutencao (endpoints de conciliacao ja existiam, consumidos como estavam)

**Arquivos alterados:**
- frontend/src/pages/Conciliacao.jsx (novo)
- frontend/src/routes/index.jsx
- frontend/src/components/layout/Sidebar.jsx

**Commit:**
- 43a4fa8 — feat(frontend): tela de Conciliacao Bancaria - Manutencao 10

**Sentinel (relatorio completo):**
- Ambiente de teste isolado (docker compose -p uidcore-test, portas 8007/5435) subido e destruido sem afetar producao (8006)
- 97/97 testes Django passando (0 falhas) — backend nao alterado, validado integro pos-migrations
- Fluxo real de upload testado ponta a ponta com PDF real no formato do parser C6: POST /api/v1/financeiro/conciliacoes/upload/ → 201, 3 itens extraidos corretamente
- 401 sem token, 400 com mensagem legivel em campo obrigatorio faltando, 405 em tentativa de DELETE/POST direto em /conciliacoes/{id}/ (ReadOnlyModelViewSet) — todos confirmados
- CRUD completo de Padroes Seguros testado via API real (criar ENTRADA/SAIDA, listar, editar PATCH, excluir = soft delete)
- Confirmar item FALTANDO_SISTEMA testado via API real (contador de divergencias_restantes cai de 3 para 2)
- Revisao linha a linha: serializers batendo com o consumo do frontend, RN-01 (campo natureza oculto quando tipo=SAIDA), RN-02 (botao Confirmar so em FALTANDO_SISTEMA && !confirmado), RNF-03 (responsivo mobile/desktop), RNF-04 (.catch + extractErrorMessage em toda chamada), RNF-05 (vite build limpo, 1941 modules, 4.32s)
- 11/11 Criterios de Aceite (CA-01 a CA-11) do Especificacao_Hotfix.md verificados e passando
- **Status: APROVADO — 0 falhas**

**Deploy:**
- Metodo: git push origin main → CI/CD GitHub Actions (.github/workflows/deploy.yml) → SSH do runner do GitHub na VPS, zero SSH manual do Pilot
- Push confirmado: a72f371..43a4fa8 main -> main
- Deploy confirmado ponta a ponta (diagnostico pos-push, sem intervencao manual): container uidcore-backend-1 recriado as 2026-07-30 09:17:52 UTC (06:17 -03), HEAD do repo na VPS em 43a4fa8, bundle do frontend servido pelo nginx contem a tela nova (grep -i conciliacao nos assets), health check HTTP 200 na raiz e HTTP 401 (esperado, requer auth) no endpoint do dashboard
- URL: http://uidcore.uidsoftware.com.br (porta interna 8006 — verificar vhost/dominio definitivo no nginx-proxy)
- Status: ✅ Aprovado por Sentinel / ✅ Deploy confirmado em producao

### [2026-07-30] — Manutencao #9 — Correcao de divergencias pos-Blueprint/Brush

**Tarefas executadas:**
- DIV01: confirmado que pasta conciliacao/ nao existe — nenhuma acao necessaria
- DIV02: Dashboard.jsx integrado com endpoint real GET /api/v1/financeiro/dashboard/
- DIV04: AcessoPortalCliente e PadraoSeguroConciliacao padronizados para BaseModel (ativo→is_active, criado_em→created_at)
- DIV05: MetodoPagamento e Agenda sem campo ativo proprio (is_active herdado do BaseModel)
- DIV07: 9 serializers padronizados com id = IntegerField(source=pk, read_only=True) como primeiro campo
- DIV08: HistoricoCliente e ItemConciliacao herdam BaseModel (created_at, updated_at, is_active)
- DIV-UI01: fontes Plus Jakarta Sans + DM Sans configuradas (index.html, tailwind.config.js, index.css)
- DIV-UI02: overflow-hidden removido do root do AppLayout
- DIV-UI04: lucide-react confirmado e persistido no package.json
- Suspenso: DIV03 (Portal CLIENTE), DIV10 (endpoint usuarios), DIV-UI03 (emojis Sidebar)

**Commits:**
- e74774f — fix(models): padroniza BaseModel e serializers (DIV04/05/07/08) - Manutencao 9
- 21636cb — fix(frontend): fontes Uid, overflow-hidden, Dashboard real (DIV-UI01/02/DIV02) - Manutencao 9
- 398b407 — fix(service+tests): atualiza referencias de campo pos-BaseModel - Manutencao 9
- e05845b — docs: persiste Especificacao_Hotfix da Manutencao 9

**Migrations criadas (5 apps):**
- portal/0003_portal_basemodel.py + 0004_portal_basemodel_cleanup.py
- agendamento/0003_agenda_remove_ativo.py
- financeiro/0004_financeiro_basemodel.py + 0005_financeiro_basemodel_cleanup.py
- clientes/0003_historico_cliente_basemodel.py + 0004_historico_basemodel_cleanup.py
- pagamentos/0003_metodo_pagamento_remove_ativo.py

**Sentinel:** APROVADO (23 CAs verificados, 0 issues, container rebuiltado)

**Deploy:**
- Data: 2026-07-30
- Metodo: git push origin main → CI/CD GitHub Actions
- URL: http://uidcore.uidsoftware.com.br (ou verificar no nginx-proxy)
- Status: entregue ao CI/CD

---

### [2026-07-28] — Manutenção #8 — Reexecução completa do Fluxo 1 (todos os agents)

**Contexto:** Fluxo 1 havia rodado incompleto na primeira vez (direto Forge+Loom
sem Analista, doc-generator, Blueprint, Brush). Esta execução refez o pipeline
completo retroativamente, documentando o sistema já em produção. Nenhum código
foi alterado — apenas documentação foi gerada e registrada.

**Agents executados:**
- Analista: Levantamento_Requisitos.md + usecase.md + classes.md + activity.md
- doc-generator: 8 documentos em /docs/ (01_visao_geral ate 08_glossario)
- Blueprint: Blueprint.md (671 linhas, 35 endpoints, 14 ADRs) + ADRs.md (542 linhas)
- Brush: design_system.md (622 linhas, 6 divergencias UI identificadas)
- Sentinel: APROVADO — 38 migrations, 33 models, 15 artefatos confirmados

**Artefatos registrados no SystemD (AT#2):**
- IDs 8-11: Analista (levantamento_requisitos, uml_usecase, uml_classes, uml_activity)
- IDs 12-19: doc-generator (8 documentos estruturais)
- ID 20: Brush (design_system)
- IDs 21-22: Blueprint (blueprint, ADRs)
- Total: 15 artefatos vinculados a ArquiteturaTecnica#2

**Arquivos gerados em disco:**
- /var/www/uidcore/Levantamento_Requisitos.md (18.7 KB)
- /var/www/uidcore/usecase.md (5.6 KB)
- /var/www/uidcore/classes.md (11.1 KB)
- /var/www/uidcore/activity.md (10.1 KB)
- /var/www/uidcore/Blueprint.md (29 KB)
- /var/www/uidcore/ADRs.md (17.9 KB)
- /var/www/uidcore/design_system.md (24 KB)
- /var/www/uidcore/docs/ (8 arquivos: 01 a 08)

**Divergencias documentadas (10 itens, nenhuma bloqueante):**
- DIV01: pasta conciliacao/ vazia no disco
- DIV02: Dashboard.jsx com metricas estaticas
- DIV03: Portal sem telas para perfil CLIENTE
- DIV04/05: campos ativo vs is_active inconsistentes em 3 models
- DIV07: serializers usando read_only_fields em vez de IntegerField(source=pk)
- DIV08: 2 models sem herdar BaseModel
- DIV10: endpoint de listagem de usuarios ausente
- Brush: fontes Uid (Plus Jakarta Sans + DM Sans) ausentes no frontend
- Brush: overflow-hidden no AppLayout root (violacao de regra global)
- Brush: emojis na Sidebar em vez de Lucide icons

**Status:** Documentacao completa gerada e validada. Sistema em producao inalterado.
Proxima etapa: corrigir divergencias na Manutencao #9 (a priorizar com Luiz Eduardo).

---

### [2026-07-27] — Manutenção #7 (Fases D+E) fechada de vez + limpeza de branches órfãs

**Contexto:** Fases D (conciliação bancária) e E (Vendas, Pagamentos, RH,
Agendamento, Administrativo, Portal do Cliente) foram implementadas e
deployadas em 26/07 (commits `168c332` backend, `f47cea2` frontend). O
disparo automático via `disparar_hotfix.py` tinha esgotado 3 tentativas em
23/07 (bloqueio recorrente do classificador de segurança do Claude Code em
sessões `-p` sem TTY) — o usuário autorizou explicitamente concluir **sem
esteira**: trabalho continuado direto, commitado em `main`, CI/CD real
disparou sozinho a cada push.

**Commits desta rodada final (25-27/07):**
- `168c332` — backend completo Fases D+E (conciliação + 6 módulos)
- `f47cea2` — frontend completo dos 6 módulos + 2 bugs reais (boolean
  ausente em multipart vira `False`; `CobrancaViewSet`/`DocumentoViewSet`
  só aceitavam multipart, rejeitavam JSON puro)
- `b92d039` — fix: migration faltando pro campo `nome_razao_social` opcional
- `d26e3e5` — feat: todos os campos opcionais exceto conta no Financeiro
- `4579225` — fix: mensagem real de erro da API em vez de texto genérico
- `e8a0567` — fix: remove strings vazias do payload antes de enviar

**Confirmado deployado:** timestamp de criação do container
`uidcore-backend-1` e do build do frontend servido pelo nginx batem
exatamente com o horário do commit `e8a0567` (27/07 01:06 -03) — CI/CD
rodou sozinho, sem intervenção manual de deploy.

**O que ficou pendurado e foi limpo em 27/07 (ajuste de estado/higiene,
fora do escopo de código de produto):**
- `Manutencao.feito` continuava `False` no banco do SystemD mesmo com tudo
  em produção — handoff automático Sentinel→Pilot nunca fechou o ciclo
  (mesmo padrão recorrente já visto nas rodadas anteriores desta
  manutenção). Marcado `feito=True` manualmente.
- 3 branches `climpire/*` órfãs (`28b7159d`, `7c176f53`, `8889a134`) e os
  worktrees correspondentes em `.climpire-worktrees/` — todas eram
  ancestrais de `main` sem nenhum commit único (o trabalho real foi
  commitado direto em `main`, não nessas branches) — deletadas.
- Diff pendente em `frontend/package.json`/`package-lock.json` (só
  reordenação alfabética de dependências, sem mudança de versão real) —
  descartado.

**Regra pra próxima vez que a esteira travar numa manutenção multi-fase:**
se o usuário autorizar concluir sem esteira, confirmar sempre o deploy
real (timestamp do container/build batendo com o commit) antes de
considerar pronto, e lembrar de marcar `feito=True` manualmente no banco —
o pipeline automático não faz isso sozinho quando o trabalho final não
passou por Sentinel/Pilot formalmente.

---
