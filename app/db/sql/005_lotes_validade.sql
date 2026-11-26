-- ============================================================================
-- AgendaPro — migração 005: lote e validade (consumo FEFO)
-- Só os produtos marcados com `controla_validade` passam a ter saldo por lote.
-- Os demais continuam com saldo único, exatamente como antes.
-- ============================================================================

ALTER TABLE produtos ADD COLUMN controla_validade INTEGER NOT NULL DEFAULT 0;

CREATE TABLE IF NOT EXISTS produto_lotes (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    produto_id    INTEGER NOT NULL REFERENCES produtos(id) ON DELETE CASCADE,
    lote          TEXT    NOT NULL DEFAULT '',
    validade      TEXT    NOT NULL DEFAULT '',   -- AAAA-MM-DD; vazio = sem validade
    quantidade    REAL    NOT NULL DEFAULT 0,
    criado_em     TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    atualizado_em TEXT,
    UNIQUE (produto_id, lote, validade)
);
CREATE INDEX IF NOT EXISTS idx_lotes_produto  ON produto_lotes(produto_id, validade);
CREATE INDEX IF NOT EXISTS idx_lotes_validade ON produto_lotes(validade);

-- o movimento passa a apontar de qual lote saiu (ou entrou) o produto
ALTER TABLE estoque_movimentos ADD COLUMN lote_id INTEGER
    REFERENCES produto_lotes(id) ON DELETE SET NULL;
CREATE INDEX IF NOT EXISTS idx_estoque_mov_lote ON estoque_movimentos(lote_id);

-- a visão de estoque precisa expor a nova coluna e o resumo de validade
DROP VIEW IF EXISTS vw_produtos_estoque;
CREATE VIEW vw_produtos_estoque AS
SELECT p.id, p.nome, p.categoria, p.sku, p.unidade, p.preco_custo, p.preco_venda,
       p.estoque, p.estoque_minimo, p.ativo, p.controla_validade,
       CASE WHEN p.estoque <= 0 THEN 'sem estoque'
            WHEN p.estoque <= p.estoque_minimo THEN 'repor'
            ELSE 'ok' END AS situacao,
       (p.preco_venda - p.preco_custo) AS margem,
       COALESCE((SELECT SUM(vi.quantidade) FROM venda_itens vi
                  JOIN vendas v ON v.id = vi.venda_id
                 WHERE vi.produto_id = p.id AND v.status <> 'cancelado'), 0) AS vendidos,
       (SELECT MIN(l.validade) FROM produto_lotes l
         WHERE l.produto_id = p.id AND l.quantidade > 0 AND l.validade <> '') AS proxima_validade,
       COALESCE((SELECT SUM(l.quantidade) FROM produto_lotes l
                  WHERE l.produto_id = p.id AND l.quantidade > 0
                    AND l.validade <> '' AND date(l.validade) < date('now','localtime')), 0)
           AS estoque_vencido
FROM produtos p;
