# -*- coding: utf-8 -*-
"""Repositórios: todo o SQL da aplicação fica concentrado aqui.

Vantagens: a interface nunca escreve SQL, e as consultas ficam em um único
lugar para revisão de desempenho (índices, planos de execução) pelo DBA.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from typing import Any, Iterable, Sequence

from app.db.connection import Banco, banco as banco_padrao
from app.domain.models import (
    Agendamento, Bloqueio, Cliente, Despesa, HorarioFuncionamento, Kit, KitItem,
    MovimentoEstoque, Pagamento, Produto, Profissional, ResumoFinanceiro, Servico, Venda,
    VendaItem, para_dt,
)
from app.domain.models import dt_iso


class _Base:
    def __init__(self, bd: Banco | None = None) -> None:
        self.bd = bd or banco_padrao


# ============================================================== clientes
class ClienteRepo(_Base):
    def listar(self, busca: str = "", limite: int = 500, somente_ativos: bool = True) -> list[Cliente]:
        sql = "SELECT * FROM clientes"
        condicoes, params = [], []
        if somente_ativos:
            condicoes.append("ativo = 1")
        if busca:
            condicoes.append("(nome LIKE ? OR telefone LIKE ? OR email LIKE ?)")
            termo = f"%{busca.strip()}%"
            params += [termo, termo, termo]
        if condicoes:
            sql += " WHERE " + " AND ".join(condicoes)
        sql += " ORDER BY nome COLLATE NOCASE LIMIT ?"
        params.append(limite)
        return [Cliente.de_row(r) for r in self.bd.consultar(sql, params)]

    def obter(self, cliente_id: int) -> Cliente | None:
        return Cliente.de_row(self.bd.consultar_um("SELECT * FROM clientes WHERE id=?", (cliente_id,)))

    def por_nome(self, nome: str) -> Cliente | None:
        return Cliente.de_row(
            self.bd.consultar_um("SELECT * FROM clientes WHERE nome = ? COLLATE NOCASE LIMIT 1", (nome,)))

    def salvar(self, c: Cliente) -> int:
        dados = (c.nome.strip(), c.telefone, c.email, c.nascimento, c.documento,
                 c.endereco, c.observacoes, c.tags, int(c.ativo))
        if c.id:
            self.bd.executar(
                """UPDATE clientes SET nome=?, telefone=?, email=?, nascimento=?, documento=?,
                   endereco=?, observacoes=?, tags=?, ativo=?,
                   atualizado_em=datetime('now','localtime') WHERE id=?""",
                dados + (c.id,))
            self.enfileirar_sync("clientes", int(c.id), "atualizar")
            return int(c.id)
        novo = self.bd.executar(
            """INSERT INTO clientes (nome, telefone, email, nascimento, documento,
               endereco, observacoes, tags, ativo) VALUES (?,?,?,?,?,?,?,?,?)""", dados)
        self.enfileirar_sync("clientes", int(novo), "inserir")
        return int(novo)

    def excluir(self, cliente_id: int) -> None:
        """Exclusão lógica: preserva o histórico financeiro."""
        self.bd.executar("UPDATE clientes SET ativo=0 WHERE id=?", (cliente_id,))
        self.enfileirar_sync("clientes", cliente_id, "excluir")

    def estatisticas(self, cliente_id: int) -> dict[str, Any]:
        linha = self.bd.consultar_um(
            """SELECT COUNT(*) AS atendimentos,
                      COALESCE(SUM(valor - desconto),0) AS total,
                      MAX(inicio) AS ultimo
                 FROM agendamentos
                WHERE cliente_id=? AND status IN ('concluido','em_atendimento','confirmado','agendado')""",
            (cliente_id,))
        atend = int(linha["atendimentos"] or 0)
        total = float(linha["total"] or 0)
        return {
            "atendimentos": atend,
            "total": total,
            "ticket_medio": round(total / atend, 2) if atend else 0.0,
            "ultimo": linha["ultimo"] or "",
        }

    def historico(self, cliente_id: int, limite: int = 10) -> list[Agendamento]:
        linhas = self.bd.consultar(
            """SELECT a.*, s.nome AS servico_nome, s.cor AS servico_cor,
                      p.nome AS profissional_nome, p.cor AS profissional_cor,
                      c.nome AS cliente_nome, c.telefone AS cliente_telefone
                 FROM agendamentos a
                 JOIN clientes c ON c.id=a.cliente_id
                 JOIN profissionais p ON p.id=a.profissional_id
                 LEFT JOIN servicos s ON s.id=a.servico_id
                WHERE a.cliente_id=? ORDER BY a.inicio DESC LIMIT ?""", (cliente_id, limite))
        return [Agendamento.de_row(r) for r in linhas]

    def aniversariantes(self, mes: int) -> list[Cliente]:
        linhas = self.bd.consultar(
            """SELECT * FROM clientes
                WHERE ativo=1 AND nascimento IS NOT NULL AND nascimento <> ''
                  AND CAST(strftime('%m', nascimento) AS INTEGER) = ?
                ORDER BY CAST(strftime('%d', nascimento) AS INTEGER)""", (mes,))
        return [Cliente.de_row(r) for r in linhas]

    def enfileirar_sync(self, entidade: str, entidade_id: int, operacao: str) -> None:
        """Registra a operação na fila de sincronização (usada só com internet)."""
        SyncRepo(self.bd).enfileirar(entidade, entidade_id, operacao)


# ============================================================== profissionais
class ProfissionalRepo(_Base):
    def listar(self, somente_ativos: bool = True) -> list[Profissional]:
        sql = "SELECT * FROM profissionais"
        if somente_ativos:
            sql += " WHERE ativo=1"
        sql += " ORDER BY nome COLLATE NOCASE"
        return [Profissional.de_row(r) for r in self.bd.consultar(sql)]

    def obter(self, profissional_id: int) -> Profissional | None:
        return Profissional.de_row(
            self.bd.consultar_um("SELECT * FROM profissionais WHERE id=?", (profissional_id,)))

    def salvar(self, p: Profissional) -> int:
        dados = (p.nome.strip(), p.cargo, p.telefone, p.email, p.cor,
                 float(p.comissao_pct), float(p.comissao_produtos_pct), int(p.ativo))
        if p.id:
            self.bd.executar(
                """UPDATE profissionais SET nome=?, cargo=?, telefone=?, email=?, cor=?,
                       comissao_pct=?, comissao_produtos_pct=?, ativo=? WHERE id=?""",
                dados + (p.id,))
            return int(p.id)
        return int(self.bd.executar(
            """INSERT INTO profissionais (nome, cargo, telefone, email, cor, comissao_pct,
                   comissao_produtos_pct, ativo)
               VALUES (?,?,?,?,?,?,?,?)""", dados))

    def excluir(self, profissional_id: int) -> None:
        self.bd.executar("UPDATE profissionais SET ativo=0 WHERE id=?", (profissional_id,))

    def desempenho(self, inicio: date, fim: date) -> list[dict[str, Any]]:
        linhas = self.bd.consultar(
            """SELECT p.id, p.nome, p.cargo, p.cor,
                      COUNT(a.id) AS atendimentos,
                      COALESCE(SUM(a.valor - a.desconto),0) AS receita,
                      COALESCE(SUM(a.duracao_min),0) AS minutos
                 FROM profissionais p
                 LEFT JOIN agendamentos a
                        ON a.profissional_id = p.id
                       AND date(a.inicio) BETWEEN ? AND ?
                       AND a.status <> 'cancelado'
                WHERE p.ativo = 1
                GROUP BY p.id ORDER BY atendimentos DESC""",
            (inicio.isoformat(), fim.isoformat()))
        return [dict(r) for r in linhas]


# ============================================================== serviços
class ServicoRepo(_Base):
    def listar(self, somente_ativos: bool = True) -> list[Servico]:
        sql = "SELECT * FROM servicos"
        if somente_ativos:
            sql += " WHERE ativo=1"
        sql += " ORDER BY nome COLLATE NOCASE"
        return [Servico.de_row(r) for r in self.bd.consultar(sql)]

    def obter(self, servico_id: int) -> Servico | None:
        return Servico.de_row(self.bd.consultar_um("SELECT * FROM servicos WHERE id=?", (servico_id,)))

    def por_nome(self, nome: str) -> Servico | None:
        return Servico.de_row(self.bd.consultar_um(
            "SELECT * FROM servicos WHERE nome=? COLLATE NOCASE LIMIT 1", (nome,)))

    def salvar(self, s: Servico) -> int:
        dados = (s.nome.strip(), s.descricao, int(s.duracao_min), float(s.preco), s.cor, int(s.ativo))
        if s.id:
            self.bd.executar(
                "UPDATE servicos SET nome=?, descricao=?, duracao_min=?, preco=?, cor=?, ativo=? WHERE id=?",
                dados + (s.id,))
            return int(s.id)
        return int(self.bd.executar(
            """INSERT INTO servicos (nome, descricao, duracao_min, preco, cor, ativo)
               VALUES (?,?,?,?,?,?)""", dados))

    def excluir(self, servico_id: int) -> None:
        self.bd.executar("UPDATE servicos SET ativo=0 WHERE id=?", (servico_id,))

    def mais_procurados(self, inicio: date, fim: date, limite: int = 8) -> list[dict[str, Any]]:
        linhas = self.bd.consultar(
            """SELECT COALESCE(s.nome,'(sem serviço)') AS nome,
                      COALESCE(s.cor,'#2563EB') AS cor,
                      COUNT(a.id) AS quantidade,
                      COALESCE(SUM(a.valor - a.desconto),0) AS receita
                 FROM agendamentos a
                 LEFT JOIN servicos s ON s.id = a.servico_id
                WHERE date(a.inicio) BETWEEN ? AND ? AND a.status <> 'cancelado'
                GROUP BY a.servico_id ORDER BY quantidade DESC LIMIT ?""",
            (inicio.isoformat(), fim.isoformat(), limite))
        return [dict(r) for r in linhas]


# ============================================================== agendamentos
class AgendamentoRepo(_Base):
    _SELECT = """
        SELECT a.*, c.nome AS cliente_nome, c.telefone AS cliente_telefone,
               p.nome AS profissional_nome, p.cor AS profissional_cor,
               COALESCE(s.nome,'') AS servico_nome, COALESCE(s.cor,'#2563EB') AS servico_cor
          FROM agendamentos a
          JOIN clientes c      ON c.id = a.cliente_id
          JOIN profissionais p ON p.id = a.profissional_id
          LEFT JOIN servicos s ON s.id = a.servico_id
    """

    def listar_periodo(
        self,
        inicio: date,
        fim: date,
        profissional_id: int | None = None,
        status: Sequence[str] | None = None,
        busca: str = "",
        limite: int = 1000,
    ) -> list[Agendamento]:
        sql = self._SELECT + " WHERE date(a.inicio) BETWEEN ? AND ?"
        params: list[Any] = [inicio.isoformat(), fim.isoformat()]
        if profissional_id:
            sql += " AND a.profissional_id = ?"
            params.append(profissional_id)
        if status:
            sql += " AND a.status IN (%s)" % ",".join("?" * len(status))
            params.extend(status)
        if busca:
            sql += " AND (c.nome LIKE ? OR s.nome LIKE ?)"
            termo = f"%{busca}%"
            params += [termo, termo]
        sql += " ORDER BY a.inicio LIMIT ?"
        params.append(limite)
        return [Agendamento.de_row(r) for r in self.bd.consultar(sql, params)]

    def listar_dia(self, dia: date, profissional_id: int | None = None) -> list[Agendamento]:
        return self.listar_periodo(dia, dia, profissional_id)

    def listar_semana(self, dia_qualquer: date, profissional_id: int | None = None) -> list[Agendamento]:
        inicio = dia_qualquer - timedelta(days=dia_qualquer.weekday())
        return self.listar_periodo(inicio, inicio + timedelta(days=6), profissional_id)

    def obter(self, agendamento_id: int) -> Agendamento | None:
        return Agendamento.de_row(self.bd.consultar_um(self._SELECT + " WHERE a.id=?", (agendamento_id,)))

    def proximos(self, de: datetime | None = None, limite: int = 5) -> list[Agendamento]:
        de = de or datetime.now()
        linhas = self.bd.consultar(
            self._SELECT + " WHERE a.inicio >= ? AND a.status NOT IN ('cancelado','concluido')"
                           " ORDER BY a.inicio LIMIT ?",
            (dt_iso(de), limite))
        return [Agendamento.de_row(r) for r in linhas]

    def atualizar(self, a: Agendamento) -> None:
        self.bd.executar(
            """UPDATE agendamentos SET cliente_id=?, profissional_id=?, servico_id=?, inicio=?, fim=?,
                   duracao_min=?, valor=?, desconto=?, status=?, observacoes=?,
                   atualizado_em=datetime('now','localtime'), sync_status='pendente'
             WHERE id=?""",
            (a.cliente_id, a.profissional_id, a.servico_id, a.inicio, a.fim, int(a.duracao_min),
             float(a.valor), float(a.desconto), a.status, a.observacoes, a.id))
        SyncRepo(self.bd).enfileirar("agendamentos", int(a.id or 0), "atualizar")

    def excluir(self, agendamento_id: int) -> None:
        self.bd.executar("DELETE FROM agendamentos WHERE id=?", (agendamento_id,))
        SyncRepo(self.bd).enfileirar("agendamentos", agendamento_id, "excluir")

    def contar_por_status(self, inicio: date, fim: date) -> dict[str, int]:
        linhas = self.bd.consultar(
            """SELECT status, COUNT(*) AS total FROM agendamentos
                WHERE date(inicio) BETWEEN ? AND ? GROUP BY status""",
            (inicio.isoformat(), fim.isoformat()))
        return {r["status"]: int(r["total"]) for r in linhas}

    def serie_diaria(self, inicio: date, fim: date) -> list[dict[str, Any]]:
        linhas = self.bd.consultar(
            """SELECT date(inicio) AS dia, COUNT(*) AS total,
                      COALESCE(SUM(valor - desconto),0) AS receita
                 FROM agendamentos
                WHERE date(inicio) BETWEEN ? AND ? AND status <> 'cancelado'
                GROUP BY date(inicio) ORDER BY dia""",
            (inicio.isoformat(), fim.isoformat()))
        return [dict(r) for r in linhas]

    def proximo_horario(self, profissional_id: int, de: datetime | None = None) -> Agendamento | None:
        de = de or datetime.now()
        return Agendamento.de_row(self.bd.consultar_um(
            self._SELECT + " WHERE a.profissional_id=? AND a.inicio >= ? AND a.status NOT IN ('cancelado')"
                           " ORDER BY a.inicio LIMIT 1", (profissional_id, dt_iso(de))))


# ============================================================== bloqueios
class BloqueioRepo(_Base):
    def listar(self, inicio: date, fim: date, profissional_id: int | None = None) -> list[Bloqueio]:
        sql = ("SELECT * FROM bloqueios WHERE date(inicio) <= ? AND date(fim) >= ?")
        params: list[Any] = [fim.isoformat(), inicio.isoformat()]
        if profissional_id:
            sql += " AND (profissional_id IS NULL OR profissional_id = ?)"
            params.append(profissional_id)
        sql += " ORDER BY inicio"
        return [Bloqueio.de_row(r) for r in self.bd.consultar(sql, params)]

    def salvar(self, b: Bloqueio) -> int:
        return int(self.bd.executar(
            "INSERT INTO bloqueios (profissional_id, inicio, fim, motivo) VALUES (?,?,?,?)",
            (b.profissional_id, b.inicio, b.fim, b.motivo)))

    def excluir(self, bloqueio_id: int) -> None:
        self.bd.executar("DELETE FROM bloqueios WHERE id=?", (bloqueio_id,))


# ============================================================== financeiro
class FinanceiroRepo(_Base):
    def resumo(self, inicio: date, fim: date) -> ResumoFinanceiro:
        ini, f = inicio.isoformat(), fim.isoformat()
        receita_servicos = float(self.bd.escalar(
            """SELECT COALESCE(SUM(valor - desconto),0) FROM agendamentos
                WHERE date(inicio) BETWEEN ? AND ? AND status <> 'cancelado'""", (ini, f)))
        atendimentos = int(self.bd.escalar(
            """SELECT COUNT(*) FROM agendamentos
                WHERE date(inicio) BETWEEN ? AND ? AND status <> 'cancelado'""", (ini, f)))

        vendas = self.bd.consultar_um(
            """SELECT COUNT(*) AS quantidade,
                      COALESCE(SUM(v.total),0) AS total,
                      COALESCE(SUM(CASE WHEN v.status='recebido'
                            AND NOT EXISTS (SELECT 1 FROM pagamentos p
                                             WHERE p.venda_id = v.id AND p.status='recebido')
                            THEN v.total ELSE 0 END),0) AS recebido,
                      COALESCE(SUM(CASE WHEN v.status='pendente'
                            AND NOT EXISTS (SELECT 1 FROM pagamentos p
                                             WHERE p.venda_id = v.id AND p.status='pendente')
                            THEN v.total ELSE 0 END),0) AS pendente
                 FROM vendas v
                WHERE date(v.data) BETWEEN ? AND ? AND v.status <> 'cancelado'""", (ini, f))
        receita_produtos = float(vendas["total"] or 0)
        custo_produtos = float(self.bd.escalar(
            """SELECT COALESCE(SUM(vi.quantidade * COALESCE(p.preco_custo,0)),0)
                 FROM venda_itens vi
                 JOIN vendas v ON v.id = vi.venda_id
                 LEFT JOIN produtos p ON p.id = vi.produto_id
                WHERE date(v.data) BETWEEN ? AND ? AND v.status <> 'cancelado'""", (ini, f)))

        recebido = float(self.bd.escalar(
            """SELECT COALESCE(SUM(valor),0) FROM pagamentos
                WHERE date(data) BETWEEN ? AND ? AND status='recebido'""", (ini, f)))
        pendente = float(self.bd.escalar(
            """SELECT COALESCE(SUM(valor),0) FROM pagamentos
                WHERE date(data) BETWEEN ? AND ? AND status='pendente'""", (ini, f)))
        despesas = float(self.bd.escalar(
            "SELECT COALESCE(SUM(valor),0) FROM despesas WHERE date(data) BETWEEN ? AND ?", (ini, f)))

        receita = receita_servicos + receita_produtos
        return ResumoFinanceiro(
            receita=round(receita, 2),
            recebido=round(recebido + float(vendas["recebido"] or 0), 2),
            pendente=round(pendente + float(vendas["pendente"] or 0), 2),
            despesas=round(despesas, 2),
            ticket_medio=round(receita / atendimentos, 2) if atendimentos else 0.0,
            atendimentos=atendimentos,
            receita_servicos=round(receita_servicos, 2),
            receita_produtos=round(receita_produtos, 2),
            custo_produtos=round(custo_produtos, 2),
            vendas=int(vendas["quantidade"] or 0))

    def receita_mensal(self, meses: int = 6) -> list[dict[str, Any]]:
        linhas = self.bd.consultar(
            """SELECT strftime('%Y-%m', data) AS mes,
                      COALESCE(SUM(CASE WHEN tipo='receita' THEN valor ELSE 0 END),0) AS receita
                 FROM (SELECT data, valor, 'receita' AS tipo FROM pagamentos WHERE status='recebido'
                       UNION ALL
                       SELECT data, -valor AS valor, 'despesa' AS tipo FROM despesas)
                GROUP BY mes ORDER BY mes DESC LIMIT ?""", (meses,))
        return [dict(r) for r in reversed(linhas)]

    def fluxo_mensal(self, meses: int = 6) -> list[dict[str, Any]]:
        """Receitas (pagamentos recebidos) e despesas por mês — gráfico do financeiro."""
        resultado: list[dict[str, Any]] = []
        hoje = date.today().replace(day=1)
        for i in range(meses - 1, -1, -1):
            ano, mes = hoje.year, hoje.month - i
            while mes <= 0:
                mes += 12
                ano -= 1
            inicio = date(ano, mes, 1)
            fim = (date(ano + (mes // 12), (mes % 12) + 1, 1)) - timedelta(days=1)
            receita = float(self.bd.escalar(
                """SELECT COALESCE(SUM(valor),0) FROM pagamentos
                    WHERE date(data) BETWEEN ? AND ? AND status='recebido'""",
                (inicio.isoformat(), fim.isoformat())))
            receita += float(self.bd.escalar(
                """SELECT COALESCE(SUM(total),0) FROM vendas
                    WHERE date(data) BETWEEN ? AND ? AND status='recebido'""",
                (inicio.isoformat(), fim.isoformat())))
            despesa = float(self.bd.escalar(
                "SELECT COALESCE(SUM(valor),0) FROM despesas WHERE date(data) BETWEEN ? AND ?",
                (inicio.isoformat(), fim.isoformat())))
            resultado.append({"mes": inicio, "receita": round(receita, 2), "despesa": round(despesa, 2)})
        return resultado

    def por_forma_pagamento(self, inicio: date, fim: date) -> list[dict[str, Any]]:
        linhas = self.bd.consultar(
            """SELECT forma, COALESCE(SUM(valor),0) AS total, COUNT(*) AS quantidade
                 FROM pagamentos WHERE date(data) BETWEEN ? AND ? AND status='recebido'
                GROUP BY forma ORDER BY total DESC""", (inicio.isoformat(), fim.isoformat()))
        return [dict(r) for r in linhas]

    def lancamentos(self, limite: int = 20) -> list[dict[str, Any]]:
        linhas = self.bd.consultar(
            """SELECT data, descricao, categoria, valor, 'receita' AS tipo, forma
                 FROM (SELECT p.data AS data,
                              COALESCE(NULLIF(p.descricao,''), 'Pagamento #' || p.id) AS descricao,
                              COALESCE(s.nome, 'Serviço') AS categoria,
                              p.valor AS valor, p.forma AS forma
                         FROM pagamentos p
                         LEFT JOIN agendamentos a ON a.id = p.agendamento_id
                         LEFT JOIN servicos s ON s.id = a.servico_id
                        WHERE p.status = 'recebido'
                       UNION ALL
                       SELECT v.data AS data,
                              'Venda #' || v.id || COALESCE(' — ' || c.nome, '') AS descricao,
                              'Produtos' AS categoria,
                              v.total AS valor, v.forma_pagamento AS forma
                         FROM vendas v
                         LEFT JOIN clientes c ON c.id = v.cliente_id
                        WHERE v.status = 'recebido'
                          AND NOT EXISTS (SELECT 1 FROM pagamentos p
                                           WHERE p.venda_id = v.id AND p.status='recebido'))
               UNION ALL
               SELECT data, descricao, categoria, -valor AS valor, 'despesa' AS tipo, '' AS forma
                 FROM despesas
                ORDER BY data DESC LIMIT ?""", (limite,))
        return [dict(r) for r in linhas]

    def registrar_pagamento(self, p: Pagamento) -> int:
        novo = int(self.bd.executar(
            """INSERT INTO pagamentos (agendamento_id, venda_id, descricao, valor, forma,
                   tipo, data, status)
               VALUES (?,?,?,?,?,?,?,?)""",
            (p.agendamento_id, p.venda_id, p.descricao, float(p.valor), p.forma,
             p.tipo, p.data, p.status)))
        SyncRepo(self.bd).enfileirar("pagamentos", novo, "inserir")
        return novo

    def pagamentos_do_agendamento(self, agendamento_id: int) -> list[Pagamento]:
        return [Pagamento.de_row(r) for r in self.bd.consultar(
            "SELECT * FROM pagamentos WHERE agendamento_id=? ORDER BY id", (agendamento_id,))]

    def definir_troco(self, venda_id: int, troco: float) -> None:
        self.bd.executar("UPDATE vendas SET troco=? WHERE id=?", (float(troco), venda_id))

    def registrar_despesa(self, d: Despesa) -> int:
        novo = int(self.bd.executar(
            """INSERT INTO despesas (descricao, categoria, valor, data, recorrente)
               VALUES (?,?,?,?,?)""",
            (d.descricao, d.categoria, float(d.valor), d.data, int(d.recorrente))))
        SyncRepo(self.bd).enfileirar("despesas", novo, "inserir")
        return novo

    def listar_despesas(self, inicio: date, fim: date) -> list[Despesa]:
        return [Despesa.de_row(r) for r in self.bd.consultar(
            "SELECT * FROM despesas WHERE date(data) BETWEEN ? AND ? ORDER BY data DESC",
            (inicio.isoformat(), fim.isoformat()))]

    def excluir_pagamento(self, pagamento_id: int) -> None:
        self.bd.executar("DELETE FROM pagamentos WHERE id=?", (pagamento_id,))

    def excluir_despesa(self, despesa_id: int) -> None:
        self.bd.executar("DELETE FROM despesas WHERE id=?", (despesa_id,))

    def recebiveis(self, inicio: date, fim: date) -> list[Agendamento]:
        """Atendimentos sem pagamento lançado."""
        linhas = self.bd.consultar(
            AgendamentoRepo._SELECT + """
             WHERE date(a.inicio) BETWEEN ? AND ? AND a.status = 'concluido'
               AND NOT EXISTS (SELECT 1 FROM pagamentos p
                                WHERE p.agendamento_id = a.id AND p.status='recebido')
             ORDER BY a.inicio""", (inicio.isoformat(), fim.isoformat()))
        return [Agendamento.de_row(r) for r in linhas]


# ============================================================== produtos
class ProdutoRepo(_Base):
    """Catálogo de produtos e visão consolidada de estoque."""

    _SELECT = "SELECT * FROM vw_produtos_estoque"

    def listar(self, busca: str = "", somente_ativos: bool = True,
               apenas_repor: bool = False) -> list[Produto]:
        sql = self._SELECT
        condicoes, params = [], []
        if somente_ativos:
            condicoes.append("ativo = 1")
        if apenas_repor:
            condicoes.append("estoque <= estoque_minimo")
        if busca:
            condicoes.append("(nome LIKE ? OR categoria LIKE ? OR COALESCE(sku,'') LIKE ?)")
            termo = f"%{busca.strip()}%"
            params += [termo, termo, termo]
        if condicoes:
            sql += " WHERE " + " AND ".join(condicoes)
        sql += " ORDER BY nome COLLATE NOCASE"
        return [Produto.de_row(r) for r in self.bd.consultar(sql, params)]

    def obter(self, produto_id: int) -> Produto | None:
        return Produto.de_row(self.bd.consultar_um(self._SELECT + " WHERE id=?", (produto_id,)))

    def por_nome(self, nome: str) -> Produto | None:
        return Produto.de_row(self.bd.consultar_um(
            self._SELECT + " WHERE nome = ? COLLATE NOCASE LIMIT 1", (nome,)))

    def salvar(self, p: Produto) -> int:
        dados = (p.nome.strip(), p.categoria, p.sku, p.unidade, float(p.preco_custo),
                 float(p.preco_venda), float(p.estoque_minimo), int(p.ativo), p.observacoes,
                 int(p.controla_validade))
        if p.id:
            self.bd.executar(
                """UPDATE produtos SET nome=?, categoria=?, sku=?, unidade=?, preco_custo=?,
                       preco_venda=?, estoque_minimo=?, ativo=?, observacoes=?, controla_validade=?,
                       atualizado_em=datetime('now','localtime')
                 WHERE id=?""", dados + (p.id,))
            SyncRepo(self.bd).enfileirar("produtos", int(p.id), "atualizar")
            return int(p.id)

        with self.bd.transacao() as conn:
            cursor = conn.execute(
                """INSERT INTO produtos (nome, categoria, sku, unidade, preco_custo, preco_venda,
                       estoque_minimo, ativo, observacoes, controla_validade, estoque)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)""", dados + (float(p.estoque or 0),))
            novo = int(cursor.lastrowid)
            # estoque inicial entra como movimentação, para o saldo ficar auditável
            if float(p.estoque or 0):
                conn.execute(
                    """INSERT INTO estoque_movimentos
                           (produto_id, tipo, quantidade, saldo_apos, motivo)
                       VALUES (?, 'entrada', ?, ?, 'Estoque inicial')""",
                    (novo, float(p.estoque), float(p.estoque)))
                if int(p.controla_validade):
                    conn.execute(
                        """INSERT INTO produto_lotes (produto_id, lote, validade, quantidade)
                           VALUES (?, 'saldo inicial', '', ?)""", (novo, float(p.estoque)))
        SyncRepo(self.bd).enfileirar("produtos", novo, "inserir")
        return novo

    def excluir(self, produto_id: int) -> None:
        self.bd.executar("UPDATE produtos SET ativo=0 WHERE id=?", (produto_id,))
        SyncRepo(self.bd).enfileirar("produtos", produto_id, "excluir")

    def estoque_baixo(self) -> list[Produto]:
        return [Produto.de_row(r) for r in self.bd.consultar(
            self._SELECT + " WHERE ativo=1 AND estoque <= estoque_minimo ORDER BY estoque")]

    def valor_estoque(self) -> dict[str, float]:
        linha = self.bd.consultar_um(
            """SELECT COALESCE(SUM(estoque * preco_custo),0) AS custo,
                      COALESCE(SUM(estoque * preco_venda),0) AS venda,
                      COUNT(*) AS itens
                 FROM produtos WHERE ativo=1""")
        return {"custo": round(float(linha["custo"]), 2),
                "venda": round(float(linha["venda"]), 2),
                "itens": int(linha["itens"])}

    def mais_vendidos(self, inicio: date, fim: date, limite: int = 8) -> list[dict[str, Any]]:
        linhas = self.bd.consultar(
            """SELECT COALESCE(p.nome, vi.descricao) AS nome,
                      COALESCE(SUM(vi.quantidade),0) AS quantidade,
                      COALESCE(SUM(vi.quantidade * vi.preco_unitario - vi.desconto),0) AS receita
                 FROM venda_itens vi
                 JOIN vendas v ON v.id = vi.venda_id
                 LEFT JOIN produtos p ON p.id = vi.produto_id
                WHERE date(v.data) BETWEEN ? AND ? AND v.status <> 'cancelado'
                GROUP BY COALESCE(p.id, vi.descricao)
                ORDER BY quantidade DESC LIMIT ?""",
            (inicio.isoformat(), fim.isoformat(), limite))
        return [dict(r) for r in linhas]


# ============================================================== estoque
class EstoqueRepo(_Base):
    """Movimentações de estoque com saldo auditável."""

    def movimentar(self, produto_id: int, tipo: str, quantidade: float, motivo: str = "",
                   usuario: str = "sistema", venda_id: int | None = None,
                   conn=None, lote: str = "", validade: str = "",
                   lote_id: int | None = None) -> float:
        """Aplica a movimentação e devolve o saldo resultante.

        entrada -> soma; saida -> subtrai; ajuste -> define o saldo exato.

        Para produtos que **controlam validade**, a operação é delegada ao serviço
        de lotes: entrada por lote, saída em FEFO e recusa de lote vencido.
        """
        if tipo not in ("entrada", "saida", "ajuste"):
            raise ValueError(f"Tipo de movimentação inválido: {tipo}")
        quantidade = float(quantidade)
        if tipo in ("entrada", "saida") and quantidade <= 0:
            raise ValueError("A quantidade precisa ser maior que zero.")

        produto = self.bd.consultar_um(
            "SELECT controla_validade FROM produtos WHERE id=?", (produto_id,))
        if produto is not None and int(produto["controla_validade"] or 0) == 1:
            from app.services import lotes

            if tipo == "entrada":
                return lotes.entrada(self.bd, produto_id, quantidade, lote, validade,
                                     motivo or "Entrada de estoque", usuario, conn)
            if tipo == "saida":
                lotes.consumir(self.bd, produto_id, quantidade,
                               motivo or "Saída de estoque", usuario, venda_id, conn)
                return float(self.bd.escalar(
                    "SELECT estoque FROM produtos WHERE id=?", (produto_id,), 0.0))
            if not lote_id:
                raise ValueError(
                    "Este produto controla validade: escolha o lote para o ajuste.")
            return lotes.ajustar(self.bd, produto_id, int(lote_id), quantidade,
                                 motivo or "Ajuste de contagem", usuario, conn)

        def _aplicar(conexao) -> float:
            linha = conexao.execute("SELECT estoque FROM produtos WHERE id=?", (produto_id,)).fetchone()
            if linha is None:
                raise ValueError("Produto não encontrado.")
            atual = float(linha["estoque"])
            if tipo == "entrada":
                saldo, delta = atual + quantidade, quantidade
            elif tipo == "saida":
                saldo, delta = atual - quantidade, -quantidade
            else:
                saldo, delta = quantidade, quantidade - atual
            conexao.execute(
                "UPDATE produtos SET estoque=?, atualizado_em=datetime('now','localtime') WHERE id=?",
                (saldo, produto_id))
            conexao.execute(
                """INSERT INTO estoque_movimentos
                       (produto_id, tipo, quantidade, saldo_apos, motivo, venda_id, usuario)
                   VALUES (?,?,?,?,?,?,?)""",
                (produto_id, tipo, delta, saldo, motivo, venda_id, usuario))
            return saldo

        if conn is not None:
            return _aplicar(conn)
        with self.bd.transacao() as conexao:
            return _aplicar(conexao)

    def devolver_venda(self, venda_id: int, usuario: str = "sistema",
                       motivo: str = "Devolução da venda", conn=None) -> float:
        """Devolve ao estoque exatamente o que a venda baixou, no **mesmo lote**.

        Usa os movimentos gravados na venda como fonte da verdade — assim a
        devolução não inventa lote nem perde a validade do que voltou.
        """
        from app.services import lotes as servico_lotes

        def _aplicar(conexao) -> float:
            movimentos = conexao.execute(
                """SELECT m.produto_id, m.quantidade, m.lote_id,
                          COALESCE(l.lote,'') AS lote, COALESCE(l.validade,'') AS validade,
                          COALESCE(p.controla_validade,0) AS controla
                     FROM estoque_movimentos m
                     LEFT JOIN produto_lotes l ON l.id = m.lote_id
                     LEFT JOIN produtos p ON p.id = m.produto_id
                    WHERE m.venda_id = ? AND m.tipo = 'saida' AND m.quantidade < 0
                    ORDER BY m.id""", (venda_id,)).fetchall()
            total = 0.0
            for movimento in movimentos:
                quantidade = abs(float(movimento["quantidade"]))
                if quantidade <= 0:
                    continue
                produto_id = int(movimento["produto_id"])
                if int(movimento["controla"] or 0) == 1:
                    servico_lotes.entrada(self.bd, produto_id, quantidade,
                                          movimento["lote"], movimento["validade"],
                                          motivo, usuario, conexao)
                else:
                    self.movimentar(produto_id, "entrada", quantidade, motivo, usuario,
                                    None, conexao)
                total += quantidade
            return round(total, 3)

        if conn is not None:
            return _aplicar(conn)
        with self.bd.transacao() as conexao:
            return _aplicar(conexao)

    def historico(self, produto_id: int | None = None, limite: int = 100) -> list[MovimentoEstoque]:
        sql = """SELECT m.*, p.nome AS produto_nome,
                        COALESCE(l.lote,'') AS lote, COALESCE(l.validade,'') AS validade
                   FROM estoque_movimentos m
                   JOIN produtos p ON p.id = m.produto_id
                   LEFT JOIN produto_lotes l ON l.id = m.lote_id"""
        params: list[Any] = []
        if produto_id:
            sql += " WHERE m.produto_id = ?"
            params.append(produto_id)
        sql += " ORDER BY m.criado_em DESC, m.id DESC LIMIT ?"
        params.append(limite)
        return [MovimentoEstoque.de_row(r) for r in self.bd.consultar(sql, params)]


# ============================================================== vendas (PDV)
class VendaRepo(_Base):
    """Registro de vendas de produtos, com baixa de estoque na mesma transação."""

    def registrar(self, venda: Venda, itens: list[VendaItem], baixar_estoque: bool = True,
                  usuario: str = "sistema") -> int:
        if not itens:
            raise ValueError("Inclua pelo menos um produto na venda.")
        subtotal = round(sum(item.subtotal for item in itens), 2)
        desconto = round(float(venda.desconto or 0), 2)
        total = round(max(0.0, subtotal - desconto), 2)

        with self.bd.transacao() as conn:
            cursor = conn.execute(
                """INSERT INTO vendas (agendamento_id, cliente_id, data, subtotal, desconto, total,
                       forma_pagamento, status, observacoes)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (venda.agendamento_id, venda.cliente_id, venda.data or date.today().isoformat(),
                 subtotal, desconto, total, venda.forma_pagamento, venda.status, venda.observacoes))
            venda_id = int(cursor.lastrowid)
            self._gravar_itens(conn, venda_id, itens, baixar_estoque, usuario)
        SyncRepo(self.bd).enfileirar("vendas", venda_id, "inserir")
        return venda_id

    def _gravar_itens(self, conn, venda_id: int, itens: list[VendaItem],
                      baixar_estoque: bool, usuario: str) -> None:
        """Grava as linhas e baixa o estoque (produto direto ou componentes do kit)."""
        from app.services import kits as servico_kits

        for item in itens:
            conn.execute(
                """INSERT INTO venda_itens (venda_id, produto_id, kit_id, descricao, quantidade,
                       preco_unitario, desconto)
                   VALUES (?,?,?,?,?,?,?)""",
                (venda_id, item.produto_id, item.kit_id, item.descricao, float(item.quantidade),
                 float(item.preco_unitario), float(item.desconto)))
            if not baixar_estoque:
                continue
            if item.kit_id:
                servico_kits.baixar_estoque(self.bd, int(item.kit_id), float(item.quantidade),
                                            venda_id, usuario, conn)
            elif item.produto_id:
                EstoqueRepo(self.bd).movimentar(
                    int(item.produto_id), "saida", float(item.quantidade),
                    f"Venda #{venda_id}", usuario, venda_id, conn)

    def obter(self, venda_id: int) -> Venda | None:
        venda = Venda.de_row(self.bd.consultar_um(
            """SELECT v.*, COALESCE(c.nome,'Consumidor final') AS cliente_nome
                 FROM vendas v LEFT JOIN clientes c ON c.id = v.cliente_id
                WHERE v.id = ?""", (venda_id,)))
        if venda:
            venda.itens = self.itens(venda_id)
        return venda

    def itens(self, venda_id: int) -> list[VendaItem]:
        return [VendaItem.de_row(r) for r in self.bd.consultar(
            """SELECT vi.*, COALESCE(p.nome, vi.descricao) AS descricao
                 FROM venda_itens vi LEFT JOIN produtos p ON p.id = vi.produto_id
                WHERE vi.venda_id = ? ORDER BY vi.id""", (venda_id,))]

    def por_agendamento(self, agendamento_id: int) -> list[Venda]:
        vendas = [Venda.de_row(r) for r in self.bd.consultar(
            "SELECT * FROM vendas WHERE agendamento_id=? AND status<>'cancelado' ORDER BY id",
            (agendamento_id,))]
        for venda in vendas:
            venda.itens = self.itens(int(venda.id or 0))
        return vendas

    def listar(self, inicio: date, fim: date, status: str | None = None,
               limite: int = 500) -> list[Venda]:
        sql = """SELECT v.*, COALESCE(c.nome,'Consumidor final') AS cliente_nome
                   FROM vendas v LEFT JOIN clientes c ON c.id = v.cliente_id
                  WHERE date(v.data) BETWEEN ? AND ?"""
        params: list[Any] = [inicio.isoformat(), fim.isoformat()]
        if status:
            sql += " AND v.status = ?"
            params.append(status)
        sql += " ORDER BY v.data DESC, v.id DESC LIMIT ?"
        params.append(limite)
        return [Venda.de_row(r) for r in self.bd.consultar(sql, params)]

    def cancelar(self, venda_id: int, usuario: str = "sistema") -> None:
        """Cancela a venda e devolve ao estoque exatamente o que ela baixou."""
        with self.bd.transacao() as conn:
            conn.execute("UPDATE vendas SET status='cancelado' WHERE id=?", (venda_id,))
            EstoqueRepo(self.bd).devolver_venda(venda_id, usuario,
                                                f"Cancelamento da venda #{venda_id}", conn)
        SyncRepo(self.bd).enfileirar("vendas", venda_id, "atualizar")

    def atualizar(self, venda_id: int, venda: Venda, itens: list[VendaItem],
                  usuario: str = "sistema") -> None:
        """Reescreve a venda: devolve o que saiu (mesmos lotes) e baixa o novo.

        Tudo na mesma transação — se algo falhar, nem estoque nem venda mudam.
        """
        if not itens:
            raise ValueError("Inclua pelo menos um produto na venda.")
        with self.bd.transacao() as conn:
            EstoqueRepo(self.bd).devolver_venda(venda_id, usuario,
                                                f"Edição da venda #{venda_id}", conn)
            conn.execute("DELETE FROM venda_itens WHERE venda_id=?", (venda_id,))

            subtotal = round(sum(item.subtotal for item in itens), 2)
            desconto = round(float(venda.desconto or 0), 2)
            total = round(max(0.0, subtotal - desconto), 2)
            conn.execute(
                """UPDATE vendas SET agendamento_id=?, cliente_id=?, subtotal=?, desconto=?,
                       total=?, forma_pagamento=?, status=?, observacoes=? WHERE id=?""",
                (venda.agendamento_id, venda.cliente_id, subtotal, desconto, total,
                 venda.forma_pagamento, venda.status, venda.observacoes, venda_id))
            self._gravar_itens(conn, venda_id, itens, True, usuario)
        SyncRepo(self.bd).enfileirar("vendas", venda_id, "atualizar")

    def resumo(self, inicio: date, fim: date) -> dict[str, Any]:
        linha = self.bd.consultar_um(
            """SELECT COUNT(*) AS quantidade,
                      COALESCE(SUM(total),0) AS total,
                      COALESCE(SUM(desconto),0) AS desconto
                 FROM vendas WHERE date(data) BETWEEN ? AND ? AND status <> 'cancelado'""",
            (inicio.isoformat(), fim.isoformat()))
        quantidade = int(linha["quantidade"] or 0)
        total = float(linha["total"] or 0)
        return {"quantidade": quantidade, "total": round(total, 2),
                "desconto": round(float(linha["desconto"] or 0), 2),
                "ticket_medio": round(total / quantidade, 2) if quantidade else 0.0}


