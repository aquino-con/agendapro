# AgendaPro — Agenda inteligente para profissionais

Sistema de agenda em **Python + SQLite**, feito para rodar **no computador do profissional**
(100% funcional sem internet) e, quando houver conexão, sincronizar com Google Agenda,
enviar lembretes por WhatsApp e copiar backup para a nuvem.

* Interface **PySide6/Qt** em tema **claro**, toda em **português do Brasil**;
* Banco **SQLite em modo WAL**, com índices, migrações versionadas e backup automático;
* Empacotamento em **`AgendaPro.exe`** com PyInstaller (portátil, sem instalação).

![Dashboard do AgendaPro](capturas/01-dashboard.png)

As telas foram aprovadas antes da codificação — os mockups vetoriais estão em
[mockups/](mockups) e as capturas do sistema real em [capturas/](capturas).

> **Executável pronto:** baixe o `AgendaPro.exe` na aba
> [Releases](../../releases) — é portátil, não precisa instalar. O `.exe` **não** fica no
> repositório (48 MB); ele é gerado por `scripts/build_exe.py`.

---

## 1. Como executar

```powershell
# direto do código-fonte
python -m app.main

# com dados de exemplo (profissionais, serviços, clientes e uma semana de agenda)
python -m app.main --demo
```

Requisitos: **Python 3.12+** e as dependências em [`requirements.txt`](requirements.txt).

```powershell
python -m pip install -r requirements.txt
```

Na primeira execução o sistema pergunta se você quer carregar os dados de exemplo.
A pasta `dados/` é criada automaticamente com o banco `agenda.db` e a pasta `backups/`.
Essa pasta está no `.gitignore`: **seus dados nunca vão para o repositório**.

### Executável

```powershell
python scripts/build_exe.py            # gera dist/AgendaPro.exe (arquivo único)
python scripts/build_exe.py --onedir   # gera dist/AgendaPro/ (abre mais rápido)
```

O `.exe` cria (ou reaproveita) a pasta `dados/` **ao lado do executável** — para levar
seus dados para outro computador, basta copiar essa pasta.

Para conferir que o pacote está íntegro (abre todas as telas, cria o banco e gera uma imagem
em `dados/autoteste.png`):

```powershell
dist\AgendaPro.exe --autoteste
python scripts/verificar_banco.py dist\dados\agenda.db   # confere esquema e migrações
```

> Atenção: o `build_exe.py` empacota `app/db` inteiro (esquema **e** migrações).
> Se um arquivo `.sql` novo for criado, ele já entra no pacote automaticamente;
> rodar o `--autoteste` depois de compilar é o que garante que nada ficou de fora.

---

## 2. Recursos

| Área | O que faz |
|---|---|
| **Dashboard** | Atendimentos do dia, taxa de ocupação, receita prevista, horários livres e alertas inteligentes calculados a partir dos dados reais |
| **Agenda** | Visões de **dia, semana e mês**; blocos coloridos por serviço; linha do "agora"; almoço e fora de expediente sombreados; clique no horário vazio já abre o agendamento preenchido; **impressão da agenda do dia/semana** |
| **Agendamentos** | Filtros por situação e profissional, busca, exportação CSV, **impressão de recibo** e edição em dois cliques |
| **Novo agendamento** | Sugestão automática de horários livres, validação de conflito, resumo com valor e agendamento de lembrete |
| **Clientes** | Cadastro, ficha lateral com histórico, total gasto, ticket médio, aniversariantes do mês |
| **Serviços** | Catálogo com duração, preço e cor usada na agenda |
| **Produtos e PDV** | Estoque com alerta de reposição, **lote e validade com FEFO**, **kits e combos**, entrada/saída/ajuste auditáveis, **PDV de balcão** (código de barras, atalhos, favoritos, carrinho editável, **venda suspensa**) e conferência/cancelamento de vendas com devolução de estoque |
| **Profissionais** | Equipe, comissão e desempenho (atendimentos, receita e horas de agenda) |
| **Financeiro** | Receitas x despesas (6 meses, serviços + produtos), formas de pagamento, lançamentos, metas e valores a receber |
| **Comissões** | Fechamento por profissional com **percentuais separados** (serviço e produto), conferência lançamento por lançamento e folha em PDF |
| **Relatórios** | Evolução diária com **dois eixos** (atendimentos e receita), mix de serviços e ranking da equipe |
| **Configurações** | Dados da empresa, horário de funcionamento, **backup automático diário com retenção configurável**, banco local, **regras do PDV** e integrações |

