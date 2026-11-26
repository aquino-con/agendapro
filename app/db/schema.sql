-- ============================================================================
-- AgendaPro — esquema do banco SQLite (versão 1)
-- Executado uma única vez; evoluções entram em app/db/migrations.py
-- ============================================================================

-- ---------------------------------------------------------------- usuários
CREATE TABLE IF NOT EXISTS usuarios (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    nome          TEXT    NOT NULL,
    email         TEXT    NOT NULL UNIQUE,
    senha_hash    TEXT    NOT NULL,          -- PBKDF2-HMAC-SHA256 (salt$hash)
    perfil        TEXT    NOT NULL DEFAULT 'administrador',
    ativo         INTEGER NOT NULL DEFAULT 1,
    ultimo_acesso TEXT,
    criado_em     TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

-- ---------------------------------------------------------------- clientes
CREATE TABLE IF NOT EXISTS clientes (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    nome         TEXT    NOT NULL,
    telefone     TEXT,
    email        TEXT,
    nascimento   TEXT,                        -- AAAA-MM-DD
    documento    TEXT,
    endereco     TEXT,
    observacoes  TEXT,
    tags         TEXT    NOT NULL DEFAULT '', -- ex.: "VIP,Indicação"
    ativo        INTEGER NOT NULL DEFAULT 1,
    criado_em    TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    atualizado_em TEXT
);
CREATE INDEX IF NOT EXISTS idx_clientes_nome     ON clientes(nome);
CREATE INDEX IF NOT EXISTS idx_clientes_telefone ON clientes(telefone);
CREATE INDEX IF NOT EXISTS idx_clientes_nasc     ON clientes(nascimento);

-- ---------------------------------------------------------------- profissionais
CREATE TABLE IF NOT EXISTS profissionais (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    nome         TEXT    NOT NULL,
    cargo        TEXT,
    telefone     TEXT,
    email        TEXT,
    cor          TEXT    NOT NULL DEFAULT '#2563EB',
    comissao_pct REAL    NOT NULL DEFAULT 0,
    ativo        INTEGER NOT NULL DEFAULT 1,
    criado_em    TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE INDEX IF NOT EXISTS idx_profissionais_ativo ON profissionais(ativo);

-- ---------------------------------------------------------------- serviços
CREATE TABLE IF NOT EXISTS servicos (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    nome         TEXT    NOT NULL,
    descricao    TEXT,
    duracao_min  INTEGER NOT NULL DEFAULT 30,
    preco        REAL    NOT NULL DEFAULT 0,
    cor          TEXT    NOT NULL DEFAULT '#2563EB',
    ativo        INTEGER NOT NULL DEFAULT 1,
    criado_em    TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE INDEX IF NOT EXISTS idx_servicos_nome ON servicos(nome);

-- ---------------------------------------------------------------- agendamentos
CREATE TABLE IF NOT EXISTS agendamentos (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id      INTEGER NOT NULL REFERENCES clientes(id)      ON DELETE RESTRICT,
    profissional_id INTEGER NOT NULL REFERENCES profissionais(id) ON DELETE RESTRICT,
    servico_id      INTEGER          REFERENCES servicos(id)      ON DELETE SET NULL,
    inicio          TEXT    NOT NULL,          -- AAAA-MM-DD HH:MM
    fim             TEXT    NOT NULL,          -- AAAA-MM-DD HH:MM
    duracao_min     INTEGER NOT NULL,
    valor           REAL    NOT NULL DEFAULT 0,
    desconto        REAL    NOT NULL DEFAULT 0,
    status          TEXT    NOT NULL DEFAULT 'agendado',
    origem          TEXT    NOT NULL DEFAULT 'interno',
    observacoes     TEXT,
    lembrete_enviado INTEGER NOT NULL DEFAULT 0,
    criado_em       TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    atualizado_em   TEXT,
    sync_status     TEXT    NOT NULL DEFAULT 'pendente',   -- pendente|sincronizado
    sync_id_externo TEXT,
    CHECK (fim > inicio)
);
CREATE INDEX IF NOT EXISTS idx_ag_data        ON agendamentos(inicio);
CREATE INDEX IF NOT EXISTS idx_ag_prof_data   ON agendamentos(profissional_id, inicio);
CREATE INDEX IF NOT EXISTS idx_ag_cliente     ON agendamentos(cliente_id, inicio);
CREATE INDEX IF NOT EXISTS idx_ag_status      ON agendamentos(status);
CREATE INDEX IF NOT EXISTS idx_ag_sync        ON agendamentos(sync_status);

-- ---------------------------------------------------------------- pagamentos
CREATE TABLE IF NOT EXISTS pagamentos (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    agendamento_id INTEGER REFERENCES agendamentos(id) ON DELETE SET NULL,
    descricao      TEXT    NOT NULL DEFAULT '',
    valor          REAL    NOT NULL,
    forma          TEXT    NOT NULL DEFAULT 'Pix',
    tipo           TEXT    NOT NULL DEFAULT 'sinal',   -- sinal|final|avulso
    data           TEXT    NOT NULL,                   -- AAAA-MM-DD
    status         TEXT    NOT NULL DEFAULT 'recebido',-- recebido|pendente|estornado
    criado_em      TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE INDEX IF NOT EXISTS idx_pag_data   ON pagamentos(data);
CREATE INDEX IF NOT EXISTS idx_pag_ag     ON pagamentos(agendamento_id);
CREATE INDEX IF NOT EXISTS idx_pag_status ON pagamentos(status);

-- ---------------------------------------------------------------- despesas
CREATE TABLE IF NOT EXISTS despesas (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    descricao  TEXT    NOT NULL,
    categoria  TEXT    NOT NULL DEFAULT 'Outros',
    valor      REAL    NOT NULL,
    data       TEXT    NOT NULL,
    recorrente INTEGER NOT NULL DEFAULT 0,
    criado_em  TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE INDEX IF NOT EXISTS idx_desp_data ON despesas(data);

-- ---------------------------------------------------------------- horários de funcionamento
CREATE TABLE IF NOT EXISTS horarios_funcionamento (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    dia_semana  INTEGER NOT NULL,   -- 0=segunda ... 6=domingo
    abre        TEXT    NOT NULL,   -- HH:MM
    fecha       TEXT    NOT NULL,   -- HH:MM
    intervalo_i TEXT,               -- início do intervalo (almoço)
    intervalo_f TEXT,               -- fim do intervalo
    ativo       INTEGER NOT NULL DEFAULT 1,
    UNIQUE (dia_semana)
);

-- ---------------------------------------------------------------- bloqueios de agenda
CREATE TABLE IF NOT EXISTS bloqueios (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    profissional_id INTEGER REFERENCES profissionais(id) ON DELETE CASCADE, -- NULL = todos
    inicio          TEXT NOT NULL,
    fim             TEXT NOT NULL,
    motivo          TEXT NOT NULL DEFAULT 'Bloqueio',
    criado_em       TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    CHECK (fim > inicio)
);
CREATE INDEX IF NOT EXISTS idx_bloq_periodo ON bloqueios(inicio, fim);

-- ---------------------------------------------------------------- lembretes
CREATE TABLE IF NOT EXISTS lembretes (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    agendamento_id INTEGER NOT NULL REFERENCES agendamentos(id) ON DELETE CASCADE,
    canal          TEXT NOT NULL DEFAULT 'whatsapp',
    enviar_em      TEXT NOT NULL,
    mensagem       TEXT NOT NULL DEFAULT '',
    status         TEXT NOT NULL DEFAULT 'pendente',  -- pendente|enviado|erro|cancelado
    tentativas     INTEGER NOT NULL DEFAULT 0,
    erro           TEXT,
    criado_em      TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE INDEX IF NOT EXISTS idx_lembrete_fila ON lembretes(status, enviar_em);

-- ---------------------------------------------------------------- fila de sincronização
CREATE TABLE IF NOT EXISTS sync_fila (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    entidade    TEXT NOT NULL,
    entidade_id INTEGER NOT NULL,
    operacao    TEXT NOT NULL,                -- inserir|atualizar|excluir
    payload     TEXT NOT NULL DEFAULT '{}',
    tentativas  INTEGER NOT NULL DEFAULT 0,
    ultimo_erro TEXT,
    criado_em   TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    enviado_em  TEXT
);
CREATE INDEX IF NOT EXISTS idx_sync_pend ON sync_fila(enviado_em, criado_em);

-- ---------------------------------------------------------------- auditoria
CREATE TABLE IF NOT EXISTS auditoria (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    entidade    TEXT NOT NULL,
    entidade_id INTEGER,
    acao        TEXT NOT NULL,
    dados       TEXT NOT NULL DEFAULT '',
    usuario     TEXT NOT NULL DEFAULT 'sistema',
    criado_em   TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE INDEX IF NOT EXISTS idx_aud_data ON auditoria(criado_em);

-- ---------------------------------------------------------------- configurações
CREATE TABLE IF NOT EXISTS configuracoes (
    chave TEXT PRIMARY KEY,
    valor TEXT NOT NULL DEFAULT ''
);

-- ---------------------------------------------------------------- visão de apoio
DROP VIEW IF EXISTS vw_agenda_detalhada;
CREATE VIEW vw_agenda_detalhada AS
SELECT a.id,
       a.inicio,
       a.fim,
       date(a.inicio)                                   AS dia,
       time(a.inicio)                                   AS hora,
       a.duracao_min,
       a.valor,
       a.desconto,
       a.status,
       a.observacoes,
       a.cliente_id,
       c.nome                                           AS cliente_nome,
       c.telefone                                       AS cliente_telefone,
       a.profissional_id,
       p.nome                                           AS profissional_nome,
       p.cor                                            AS profissional_cor,
       a.servico_id,
       s.nome                                           AS servico_nome,
       s.cor                                            AS servico_cor
FROM agendamentos a
JOIN clientes      c ON c.id = a.cliente_id
JOIN profissionais p ON p.id = a.profissional_id
LEFT JOIN servicos s ON s.id = a.servico_id;

-- ---------------------------------------------------------------- dados iniciais
INSERT OR IGNORE INTO horarios_funcionamento (dia_semana, abre, fecha, intervalo_i, intervalo_f, ativo)
VALUES (0,'08:00','19:00','12:00','13:00',1),
       (1,'08:00','19:00','12:00','13:00',1),
       (2,'08:00','19:00','12:00','13:00',1),
       (3,'08:00','19:00','12:00','13:00',1),
       (4,'08:00','19:00','12:00','13:00',1),
       (5,'08:00','17:00','12:00','13:00',1),
       (6,'08:00','17:00','12:00','13:00',0);