# ============================================================== kits e combos
class KitRepo(_Base):
    """Kits: itens vendáveis compostos por outros produtos."""

    def listar(self, somente_ativos: bool = True) -> list[Kit]:
        sql = "SELECT * FROM vw_kits"
        if somente_ativos:
            sql += " WHERE ativo = 1"
        sql += " ORDER BY nome COLLATE NOCASE"
        kits = [Kit.de_row(r) for r in self.bd.consultar(sql)]
        for kit in kits:
            kit.itens = self.itens(int(kit.id))
        return kits

    def obter(self, kit_id: int) -> Kit | None:
        kit = Kit.de_row(self.bd.consultar_um("SELECT * FROM vw_kits WHERE id=?", (kit_id,)))
        if kit:
            kit.itens = self.itens(kit_id)
        return kit

    def por_nome(self, nome: str) -> Kit | None:
        linha = self.bd.consultar_um(
            "SELECT id FROM kits WHERE nome = ? COLLATE NOCASE AND ativo = 1 LIMIT 1", (nome,))
        return self.obter(int(linha["id"])) if linha else None

    def itens(self, kit_id: int) -> list[KitItem]:
        from app.services import lotes as servico_lotes

        itens = [KitItem.de_row(r) for r in self.bd.consultar(
            """SELECT ki.*, p.nome AS produto_nome, p.unidade, p.preco_custo, p.preco_venda
                 FROM kit_itens ki JOIN produtos p ON p.id = ki.produto_id
                WHERE ki.kit_id = ? ORDER BY p.nome""", (kit_id,))]
        for item in itens:
            item.disponivel = servico_lotes.disponivel_valido(self.bd, int(item.produto_id))
        return itens

    def salvar(self, kit: Kit) -> int:
        if kit.id:
            self.bd.executar(
                "UPDATE kits SET nome=?, descricao=?, preco=?, cor=?, ativo=? WHERE id=?",
                (kit.nome.strip(), kit.descricao, float(kit.preco), kit.cor, int(kit.ativo), kit.id))
            kit_id = int(kit.id)
        else:
            kit_id = int(self.bd.executar(
                "INSERT INTO kits (nome, descricao, preco, cor, ativo) VALUES (?,?,?,?,?)",
                (kit.nome.strip(), kit.descricao, float(kit.preco), kit.cor, int(kit.ativo))))
        if kit.itens is not None:
            self.definir_itens(kit_id, kit.itens)
        SyncRepo(self.bd).enfileirar("kits", kit_id, "inserir" if not kit.id else "atualizar")
        return kit_id

    def definir_itens(self, kit_id: int, itens: list[KitItem]) -> None:
        with self.bd.transacao() as conn:
            conn.execute("DELETE FROM kit_itens WHERE kit_id=?", (kit_id,))
            for item in itens:
                if not item.produto_id or float(item.quantidade) <= 0:
                    continue
                conn.execute(
                    "INSERT INTO kit_itens (kit_id, produto_id, quantidade) VALUES (?,?,?)",
                    (kit_id, int(item.produto_id), float(item.quantidade)))

    def excluir(self, kit_id: int) -> None:
        self.bd.executar("UPDATE kits SET ativo=0 WHERE id=?", (kit_id,))
        SyncRepo(self.bd).enfileirar("kits", kit_id, "excluir")

    def mais_vendidos(self, inicio: date, fim: date, limite: int = 8) -> list[dict[str, Any]]:
        linhas = self.bd.consultar(
            """SELECT k.nome, COALESCE(SUM(vi.quantidade),0) AS quantidade,
                      COALESCE(SUM(vi.quantidade * vi.preco_unitario - vi.desconto),0) AS receita
                 FROM venda_itens vi
                 JOIN vendas v ON v.id = vi.venda_id
                 JOIN kits k ON k.id = vi.kit_id
                WHERE date(v.data) BETWEEN ? AND ? AND v.status <> 'cancelado'
                GROUP BY k.id ORDER BY quantidade DESC LIMIT ?""",
            (inicio.isoformat(), fim.isoformat(), limite))
        return [dict(r) for r in linhas]