### PDV de balcão

Pensado para vender rápido, sem tirar a mão do teclado:

* **Leitura de código de barras / SKU**: passe o leitor (que digita e dá Enter) ou digite o
  código/nome e pressione Enter — o produto entra direto no carrinho;
* **Favoritos**: os mais vendidos dos últimos 90 dias ficam em botões na própria tela;
* **Atalhos**: `F2` foca o código, `F3` a busca, `Del` remove o item, `+`/`−` ajustam a quantidade,
  `F4` finaliza;
* **Carrinho editável**: duplo clique em QTD, UNIT. ou DESC. edita a linha e recalcula o total
  (desconto por item, não só o geral);
* **Estoque na linha**: mostra o saldo que restaria, em vermelho quando ficaria negativo.

### Fechamento unificado (atendimento + produtos)

O botão **"Concluir e receber"**, no painel do agendamento, abre um único caixa:

* mostra o resumo do atendimento (cliente, serviço, profissional, valor) e o **carrinho de
  produtos** na mesma tela;
* **divide o pagamento** entre quantas formas o cliente usar (Pix + dinheiro, cartão + dinheiro…),
  com botão que completa automaticamente o valor que falta;
* calcula o **troco** — que só é aceito quando há dinheiro envolvido;
* grava tudo em uma transação: venda de produtos, baixa de estoque, pagamentos por forma,
  conclusão do atendimento e registro em auditoria;
* oferece imprimir o recibo logo após concluir.

### Lote e validade (opcional por produto)

Produtos que vencem podem ser marcados com **"Controla validade"** no cadastro. A partir daí:

* cada **entrada** exige **lote** e **validade** (lote sem data também é aceito);
* a **saída consome FEFO** — primeiro o lote que vence antes; lotes sem validade ficam por último;
* **venda de lote vencido é bloqueada**, sem exceção de autorização: o operador precisa dar baixa
  como perda ou ajustar o lote;
* a tela **Lotes e validade** mostra saldo válido, vencido, dias para vencer e permite
  **ajustar por lote** ou **dar baixa nos vencidos** (registrado em auditoria);
* o **disponível válido** é o que conta para vender: se o físico cobre o pedido mas o válido não,
  a venda é recusada com a explicação;
* alertas de vencimento aparecem no **dashboard** e na tela de produtos, com o valor de custo
  parado em produto vencido.

Quem não marca continua com **saldo único**, exatamente como antes — a soma dos lotes é comparada
com o saldo do produto em cada tela e há teste garantindo que nunca divergem.

### Regras de venda (Configurações → Regras do PDV)

* **Limite de desconto**: acima do percentual configurado, o PDV pede autorização com **nome de quem
  autoriza** e **motivo**, gravando o registro em auditoria;
* **Estoque insuficiente**: quatro políticas — *permitir com autorização* (padrão), *bloquear*,
  *permitir sempre* ou *tratar como encomenda*;
* **Vendas de produtos**: tela para conferir item por item, editar (ajustando o estoque nas duas
  pontas), cancelar com motivo e imprimir/salvar o **comprovante da venda**.

### Integridade do caixa

O dinheiro entra sempre por `pagamentos` (uma linha por forma). Quando a venda de produtos faz parte
de um fechamento, o pagamento é vinculado a ela (`pagamentos.venda_id`) e o financeiro **não soma a
mesma entrada duas vezes** em "recebido" — há teste automatizado cobrindo exatamente esse caso.

### Comissões

Cada profissional tem **dois percentuais próprios**: um sobre serviços e outro sobre produtos
(Profissionais → Comissão em serviços / Comissão em produtos). As regras do fechamento:

