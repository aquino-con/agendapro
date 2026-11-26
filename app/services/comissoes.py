# -*- coding: utf-8 -*-
"""Comissões: fechamento por profissional, com percentuais separados.

Regras:

* **serviço**: comissão sobre atendimentos **concluídos** no período;
* **produto**: comissão sobre as vendas ligadas a um atendimento do profissional
  (venda de balcão sem atendimento não gera comissão — é receita da loja);
* cada profissional tem dois percentuais próprios (`comissao_pct` e
  `comissao_produtos_pct`);
* vendas canceladas e atendimentos cancelados ficam fora da conta.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from app.db.connection import Banco, banco as banco_padrao
from app.db.repositories import ProfissionalRepo

STATUS_QUE_COMISSIONAM = ("concluido",)


@dataclass
class ComissaoProfissional:
    profissional_id: int
    nome: str = ""
    cargo: str = ""
    cor: str = "#2563EB"
    atendimentos: int = 0
    receita_servicos: float = 0.0
    percentual_servicos: float = 0.0
    comissao_servicos: float = 0.0
    vendas: int = 0
    receita_produtos: float = 0.0
    percentual_produtos: float = 0.0
    comissao_produtos: float = 0.0

    @property
    def total_receita(self) -> float:
        return round(self.receita_servicos + self.receita_produtos, 2)

    @property
    def total_comissao(self) -> float:
        return round(self.comissao_servicos + self.comissao_produtos, 2)

    @property
    def percentual_efetivo(self) -> float:
        return round((self.total_comissao / self.total_receita) * 100, 1) if self.total_receita else 0.0

    def como_dict(self) -> dict:
        dados = self.__dict__.copy()
        dados.update({
            "total_receita": self.total_receita,
            "total_comissao": self.total_comissao,
            "percentual_efetivo": self.percentual_efetivo,
        })
        return dados


@dataclass
class ResumoComissoes:
    inicio: date
    fim: date
    profissionais: list[ComissaoProfissional] = field(default_factory=list)

    @property
    def atendimentos(self) -> int:
        return sum(p.atendimentos for p in self.profissionais)

    @property
    def receita_servicos(self) -> float:
        return round(sum(p.receita_servicos for p in self.profissionais), 2)

    @property
    def receita_produtos(self) -> float:
        return round(sum(p.receita_produtos for p in self.profissionais), 2)

    @property
    def comissao_servicos(self) -> float:
        return round(sum(p.comissao_servicos for p in self.profissionais), 2)

    @property
    def comissao_produtos(self) -> float:
        return round(sum(p.comissao_produtos for p in self.profissionais), 2)

    @property
    def total_comissao(self) -> float:
        return round(self.comissao_servicos + self.comissao_produtos, 2)

    @property
    def receita_total(self) -> float:
        return round(self.receita_servicos + self.receita_produtos, 2)


def fechamento(bd: Banco | None = None, inicio: date | None = None,
               fim: date | None = None, somente_ativos: bool = True) -> ResumoComissoes:
    """Apura a comissão de cada profissional no período informado."""
    bd = bd or banco_padrao
    hoje = date.today()
    inicio = inicio or hoje.replace(day=1)
    fim = fim or hoje
    ini, f = inicio.isoformat(), fim.isoformat()
    marcadores = ",".join("?" * len(STATUS_QUE_COMISSIONAM))

    servicos = {
        int(linha["profissional_id"]): linha
        for linha in bd.consultar(
            f"""SELECT profissional_id,
                       COUNT(*) AS atendimentos,
                       COALESCE(SUM(valor - desconto),0) AS receita
                  FROM agendamentos
                 WHERE date(inicio) BETWEEN ? AND ?
                   AND status IN ({marcadores})
                 GROUP BY profissional_id""", (ini, f, *STATUS_QUE_COMISSIONAM))
    }
    produtos = {
        int(linha["profissional_id"]): linha
        for linha in bd.consultar(
            """SELECT a.profissional_id,
                      COUNT(DISTINCT v.id) AS vendas,
                      COALESCE(SUM(v.total),0) AS receita
                 FROM vendas v
                 JOIN agendamentos a ON a.id = v.agendamento_id
                WHERE date(v.data) BETWEEN ? AND ?
                  AND v.status <> 'cancelado'
                GROUP BY a.profissional_id""", (ini, f))
    }

    resumo = ResumoComissoes(inicio=inicio, fim=fim)
    for profissional in ProfissionalRepo(bd).listar(somente_ativos):
        identificador = int(profissional.id)
        dados_servico = servicos.get(identificador)
        dados_produto = produtos.get(identificador)
        percentual_servico = float(profissional.comissao_pct or 0)
        percentual_produto = float(profissional.comissao_produtos_pct or 0)

        receita_servico = round(float(dados_servico["receita"]), 2) if dados_servico else 0.0
        receita_produto = round(float(dados_produto["receita"]), 2) if dados_produto else 0.0
        resumo.profissionais.append(ComissaoProfissional(
            profissional_id=identificador,
            nome=profissional.nome,
            cargo=profissional.cargo or "",
            cor=profissional.cor or "#2563EB",
            atendimentos=int(dados_servico["atendimentos"]) if dados_servico else 0,
            receita_servicos=receita_servico,
            percentual_servicos=percentual_servico,
            comissao_servicos=round(receita_servico * percentual_servico / 100, 2),
            vendas=int(dados_produto["vendas"]) if dados_produto else 0,
            receita_produtos=receita_produto,
            percentual_produtos=percentual_produto,
            comissao_produtos=round(receita_produto * percentual_produto / 100, 2)))
    resumo.profissionais.sort(key=lambda p: (-p.total_comissao, p.nome))
    return resumo


def detalhe(bd: Banco | None, profissional_id: int, inicio: date, fim: date) -> list[dict]:
    """Lançamentos que compõem a comissão de um profissional (para conferência)."""
    bd = bd or banco_padrao
    ini, f = inicio.isoformat(), fim.isoformat()
    linhas: list[dict] = []
    for linha in bd.consultar(
        """SELECT a.id, a.inicio, a.valor, a.desconto, c.nome AS cliente,
                  COALESCE(s.nome,'Atendimento') AS descricao
             FROM agendamentos a
             JOIN clientes c ON c.id = a.cliente_id
             LEFT JOIN servicos s ON s.id = a.servico_id
            WHERE a.profissional_id = ? AND date(a.inicio) BETWEEN ? AND ?
              AND a.status = 'concluido'
            ORDER BY a.inicio""", (profissional_id, ini, f)):
        linhas.append({
            "tipo": "servico",
            "data": linha["inicio"],
            "descricao": f"{linha['descricao']} — {linha['cliente']}",
            "valor": round(float(linha["valor"]) - float(linha["desconto"]), 2),
            "referencia": f"atendimento #{linha['id']}",
        })
    for linha in bd.consultar(
        """SELECT v.id, v.data, v.total, COALESCE(c.nome,'Consumidor final') AS cliente,
                  (SELECT COUNT(*) FROM venda_itens vi WHERE vi.venda_id = v.id) AS itens
             FROM vendas v
             JOIN agendamentos a ON a.id = v.agendamento_id
             LEFT JOIN clientes c ON c.id = v.cliente_id
            WHERE a.profissional_id = ? AND date(v.data) BETWEEN ? AND ?
              AND v.status <> 'cancelado'
            ORDER BY v.data""", (profissional_id, ini, f)):
        linhas.append({
            "tipo": "produto",
            "data": linha["data"],
            "descricao": f"Venda de {linha['itens']} produto(s) — {linha['cliente']}",
            "valor": round(float(linha["total"]), 2),
            "referencia": f"venda #{linha['id']}",
        })
    # ordena por dia; no mesmo dia o serviço vem antes da venda de produtos
    linhas.sort(key=lambda item: (str(item["data"])[:10],
                                  0 if item["tipo"] == "servico" else 1,
                                  str(item["data"])))
    return linhas


def sem_percentual_de_produto(bd: Banco | None = None) -> list[str]:
    """Profissionais ativos que ainda não têm percentual de produto definido."""
    bd = bd or banco_padrao
    return [p.nome for p in ProfissionalRepo(bd).listar()
            if float(p.comissao_produtos_pct or 0) <= 0]