# ============================================================== venda suspensa
class CarrinhoRepo(_Base):
    """Carrinhos guardados no balcão (venda suspensa)."""

    @staticmethod
    def serializar(itens: list[VendaItem]) -> str:
        return json.dumps([{
            "produto_id": item.produto_id, "kit_id": item.kit_id,
            "descricao": item.descricao, "quantidade": float(item.quantidade),
            "preco_unitario": float(item.preco_unitario), "desconto": float(item.desconto),
        } for item in itens], ensure_ascii=False)

    @staticmethod
    def desserializar(texto: str) -> list[VendaItem]:
        try:
            dados = json.loads(texto or "[]")
        except (ValueError, TypeError):
            return []
        return [VendaItem(produto_id=registro.get("produto_id"),
                          kit_id=registro.get("kit_id"),
                          descricao=registro.get("descricao", ""),
                          quantidade=float(registro.get("quantidade", 1)),
                          preco_unitario=float(registro.get("preco_unitario", 0)),
                          desconto=float(registro.get("desconto", 0)))
                for registro in dados]

    def salvar(self, itens: list[VendaItem], cliente_id: int | None = None,
               agendamento_id: int | None = None, descricao: str = "",
               usuario: str = "sistema") -> int:
        if not itens:
            raise ValueError("Não há itens para suspender.")
        total = round(sum(item.subtotal for item in itens), 2)
        return int(self.bd.executar(
            """INSERT INTO pdv_carrinhos (cliente_id, agendamento_id, descricao, itens, total, usuario)
               VALUES (?,?,?,?,?,?)""",
            (cliente_id, agendamento_id, descricao, self.serializar(itens), total, usuario)))

    def listar(self, limite: int = 50) -> list[dict[str, Any]]:
        linhas = self.bd.consultar(
            """SELECT c.*, COALESCE(cl.nome,'Consumidor final') AS cliente_nome,
                      (SELECT COUNT(*) FROM json_each(c.itens)) AS linhas_carrinho
                 FROM pdv_carrinhos c
                 LEFT JOIN clientes cl ON cl.id = c.cliente_id
                ORDER BY c.criado_em DESC LIMIT ?""", (limite,))
        return [dict(linha) for linha in linhas]

    def obter(self, carrinho_id: int) -> dict[str, Any] | None:
        linha = self.bd.consultar_um("SELECT * FROM pdv_carrinhos WHERE id=?", (carrinho_id,))
        if linha is None:
            return None
        dados = dict(linha)
        dados["itens_venda"] = self.desserializar(dados["itens"])
        return dados

    def remover(self, carrinho_id: int) -> None:
        self.bd.executar("DELETE FROM pdv_carrinhos WHERE id=?", (carrinho_id,))

    def quantidade(self) -> int:
        return int(self.bd.escalar("SELECT COUNT(*) FROM pdv_carrinhos"))