* **serviço** — comissão sobre atendimentos **concluídos** no período;
* **produto** — comissão sobre as vendas **ligadas a um atendimento** do profissional. Venda de
  balcão sem atendimento é receita da loja e **não gera comissão**;
* atendimentos e vendas cancelados ficam fora da conta;
* a tela mostra receita, comissão e **percentual efetivo** por profissional, o recebido por forma de
  pagamento e as vendas por dia;
* **Conferir lançamentos** abre a lista que compõe a comissão (serviço a serviço, venda a venda) com
  opção de salvar em PDF;
* **Exportar folha** gera CSV e **Salvar folha em PDF** gera o documento para assinar.

### Kits e combos

Um **kit** é um item vendável com **preço próprio**, composto por outros produtos:

* ao vender, o estoque baixa **dos componentes** — respeitando lote/FEFO quando o componente
  controla validade;
* **faltando qualquer componente, a venda é recusada** indicando qual item faltou e quanto há;
* a tela de kits mostra custo dos componentes, soma avulsa, margem e **quanto o cliente economiza**;
* o kit aparece no PDV na busca, no código/nome e nos atalhos de favoritos, e entra na
  **comissão de produtos** do profissional normalmente;
* produto que faz parte de kit ativo não pode ser apagado (garantido por chave estrangeira no banco).

### Venda suspensa

Carrinho guardado para o cliente que foi buscar dinheiro ou esqueceu a carteira:

* **Suspender** pede uma identificação e guarda os itens, quantidades, preços e descontos já
  negociados — **sem baixar estoque**;
* **Retomar (N)** mostra quantos carrinhos estão guardados e devolve o carrinho montado;
* o diálogo lista quando foi suspenso, a identificação, a quantidade de itens e o total, além de
  permitir descartar o carrinho.

### Rotinas automáticas (em segundo plano)

* **Backup diário**: na primeira abertura do dia o sistema gera uma cópia consistente do banco
  (API de backup do SQLite) e mantém apenas os últimos *N* dias (padrão 30, configurável);
* **Limpeza de backups antigos** conforme a retenção escolhida;
* **Sincronização periódica**: a cada 5 minutos a fila `sync_fila` é enviada se houver internet e
  servidor configurado — a verificação de rede roda em **thread separada**, então a janela nunca
  congela;
* **Avisos**: a barra lateral mostra conexão, tamanho da fila, lembretes pendentes e data do último
  backup; a barra inferior confirma cada backup criado.

### Impressão

* **Recibo do atendimento**: dados do cliente, serviço, profissional, horário, produtos vendidos,
  pagamentos lançados e total — com aviso de "documento não fiscal";
* **Agenda do dia ou da semana**: lista completa com horas, contatos, situação e total previsto;
* Saída por **impressora** (inclui "Microsoft Print to PDF") ou **arquivo PDF** gerado com
  `QPdfWriter` — que não depende do spooler de impressão e funciona também em sessão remota.

### Integrações (todas opcionais)

* **WhatsApp** — gera a mensagem de confirmação/lembrete pronta (`wa.me`), sem depender de API paga;
* **Google Agenda** — exporta `.ics` para importar na conta (e guarda Client ID/token para sincronização);
* **Backup em nuvem** — copia o banco para uma pasta sincronizada (Drive/OneDrive/Dropbox);
* **Pix** — gera o *copia e cola* (BR Code) com a chave cadastrada;
* **Servidor de sincronização** — fila `sync_fila` acumula as alterações e envia quando houver internet
  e um endereço configurado. **Sem internet nada se perde**: tudo continua funcionando localmente.

---

## 3. Estrutura do projeto

