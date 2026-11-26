-- ============================================================================
-- AgendaPro — migração 003: fechamento unificado (atendimento + produtos)
-- Liga cada pagamento à venda de produtos que ele quitou, permitindo dividir o
-- pagamento entre formas sem contar a mesma entrada duas vezes no financeiro.
-- ============================================================================

ALTER TABLE pagamentos ADD COLUMN venda_id INTEGER REFERENCES vendas(id) ON DELETE SET NULL;
CREATE INDEX IF NOT EXISTS idx_pag_venda ON pagamentos(venda_id);

-- troco devolvido em dinheiro (registrado para o comprovante e a conferência de caixa)
ALTER TABLE vendas ADD COLUMN troco REAL NOT NULL DEFAULT 0;

-- forma predominante de cada pagamento do fechamento (relatórios por forma)
INSERT OR IGNORE INTO configuracoes (chave, valor) VALUES ('fechamento_unificado', '1');