# ============================================================== configurações
class ConfigRepo(_Base):
    def obter(self, chave: str, padrao: str = "") -> str:
        linha = self.bd.consultar_um("SELECT valor FROM configuracoes WHERE chave=?", (chave,))
        return linha["valor"] if linha else padrao

    def definir(self, chave: str, valor: str) -> None:
        self.bd.executar(
            """INSERT INTO configuracoes (chave, valor) VALUES (?,?)
               ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor""", (chave, str(valor)))

    def todas(self) -> dict[str, str]:
        return {r["chave"]: r["valor"] for r in self.bd.consultar("SELECT chave, valor FROM configuracoes")}


# ============================================================== horários
class HorarioRepo(_Base):
    def listar(self) -> list[HorarioFuncionamento]:
        return [HorarioFuncionamento.de_row(r) for r in self.bd.consultar(
            "SELECT * FROM horarios_funcionamento ORDER BY dia_semana")]

    def salvar(self, h: HorarioFuncionamento) -> None:
        self.bd.executar(
            """UPDATE horarios_funcionamento
                  SET abre=?, fecha=?, intervalo_i=?, intervalo_f=?, ativo=?
                WHERE dia_semana=?""",
            (h.abre, h.fecha, h.intervalo_i, h.intervalo_f, int(h.ativo), h.dia_semana))