```
agenda_py/
├─ app/
│  ├─ main.py              # ponto de entrada (login + janela principal + autoteste)
│  ├─ config.py            # pastas, preferências e constantes
│  ├─ utils.py             # formatação pt-BR (moeda, datas, telefone, WhatsApp)
│  ├─ db/
│  │  ├─ schema.sql        # esquema inicial (tabelas, índices, visão)
│  │  ├─ sql/002_produtos_estoque.sql   # migração 2: produtos, estoque, vendas
│  │  ├─ connection.py     # conexão SQLite (WAL), transações e backup
│  │  ├─ migrations.py     # migrações versionadas (PRAGMA user_version)
│  │  └─ repositories.py   # todo o SQL da aplicação
│  ├─ domain/
│  │  ├─ models.py         # dataclasses das entidades
│  │  └─ agenda.py         # regras: conflito, horários livres, status, resumos
│  ├─ services/
│  │  ├─ seguranca.py      # PBKDF2-HMAC-SHA256 para a senha de acesso
│  │  ├─ backup.py         # backup, restauração e exportação CSV
│  │  ├─ rotinas.py        # backup diário, retenção e sincronização por lote
│  │  ├─ impressao.py      # recibo, agenda do dia e geração de PDF
│  │  ├─ integracoes.py    # internet, WhatsApp, nuvem, Google, Pix, sincronizador
│  │  └─ seed.py           # dados de exemplo
│  └─ ui/
│     ├─ theme.py          # paleta clara + QSS global
│     ├─ icons.py          # ícones vetoriais gerados em código
│     ├─ widgets.py        # cartões, chips, KPIs, tabelas
│     ├─ charts.py         # gráficos desenhados com QPainter
│     ├─ dialogs.py        # diálogos de cadastro (inclusive o PDV)
│     ├─ agendador.py      # rotinas automáticas + thread de rede
│     ├─ login.py          # tela de acesso / primeira conta
│     ├─ main_window.py    # barra lateral, barra superior e navegação
│     └─ pages/            # as 10 telas
├─ tests/                  # 66 testes (regras + fumaça da interface)
├─ scripts/
│  ├─ build_exe.py         # empacotamento .exe
│  └─ captura_telas.py     # gera capturas das telas reais
├─ mockups/                # SVGs aprovados + galeria + gerador
└─ dados/                  # criado em tempo de execução (banco e backups)
```

---

## 4. Banco de dados

* **SQLite** com `journal_mode=WAL`, `synchronous=NORMAL`, `foreign_keys=ON` e `busy_timeout=10000`;
* Esquema **versionado** (`PRAGMA user_version`): `schema.sql` corresponde à versão 1 e
  `app/db/sql/002_produtos_estoque.sql` à versão 2 — bancos antigos são migrados sozinhos ao abrir;
* Índices pensados para as consultas do dia a dia:
  `agendamentos(inicio)`, `agendamentos(profissional_id, inicio)`, `agendamentos(cliente_id, inicio)`,
  `clientes(nome)`, `clientes(telefone)`, `pagamentos(data)`, `lembretes(status, enviar_em)`,
  `estoque_movimentos(produto_id, criado_em)`, `vendas(data)`;
* Visões de apoio: `vw_agenda_detalhada` (agenda com nomes) e `vw_produtos_estoque`
  (saldo, situação e total vendido por produto);
* Tabelas: `clientes`, `profissionais`, `servicos`, `agendamentos`, `pagamentos`, `despesas`,
  `produtos`, `vendas`, `venda_itens`, `estoque_movimentos`, `horarios_funcionamento`, `bloqueios`,
  `lembretes`, `sync_fila`, `auditoria`, `configuracoes`, `usuarios`;
* Exclusão **lógica** de clientes/serviços/profissionais/produtos — o histórico financeiro nunca é perdido;
* Vendas, itens e baixa de estoque acontecem na **mesma transação**: ou tudo é gravado, ou nada é.

---

## 5. Testes

```powershell
python -m pytest tests -q
```

