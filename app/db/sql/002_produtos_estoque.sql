-- ============================================================================
-- AgendaPro — migração 002: PDV, estoque de produtos e movimentações
-- Aplicada automaticamente em bancos que ainda estão na versão 1.
-- ============================================================================

-- ---------------------------------------------------------------- produtos
CREATE TABLE IF NOT EXISTS produtos (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    nome           TEXT    NOT NULL,
    categoria      TEXT    NOT NULL DEFAULT 'Geral',
    sku            TEXT,
    unidade        TEXT    NOT NULL DEFAULT 'un',
    preco_custo    REAL    NOT NULL DEFAULT 0,
    preco_venda    REAL    NOT NULL DEFAULT 0,
    estoque        REAL    NOT NULL DEFAULT 0,
    estoque_minimo REAL    NOT NULL DEFAULT 0,
    ativo          INTEGER NOT NULL DEFAULT 1,
    observacoes    TEXT,
    criado_em      TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    atualizado_em  TEXT
);
CREATE INDEX IF NOT EXISTS idx_produtos_nome  ON produtos(nome);
CREATE INDEX IF NOT EXISTS idx_produtos_ativo ON produtos(ativo);
CREATE INDEX IF NOT EXISTS idx_produtos_baixo ON produtos(estoque, estoque_minimo);

-- ---------------------------------------------------------------- vendas
CREATE TABLE IF NOT EXISTS vendas (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    agendamento_id  INTEGER REFERENCES agendamentos(id) ON DELETE SET NULL,
    cliente_id      INTEGER REFERENCES clientes(id)     ON DELETE SET NULL,
    data            TEXT    NOT NULL,
    subtotal        REAL    NOT NULL DEFAULT 0,
    desconto        REAL    NOT NULL DEFAULT 0,
    total           REAL    NOT NULL DEFAULT 0,
    forma_pagamento TEXT    NOT NULL DEFAULT 'Pix',
    status          TEXT    NOT NULL DEFAULT 'recebido',   -- recebido|pendente|cancelado
    observacoes     TEXT,
    criado_em       TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE INDEX IF NOT EXISTS idx_vendas_data    ON vendas(data);
CREATE INDEX IF NOT EXISTS idx_vendas_cliente ON vendas(cliente_id, data);
CREATE INDEX IF NOT EXISTS idx_vendas_ag      ON vendas(agendamento_id);

-- ---------------------------------------------------------------- itens da venda
CREATE TABLE IF NOT EXISTS venda_itens (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    venda_id       INTEGER NOT NULL REFERENCES vendas(id)  ON DELETE CASCADE,
    produto_id     INTEGER          REFERENCES produtos(id) ON DELETE SET NULL,
    descricao      TEXT    NOT NULL DEFAULT '',
    quantidade     REAL    NOT NULL DEFAULT 1,
    preco_unitario REAL    NOT NULL DEFAULT 0,
    desconto       REAL    NOT NULL DEFAULT 0,
    CHECK (quantidade > 0)
);
CREATE INDEX IF NOT EXISTS idx_venda_itens_venda   ON venda_itens(venda_id);
CREATE INDEX IF NOT EXISTS idx_venda_itens_produto ON venda_itens(produto_id);

-- ---------------------------------------------------------------- movimentações de estoque
CREATE TABLE IF NOT EXISTS estoque_movimentos (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    produto_id  INTEGER NOT NULL REFERENCES produtos(id) ON DELETE CASCADE,
    tipo        TEXT    NOT NULL,                 -- entrada|saida|ajuste
    quantidade  REAL    NOT NULL,
    saldo_apos  REAL    NOT NULL DEFAULT 0,
    motivo      TEXT    NOT NULL DEFAULT '',
    venda_id    INTEGER REFERENCES vendas(id) ON DELETE SET NULL,
    usuario     TEXT    NOT NULL DEFAULT 'sistema',
    criado_em   TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE INDEX IF NOT EXISTS idx_estoque_mov_produto ON estoque_movimentos(produto_id, criado_em);
CREATE INDEX IF NOT EXISTS idx_estoque_mov_tipo    ON estoque_movimentos(tipo, criado_em);

-- ---------------------------------------------------------------- visão de apoio
DROP VIEW IF EXISTS vw_produtos_estoque;
CREATE VIEW vw_produtos_estoque AS
SELECT p.id, p.nome, p.categoria, p.sku, p.unidade, p.preco_custo, p.preco_venda,
       p.estoque, p.estoque_minimo, p.ativo,
       CASE WHEN p.estoque <= 0 THEN 'sem estoque'
            WHEN p.estoque <= p.estoque_minimo THEN 'repor'
            ELSE 'ok' END AS situacao,
       (p.preco_venda - p.preco_custo) AS margem,
       COALESCE((SELECT SUM(vi.quantidade) FROM venda_itens vi
                  JOIN vendas v ON v.id = vi.venda_id
                 WHERE vi.produto_id = p.id AND v.status <> 'cancelado'), 0) AS vendidos
FROM produtos p;

-- ---------------------------------------------------------------- configurações padrão do PDV
INSERT OR IGNORE INTO configuracoes (chave, valor) VALUES ('estoque_alerta_ativo', '1');
INSERT OR IGNORE INTO configuracoes (chave, valor) VALUES ('pdv_desconto_maximo', '20');