# ============================================================== lembretes
class LembreteRepo(_Base):
    def agendar(self, agendamento_id: int, enviar_em: datetime, mensagem: str,
                canal: str = "whatsapp") -> int:
        return int(self.bd.executar(
            """INSERT INTO lembretes (agendamento_id, canal, enviar_em, mensagem)
               VALUES (?,?,?,?)""", (agendamento_id, canal, dt_iso(enviar_em), mensagem)))

    def pendentes(self, ate: datetime | None = None) -> list[dict[str, Any]]:
        ate = ate or datetime.now()
        return [dict(r) for r in self.bd.consultar(
            """SELECT l.*, c.nome AS cliente_nome, c.telefone AS cliente_telefone,
                      a.inicio AS agendamento_inicio
                 FROM lembretes l
                 JOIN agendamentos a ON a.id = l.agendamento_id
                 JOIN clientes c ON c.id = a.cliente_id
                WHERE l.status='pendente' AND l.enviar_em <= ?
                ORDER BY l.enviar_em""", (dt_iso(ate),))]

    def marcar(self, lembrete_id: int, status: str, erro: str = "") -> None:
        self.bd.executar(
            "UPDATE lembretes SET status=?, erro=?, tentativas=tentativas+1 WHERE id=?",
            (status, erro, lembrete_id))

    def contagem_pendentes(self) -> int:
        return int(self.bd.escalar("SELECT COUNT(*) FROM lembretes WHERE status='pendente'"))