156 testes cobrindo: migrações e integridade do banco, conflitos de horário, horários livres
(respeitando almoço, expediente e bloqueios), transições de status, reprogramação, resumos e
ocupação, financeiro com produtos (receita, custo, lucro, recebíveis), estoque (entrada, saída,
ajuste, estoque inicial auditável, alerta de reposição), **lote e validade** (entrada por lote,
consumo FEFO atravessando lotes, bloqueio de vencido inclusive com política permissiva, baixa de
perdas, ajuste por lote, conferência entre soma dos lotes e saldo), **kits** (custo, margem,
economia, disponibilidade pelo menor componente, baixa e devolução dos componentes, FEFO dentro do
kit, recusa quando falta item), **venda suspensa** (guardar, listar, retomar, descartar e preservar
preço negociado), PDV (total, desconto, baixa e devolução de estoque no cancelamento, código de
barras, regras de autorização), **fechamento unificado** (pagamento dividido, troco, integridade do
caixa, comprovante), **comissões** (percentuais separados, apuração por período, venda de balcão fora
da conta, cancelamentos, folha e conferência em PDF), rotinas automáticas (backup uma vez por dia,
retenção, sincronização), impressão (recibo, agenda, comprovante de venda e folha de comissões), fila
de sincronização, lembretes, hash de senha, formatação pt-BR, BR Code do Pix, além da abertura de
todas as telas e diálogos no modo offscreen.

---

## 6. Capturas das telas

`python scripts/captura_telas.py` gera as imagens em [capturas/](capturas) usando a interface real.

---

## 7. Roadmap (decidido com o cliente)

### Próximas etapas já acordadas

* **Instalador** — adiado para etapa futura. Quando for retomado, as opções avaliadas são:
  * **A. Instalador próprio** (`AgendaPro-Setup.exe`): instala por usuário em `%LOCALAPPDATA%\AgendaPro`,
    sem exigir administrador, cria atalhos no Menu Iniciar/Área de Trabalho e registra em
    *Aplicativos e recursos* com desinstalador próprio. Não depende de baixar nada;
  * **B. Inno Setup**: assistente clássico com tela de licença e escolha de pasta
    (`winget install JRSoftware.InnoSetup`);
  * **C. MSI** para implantação em lote (GPO/Intune), via WiX ou `cx_Freeze bdist_msi`.
  Em qualquer opção a pasta `dados/` fica **fora** da pasta do programa, para que atualizar ou
  desinstalar nunca apague o banco de dados.

### Pendências técnicas — resolvidas nesta rodada

* ✅ **Backup automático diário**: roda na abertura do sistema, uma vez por dia, com retenção
  configurável (padrão 30 dias) e limpeza dos arquivos vencidos;
* ✅ **Sincronização em segundo plano**: a cada 5 minutos a fila é enviada quando há internet —
  a verificação roda em thread separada para não travar a janela;
* ✅ **PDV e estoque de produtos**: migração SQLite v2, tela própria, movimentações auditáveis e
  integração com o financeiro;
* ✅ **Impressão**: recibo do atendimento e agenda do dia/semana, em impressora ou PDF.

### Em andamento — refinamento do PDV

* ✅ **A. Balcão rápido**: leitura de código, atalhos, carrinho editável e favoritos;
* ✅ **B. Segurança**: limite de desconto, política de estoque com autorização auditada e
  cancelamento de venda pela tela;
* ✅ **C. Fechamento unificado**: atendimento + produtos na mesma tela, pagamento dividido, cálculo de
  troco e comprovante da venda avulsa;
* ✅ **D1. Relatório de vendas + comissão**: tela de comissões com percentuais separados para
  serviço e produto, conferência de lançamentos e folha em PDF;
* ✅ **D2. Lote e validade (FEFO)**: saldo por lote opcional, consumo do que vence primeiro,
  bloqueio de venda vencida, baixa de perdas e alertas de vencimento;
* ✅ **D3. Kits e combos**: kit com preço próprio, baixa dos componentes, recusa quando falta item;
* ✅ **D4. Venda suspensa**: carrinho guardado e retomado sem perder preço negociado.

**Bloco D concluído.** Próximas ideias em avaliação estão na lista abaixo.

### Ideias para avaliar

Comissão por profissional (relatório de comissões), pacotes e assinaturas de clientes, lista de
espera com encaixe automático, campos personalizados por segmento e atalhos de teclado.

