# -*- coding: utf-8 -*-
"""Fechamento unificado: serviço + produtos em um único caixa.

Regras que este módulo garante:

* o dinheiro entra por `pagamentos` (uma linha por forma, permitindo dividir);
* a venda de produtos é gravada e o estoque baixado na MESMA transação;
* o financeiro não conta a mesma entrada duas vezes — venda com pagamento
  vinculado não é somada de novo em "recebido";
* o troco só existe quando há dinheiro envolvido.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime

from app.db.connection import Banco, banco as banco_padrao
from app.db.repositories import (
    AgendamentoRepo, AuditoriaRepo, ConfigRepo, FinanceiroRepo, VendaRepo,
)
from app.domain.models import Pagamento, Venda, VendaItem, dt_iso
from app.domain import agenda as regras_agenda

FORMA_DINHEIRO = "Dinheiro"


@dataclass
class ResumoFechamento:
    servicos: float = 0.0
    produtos: float = 0.0
    desconto: float = 0.0
    total: float = 0.0

    @property
    def tem_produtos(self) -> bool:
        return self.produtos > 0


@dataclass
class ResultadoPagamento:
    ok: bool = True
    total: float = 0.0
    pago: float = 0.0
    falta: float = 0.0
    troco: float = 0.0
    mensagem: str = ""
    detalhes: list[str] = field(default_factory=list)


def resumo(agendamento, itens: list[VendaItem] | None = None,
           desconto_produtos: float = 0.0) -> ResumoFechamento:
    """Total do fechamento: serviço do atendimento + produtos da venda."""
    itens = itens or []
    servicos = float(getattr(agendamento, "valor_liquido", 0.0) or 0.0)
    subtotal_produtos = round(sum(item.subtotal for item in itens), 2)
    desconto = round(min(float(desconto_produtos or 0.0), subtotal_produtos), 2)
    produtos = round(subtotal_produtos - desconto, 2)
    return ResumoFechamento(servicos=round(servicos, 2), produtos=produtos,
                            desconto=desconto, total=round(servicos + produtos, 2))


def validar_pagamentos(pagamentos: list[tuple[str, float]], total: float) -> ResultadoPagamento:
    """Confere se as formas de pagamento cobrem o total e calcula o troco."""
    validos = [(forma, round(float(valor or 0), 2)) for forma, valor in pagamentos
               if float(valor or 0) > 0]
    pago = round(sum(valor for _, valor in validos), 2)
    total = round(float(total or 0), 2)

    if not validos:
        return ResultadoPagamento(ok=False, total=total, pago=0.0, falta=total,
                                  mensagem="Informe ao menos uma forma de pagamento.")
    if total <= 0:
        return ResultadoPagamento(ok=False, total=total, pago=pago,
                                  mensagem="O total do fechamento é zero.")
    if pago + 0.005 < total:
        return ResultadoPagamento(
            ok=False, total=total, pago=pago, falta=round(total - pago, 2),
            mensagem=f"Faltam {total - pago:.2f} para fechar o atendimento.")

    troco = round(pago - total, 2)
    if troco > 0.005:
        em_dinheiro = round(sum(valor for forma, valor in validos
                                if forma == FORMA_DINHEIRO), 2)
        if em_dinheiro + 0.005 < troco:
            return ResultadoPagamento(
                ok=False, total=total, pago=pago, troco=troco,
                mensagem="O valor pago é maior que o total, mas não há dinheiro "
                         "suficiente para o troco.",
                detalhes=[f"Troco necessário: {troco:.2f}",
                          f"Recebido em dinheiro: {em_dinheiro:.2f}"])
    return ResultadoPagamento(ok=True, total=total, pago=pago, troco=troco)


def registrar(bd: Banco | None, agendamento_id: int, itens: list[VendaItem],
              desconto_produtos: float, pagamentos: list[tuple[str, float]],
              concluir: bool = True, usuario: str = "sistema",
              observacoes: str = "") -> dict:
    """Grava o fechamento completo (venda + pagamentos + situação do atendimento).

    Devolve um dicionário com os identificadores criados e o resumo financeiro.
    """
    bd = bd or banco_padrao
    agendamento = AgendamentoRepo(bd).obter(agendamento_id)
    if agendamento is None:
        raise ValueError("Atendimento não encontrado.")

    resumo_final = resumo(agendamento, itens, desconto_produtos)
    conferencia = validar_pagamentos(pagamentos, resumo_final.total)
    if not conferencia.ok:
        raise ValueError(conferencia.mensagem)

    formas = [(forma, round(float(valor), 2)) for forma, valor in pagamentos
              if float(valor or 0) > 0]
    forma_predominante = max(formas, key=lambda par: par[1])[0] if formas else "Pix"
    venda_id: int | None = None

    if itens:
        venda = Venda(
            agendamento_id=agendamento.id,
            cliente_id=agendamento.cliente_id,
            data=date.today().isoformat(),
            desconto=resumo_final.desconto,
            forma_pagamento=forma_predominante,
            status="recebido",
            observacoes=observacoes)
        venda_id = VendaRepo(bd).registrar(venda, itens, True, usuario)
        if conferencia.troco:
            FinanceiroRepo(bd).definir_troco(venda_id, conferencia.troco)

    financeiro = FinanceiroRepo(bd)
    for forma, valor in formas:
        financeiro.registrar_pagamento(Pagamento(
            agendamento_id=agendamento.id,
            venda_id=venda_id,
            descricao=(f"Fechamento do atendimento #{agendamento.id}"
                       + (f" + venda #{venda_id}" if venda_id else "")),
            valor=valor,
            forma=forma,
            tipo="final",
            data=date.today().isoformat(),
            status="recebido"))

    if concluir and agendamento.status != "concluido":
        ok, mensagem = regras_agenda.alterar_status(agendamento.id, "concluido", bd)
        if not ok:
            raise ValueError(f"Não foi possível concluir o atendimento: {mensagem}")

    AuditoriaRepo(bd).registrar(
        "fechamento", agendamento.id, "registrar",
        f"serviços {resumo_final.servicos:.2f} + produtos {resumo_final.produtos:.2f} = "
        f"{resumo_final.total:.2f} | formas: "
        f"{', '.join(f'{f} {v:.2f}' for f, v in formas)}"
        + (f" | troco {conferencia.troco:.2f}" if conferencia.troco else ""),
        usuario)

    return {
        "agendamento_id": agendamento.id,
        "venda_id": venda_id,
        "cliente_id": agendamento.cliente_id,
        "servicos": resumo_final.servicos,
        "produtos": resumo_final.produtos,
        "desconto": resumo_final.desconto,
        "total": resumo_final.total,
        "pago": conferencia.pago,
        "troco": conferencia.troco,
        "formas": formas,
        "quando": dt_iso(datetime.now()),
    }


def resumo_do_dia(bd: Banco | None = None, dia: date | None = None) -> dict:
    """Conferência de caixa: entradas por forma de pagamento no dia."""
    bd = bd or banco_padrao
    dia = dia or date.today()
    recebido = FinanceiroRepo(bd).resumo(dia, dia)
    formas = FinanceiroRepo(bd).por_forma_pagamento(dia, dia)
    trocos = bd.escalar(
        "SELECT COALESCE(SUM(troco),0) FROM vendas WHERE date(data)=? AND status<>'cancelado'",
        (dia.isoformat(),), 0.0)
    return {
        "receita": recebido.receita,
        "recebido": recebido.recebido,
        "pendente": recebido.pendente,
        "troco": round(float(trocos or 0), 2),
        "formas": formas,
        "fechamento_unificado": ConfigRepo(bd).obter("fechamento_unificado", "1") != "0",
    }