# ============================================================== sincronização
class SyncRepo(_Base):
    def enfileirar(self, entidade: str, entidade_id: int, operacao: str,
                   payload: dict[str, Any] | None = None) -> int:
        return int(self.bd.executar(
            """INSERT INTO sync_fila (entidade, entidade_id, operacao, payload)
               VALUES (?,?,?,?)""",
            (entidade, entidade_id, operacao, json.dumps(payload or {}, ensure_ascii=False))))

    def pendentes(self, limite: int = 200) -> list[dict[str, Any]]:
        return [dict(r) for r in self.bd.consultar(
            "SELECT * FROM sync_fila WHERE enviado_em IS NULL ORDER BY criado_em LIMIT ?", (limite,))]

    def marcar_enviado(self, ids: Iterable[int]) -> None:
        ids = list(ids)
        if not ids:
            return
        with self.bd.transacao() as conn:
            conn.executemany(
                "UPDATE sync_fila SET enviado_em=datetime('now','localtime') WHERE id=?",
                [(i,) for i in ids])

    def registrar_erro(self, sync_id: int, erro: str) -> None:
        self.bd.executar(
            "UPDATE sync_fila SET tentativas=tentativas+1, ultimo_erro=? WHERE id=?", (erro, sync_id))

    def contagem_pendentes(self) -> int:
        return int(self.bd.escalar("SELECT COUNT(*) FROM sync_fila WHERE enviado_em IS NULL"))


