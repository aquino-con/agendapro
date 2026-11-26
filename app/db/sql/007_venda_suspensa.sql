-- ============================================================================
-- AgendaPro — migração 007: venda suspensa (carrinho guardado)
-- Permite pausar uma venda no balcão (cliente foi buscar dinheiro, esqueceu a
-- carteira) e retomá-la depois sem perder o carrinho montado.
-- ============================================================================

CREATE TABLE IF NOT EXISTS pdv_carrinhos (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id     INTEGER REFERENCES clientes(id)     ON DELETE SET NULL,
    agendamento_id INTEGER REFERENCES agendamentos(id) ON DELETE SET NULL,
    descricao      TEXT    NOT NULL DEFAULT '',
    itens          TEXT    NOT NULL DEFAULT '[]',   -- JSON com as linhas do carrinho
    total          REAL    NOT NULL DEFAULT 0,
    usuario        TEXT    NOT NULL DEFAULT 'sistema',
    criado_em      TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE INDEX IF NOT EXISTS idx_carrinhos_criado ON pdv_carrinhos(criado_em);
