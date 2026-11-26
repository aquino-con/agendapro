-- ============================================================================
-- AgendaPro — migração 004: comissão separada para produtos
-- Cada profissional passa a ter dois percentuais: um sobre serviços e outro
-- sobre os produtos vendidos dentro dos seus atendimentos.
-- ============================================================================

ALTER TABLE profissionais ADD COLUMN comissao_produtos_pct REAL NOT NULL DEFAULT 0;

-- acelera o fechamento de comissão (por profissional, situação e período)
CREATE INDEX IF NOT EXISTS idx_ag_prof_status ON agendamentos(profissional_id, status, inicio);
CREATE INDEX IF NOT EXISTS idx_vendas_ag_status ON vendas(agendamento_id, status);