# ============================================================== auditoria
class AuditoriaRepo(_Base):
    def registrar(self, entidade: str, entidade_id: int | None, acao: str,
                  dados: str = "", usuario: str = "sistema") -> None:
        self.bd.executar(
            """INSERT INTO auditoria (entidade, entidade_id, acao, dados, usuario)
               VALUES (?,?,?,?,?)""", (entidade, entidade_id, acao, dados, usuario))

    def ultimos(self, limite: int = 50) -> list[dict[str, Any]]:
        return [dict(r) for r in self.bd.consultar(
            "SELECT * FROM auditoria ORDER BY id DESC LIMIT ?", (limite,))]


# ============================================================== usuários
class UsuarioRepo(_Base):
    def obter_por_email(self, email: str):
        return self.bd.consultar_um(
            "SELECT * FROM usuarios WHERE email=? COLLATE NOCASE AND ativo=1", (email,))

    def contar(self) -> int:
        return int(self.bd.escalar("SELECT COUNT(*) FROM usuarios"))

    def criar(self, nome: str, email: str, senha_hash: str) -> int:
        return int(self.bd.executar(
            "INSERT INTO usuarios (nome, email, senha_hash) VALUES (?,?,?)", (nome, email, senha_hash)))

    def registrar_acesso(self, usuario_id: int) -> None:
        self.bd.executar(
            "UPDATE usuarios SET ultimo_acesso=datetime('now','localtime') WHERE id=?", (usuario_id,))
