-- ============================================================================
-- AgendaPro — migração 006: kits e combos
-- Um kit é um item vendável com preço próprio, composto por outros produtos.
-- Ao vender, o estoque baixa dos componentes (respeitando lote/FEFO).
-- ============================================================================

CREATE TABLE IF NOT EXISTS kits (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    nome       TEXT    NOT NULL,
    descricao  TEXT,
    preco      REAL    NOT NULL DEFAULT 0,
    cor        TEXT    NOT NULL DEFAULT '#6D4AFF',
    ativo      INTEGER NOT NULL DEFAULT 1,
    criado_em  TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE INDEX IF NOT EXISTS idx_kits_nome  ON kits(nome);
CREATE INDEX IF NOT EXISTS idx_kits_ativo ON kits(ativo);

CREATE TABLE IF NOT EXISTS kit_itens (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    kit_id     INTEGER NOT NULL REFERENCES kits(id)     ON DELETE CASCADE,
    produto_id INTEGER NOT NULL REFERENCES produtos(id) ON DELETE RESTRICT,
    quantidade REAL    NOT NULL DEFAULT 1,
    UNIQUE (kit_id, produto_id),
    CHECK (quantidade > 0)
);
CREATE INDEX IF NOT EXISTS idx_kit_itens_kit     ON kit_itens(kit_id);
CREATE INDEX IF NOT EXISTS idx_kit_itens_produto ON kit_itens(produto_id);

-- a linha da venda passa a poder ser um kit (produto_id fica nulo nesse caso)
ALTER TABLE venda_itens ADD COLUMN kit_id INTEGER REFERENCES kits(id) ON DELETE SET NULL;
CREATE INDEX IF NOT EXISTS idx_venda_itens_kit ON venda_itens(kit_id);

-- visão de apoio: composição, custo e margem de cada kit
DROP VIEW IF EXISTS vw_kits;
CREATE VIEW vw_kits AS
SELECT k.id, k.nome, k.descricao, k.preco, k.cor, k.ativo,
       COUNT(ki.id) AS componentes,
       COALESCE(SUM(ki.quantidade * p.preco_custo), 0) AS custo,
       (k.preco - COALESCE(SUM(ki.quantidade * p.preco_custo), 0)) AS margem,
       COALESCE(SUM(ki.quantidade * p.preco_venda), 0) AS preco_avulso
FROM kits k
LEFT JOIN kit_itens ki ON ki.kit_id = k.id
LEFT JOIN produtos p   ON p.id = ki.produto_id
GROUP BY k.id;
