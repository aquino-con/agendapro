# -*- coding: utf-8 -*-
"""Impressão de recibo do atendimento e da agenda do dia (impressora ou PDF).

O HTML é montado com tabelas e estilos simples de propósito: assim ele é
renderizado corretamente tanto pelo Qt (impressão direta) quanto pelo navegador.
"""
from __future__ import annotations

import tempfile
from datetime import date, datetime
from pathlib import Path

from app import config, utils
from app.db.connection import Banco, banco as banco_padrao
from app.db.repositories import ConfigRepo, FinanceiroRepo, VendaRepo

RODAPE_FISCAL = ("Documento não fiscal — emitido pelo AgendaPro para controle interno "
                 "do estabelecimento.")

ESTILO = """
body { font-family: "Segoe UI", Arial, sans-serif; color: #16202C; font-size: 12px; margin: 0; }
h1 { font-size: 20px; margin: 0 0 2px 0; }
h2 { font-size: 14px; margin: 18px 0 6px 0; }
.muted { color: #5A6B7D; }
.small { font-size: 10px; color: #94A2B3; }
table { border-collapse: collapse; width: 100%; }
td, th { padding: 6px 8px; border-bottom: 1px solid #EEF2F7; text-align: left; vertical-align: top; }
th { background: #F8FAFD; color: #94A2B3; font-size: 10px; text-transform: uppercase; }
.right { text-align: right; }
.total { font-size: 16px; font-weight: bold; }
.box { border: 1px solid #E3E8EF; border-radius: 8px; padding: 10px 12px; background: #FBFCFE; }
.linha { border-top: 1px solid #E3E8EF; margin: 14px 0; }
"""


def empresas_dados(bd: Banco | None = None) -> dict[str, str]:
    config_repo = ConfigRepo(bd or banco_padrao)
    return {
        "nome": config_repo.obter("empresa_nome", "Meu Estúdio"),
        "documento": config_repo.obter("empresa_documento", ""),
        "telefone": config_repo.obter("empresa_telefone", ""),
        "endereco": config_repo.obter("empresa_endereco", ""),
        "email": config_repo.obter("empresa_email", ""),
    }


def _cabecalho(empresa: dict[str, str], titulo: str, subtitulo: str = "") -> str:
    linhas = [f"<h1>{_e(empresa.get('nome', ''))}</h1>"]
    contato = " · ".join(v for v in (empresa.get("documento", ""), empresa.get("telefone", ""),
                                     empresa.get("email", "")) if v)
    if contato:
        linhas.append(f'<div class="muted">{_e(contato)}</div>')
    if empresa.get("endereco"):
        linhas.append(f'<div class="muted">{_e(empresa["endereco"])}</div>')
    linhas.append('<div class="linha"></div>')
    linhas.append(f"<h2>{_e(titulo)}</h2>")
    if subtitulo:
        linhas.append(f'<div class="muted">{_e(subtitulo)}</div>')
    return "".join(linhas)


def _rodape(emitido_em: datetime | None = None) -> str:
    emitido_em = emitido_em or datetime.now()
    return (f'<div class="linha"></div><div class="small">{_e(RODAPE_FISCAL)}<br>'
            f'Emitido em {emitido_em:%d/%m/%Y às %H:%M} · AgendaPro</div>')


def _e(texto) -> str:
    return (str(texto or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def _documento(titulo: str, corpo: str) -> str:
    return (f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">'
            f"<title>{_e(titulo)}</title><style>{ESTILO}</style></head><body>{corpo}</body></html>")


# ------------------------------------------------------------------ recibo
def recibo_html(agendamento, empresa: dict[str, str] | None = None,
                pagamentos: list | None = None, vendas: list | None = None) -> str:
    """Recibo de um atendimento, com produtos vendidos e pagamentos lançados."""
    empresa = empresa or {}
    inicio = agendamento.inicio_dt or datetime.now()
    fim = agendamento.fim_dt or inicio
    linhas = [
        '<table>',
        f'<tr><td class="muted">Cliente</td><td><b>{_e(agendamento.cliente_nome)}</b></td>',
        f'<td class="muted">Telefone</td><td>{_e(utils.telefone_formatado(agendamento.cliente_telefone or "") or "—")}</td></tr>',
        f'<tr><td class="muted">Data</td><td>{_e(utils.data_br(agendamento.inicio))}</td>',
        f'<td class="muted">Horário</td><td>{inicio:%H:%M} às {fim:%H:%M} '
        f'({_e(utils.duracao(agendamento.duracao_min))})</td></tr>',
        f'<tr><td class="muted">Profissional</td><td>{_e(agendamento.profissional_nome)}</td>',
        f'<td class="muted">Situação</td><td>{_e(_rotulo_status(agendamento.status))}</td></tr>',
        "</table>",
    ]
    if agendamento.observacoes:
        linhas.append(f'<div class="box small">Observações: {_e(agendamento.observacoes)}</div>')

    linhas.append("<h2>Serviços</h2><table>")
    linhas.append("<tr><th>Descrição</th><th class='right'>Valor</th></tr>")
    linhas.append(f"<tr><td>{_e(agendamento.servico_nome or 'Atendimento')}</td>"
                  f"<td class='right'>{_e(utils.moeda(agendamento.valor))}</td></tr>")
    if agendamento.desconto:
        linhas.append(f"<tr><td>Desconto</td><td class='right'>- {_e(utils.moeda(agendamento.desconto))}</td></tr>")
    linhas.append("</table>")

    total_produtos = 0.0
    if vendas:
        linhas.append("<h2>Produtos</h2><table>")
        linhas.append("<tr><th>Produto</th><th class='right'>Qtd</th>"
                      "<th class='right'>Unitário</th><th class='right'>Subtotal</th></tr>")
        for venda in vendas:
            for item in getattr(venda, "itens", []):
                total_produtos += item.subtotal
                linhas.append(
                    f"<tr><td>{_e(item.descricao)}</td>"
                    f"<td class='right'>{item.quantidade:g}</td>"
                    f"<td class='right'>{_e(utils.moeda(item.preco_unitario))}</td>"
                    f"<td class='right'>{_e(utils.moeda(item.subtotal))}</td></tr>")
        linhas.append("</table>")

    total = float(agendamento.valor_liquido) + total_produtos
    linhas.append("<table>")
    linhas.append(f"<tr><td class='muted'>Serviços</td>"
                  f"<td class='right'>{_e(utils.moeda(agendamento.valor_liquido))}</td></tr>")
    if total_produtos:
        linhas.append(f"<tr><td class='muted'>Produtos</td>"
                      f"<td class='right'>{_e(utils.moeda(total_produtos))}</td></tr>")
    linhas.append(f"<tr><td class='total'>Total</td>"
                  f"<td class='right total'>{_e(utils.moeda(total))}</td></tr>")
    linhas.append("</table>")

    if pagamentos:
        linhas.append("<h2>Pagamentos</h2><table>")
        linhas.append("<tr><th>Forma</th><th>Data</th><th class='right'>Valor</th></tr>")
        for pagamento in pagamentos:
            linhas.append(
                f"<tr><td>{_e(pagamento.forma)}</td><td>{_e(utils.data_br(pagamento.data))}</td>"
                f"<td class='right'>{_e(utils.moeda(pagamento.valor))}</td></tr>")
        linhas.append("</table>")
    else:
        linhas.append('<div class="small">Nenhum pagamento lançado para este atendimento.</div>')

    corpo = (_cabecalho(empresa, "Recibo de atendimento",
                        f"Atendimento #{agendamento.id}") + "".join(linhas) + _rodape())
    return _documento("Recibo de atendimento", corpo)


def _rotulo_status(status: str) -> str:
    from app import config as config_app

    return dict(config_app.STATUS_AGENDAMENTO).get(status, status)


# ------------------------------------------------------------------ venda avulsa
def recibo_venda_html(venda, empresa: dict[str, str] | None = None) -> str:
    """Comprovante de uma venda de produtos (avulsa ou vinculada a um atendimento)."""
    empresa = empresa or {}
    linhas = [
        "<table>",
        f'<tr><td class="muted">Venda</td><td><b>#{_e(venda.id)}</b></td>',
        f'<td class="muted">Data</td><td>{_e(utils.data_br(venda.data))}</td></tr>',
        f'<tr><td class="muted">Cliente</td><td>{_e(venda.cliente_nome or "Consumidor final")}</td>',
        f'<td class="muted">Forma de pagamento</td><td>{_e(venda.forma_pagamento)}</td></tr>',
        f'<tr><td class="muted">Situação</td><td>{_e(_rotulo_venda(venda.status))}</td>',
        f'<td class="muted">Atendimento</td>'
        f'<td>{("#" + str(venda.agendamento_id)) if venda.agendamento_id else "—"}</td></tr>',
        "</table>",
        "<h2>Itens</h2><table>",
        "<tr><th>Produto</th><th class='right'>Qtd</th><th class='right'>Unitário</th>"
        "<th class='right'>Desconto</th><th class='right'>Subtotal</th></tr>",
    ]
    for item in getattr(venda, "itens", []):
        linhas.append(
            f"<tr><td>{_e(item.descricao)}</td>"
            f"<td class='right'>{item.quantidade:g}</td>"
            f"<td class='right'>{_e(utils.moeda(item.preco_unitario))}</td>"
            f"<td class='right'>{_e(utils.moeda(item.desconto)) if item.desconto else '—'}</td>"
            f"<td class='right'>{_e(utils.moeda(item.subtotal))}</td></tr>")
    linhas.append("</table>")

    linhas.append("<table>")
    linhas.append(f"<tr><td class='muted'>Subtotal</td>"
                  f"<td class='right'>{_e(utils.moeda(venda.subtotal))}</td></tr>")
    if venda.desconto:
        linhas.append(f"<tr><td class='muted'>Desconto</td>"
                      f"<td class='right'>- {_e(utils.moeda(venda.desconto))}</td></tr>")
    linhas.append(f"<tr><td class='total'>Total</td>"
                  f"<td class='right total'>{_e(utils.moeda(venda.total))}</td></tr>")
    if getattr(venda, "troco", 0):
        linhas.append(f"<tr><td class='muted'>Troco</td>"
                      f"<td class='right'>{_e(utils.moeda(venda.troco))}</td></tr>")
    linhas.append("</table>")
    if venda.observacoes:
        linhas.append(f'<div class="box small">Observações: {_e(venda.observacoes)}</div>')

    corpo = (_cabecalho(empresa, "Comprovante de venda", f"Venda #{venda.id}")
             + "".join(linhas) + _rodape())
    return _documento("Comprovante de venda", corpo)


def _rotulo_venda(status: str) -> str:
    return {"recebido": "Pago", "pendente": "A receber", "cancelado": "Cancelada"}.get(
        status, status)


# ------------------------------------------------------------------ comissões
def folha_comissoes_html(resumo, empresa: dict[str, str] | None = None) -> str:
    """Folha de comissões do período, pronta para conferir e assinar."""
    empresa = empresa or {}
    linhas = [
        "<table>",
        "<tr><th>Profissional</th><th class='right'>Atend.</th>"
        "<th class='right'>Serviços</th><th class='right'>Comissão serviço</th>"
        "<th class='right'>Vendas</th><th class='right'>Produtos</th>"
        "<th class='right'>Comissão produto</th><th class='right'>Total</th></tr>",
    ]
    for item in resumo.profissionais:
        if not (item.atendimentos or item.vendas):
            continue
        linhas.append(
            f"<tr><td>{_e(item.nome)}<div class='small'>{_e(item.cargo)}</div></td>"
            f"<td class='right'>{item.atendimentos}</td>"
            f"<td class='right'>{_e(utils.moeda(item.receita_servicos))}</td>"
            f"<td class='right'>{_e(utils.moeda(item.comissao_servicos))} "
            f"<span class='small'>({item.percentual_servicos:.1f}%)</span></td>"
            f"<td class='right'>{item.vendas}</td>"
            f"<td class='right'>{_e(utils.moeda(item.receita_produtos))}</td>"
            f"<td class='right'>{_e(utils.moeda(item.comissao_produtos))} "
            f"<span class='small'>({item.percentual_produtos:.1f}%)</span></td>"
            f"<td class='right'><b>{_e(utils.moeda(item.total_comissao))}</b></td></tr>")
    linhas.append("</table>")
    linhas.append("<table>")
    linhas.append(f"<tr><td class='muted'>{resumo.atendimentos} atendimento(s) concluído(s) · "
                  f"serviços {_e(utils.moeda(resumo.receita_servicos))} · "
                  f"produtos {_e(utils.moeda(resumo.receita_produtos))}</td>"
                  f"<td class='right total'>Comissões: "
                  f"{_e(utils.moeda(resumo.total_comissao))}</td></tr>")
    linhas.append("</table>")
    linhas.append('<div class="small">Serviço: comissão sobre atendimentos concluídos no período. '
                  'Produto: comissão sobre as vendas ligadas a um atendimento do profissional '
                  '(venda de balcão sem atendimento não gera comissão). '
                  'Vendas e atendimentos cancelados ficam fora da conta.</div>')

    corpo = (_cabecalho(empresa, "Folha de comissões",
                        f"{utils.data_br(resumo.inicio)} a {utils.data_br(resumo.fim)}")
             + "".join(linhas) + _rodape())
    return _documento("Folha de comissões", corpo)


def detalhe_comissao_html(profissional, lancamentos: list[dict], inicio: date, fim: date,
                          empresa: dict[str, str] | None = None) -> str:
    """Conferência dos lançamentos que compõem a comissão de um profissional."""
    empresa = empresa or {}
    total_servico = sum(item["valor"] for item in lancamentos if item["tipo"] == "servico")
    total_produto = sum(item["valor"] for item in lancamentos if item["tipo"] == "produto")
    percentual_servico = float(getattr(profissional, "comissao_pct", 0) or 0)
    percentual_produto = float(getattr(profissional, "comissao_produtos_pct", 0) or 0)
    comissao_servico = total_servico * percentual_servico / 100
    comissao_produto = total_produto * percentual_produto / 100

    linhas = ["<table>",
              "<tr><th>Data</th><th>Lançamento</th><th>Tipo</th>"
              "<th class='right'>Valor</th><th>Referência</th></tr>"]
    for item in lancamentos:
        linhas.append(
            f"<tr><td>{_e(utils.data_br(item['data']))}</td>"
            f"<td>{_e(item['descricao'])}</td>"
            f"<td>{'Serviço' if item['tipo'] == 'servico' else 'Produto'}</td>"
            f"<td class='right'>{_e(utils.moeda(item['valor']))}</td>"
            f"<td>{_e(item['referencia'])}</td></tr>")
    linhas.append("</table>")
    linhas.append("<table>")
    linhas.append(f"<tr><td class='muted'>Serviços {_e(utils.moeda(total_servico))} × "
                  f"{percentual_servico:.1f}%</td>"
                  f"<td class='right'>{_e(utils.moeda(comissao_servico))}</td></tr>")
    linhas.append(f"<tr><td class='muted'>Produtos {_e(utils.moeda(total_produto))} × "
                  f"{percentual_produto:.1f}%</td>"
                  f"<td class='right'>{_e(utils.moeda(comissao_produto))}</td></tr>")
    linhas.append(f"<tr><td class='total'>Comissão do período</td>"
                  f"<td class='right total'>{_e(utils.moeda(comissao_servico + comissao_produto))}"
                  f"</td></tr>")
    linhas.append("</table>")

    nome = getattr(profissional, "nome", "Profissional")
    titulo_periodo = f"{nome} · {utils.data_br(inicio)} a {utils.data_br(fim)}"
    corpo = (_cabecalho(empresa, "Conferência de comissão", titulo_periodo)
             + "".join(linhas) + _rodape())
    return _documento("Conferência de comissão", corpo)


# ------------------------------------------------------------------ agenda do dia
def agenda_dia_html(agendamentos: list, dia: date, empresa: dict[str, str] | None = None,
                    titulo_periodo: str | None = None) -> str:
    """Lista impressa da agenda de um dia (ou de um período), com totais."""
    empresa = empresa or {}
    total = sum(float(a.valor_liquido) for a in agendamentos)
    minutos = sum(int(a.duracao_min) for a in agendamentos)
    linhas = ["<table>",
              "<tr><th>Hora</th><th>Cliente</th><th>Serviço</th><th>Profissional</th>"
              "<th>Situação</th><th class='right'>Valor</th></tr>"]
    for agendamento in agendamentos:
        linhas.append(
            f"<tr><td>{_e(utils.hora_br(agendamento.inicio))}<div class='small'>"
            f"{_e(utils.data_curta(agendamento.inicio))}</div></td>"
            f"<td>{_e(agendamento.cliente_nome)}<div class='small'>"
            f"{_e(utils.telefone_formatado(agendamento.cliente_telefone or ''))}</div></td>"
            f"<td>{_e(agendamento.servico_nome or 'Atendimento')}</td>"
            f"<td>{_e(agendamento.profissional_nome)}</td>"
            f"<td>{_e(_rotulo_status(agendamento.status))}</td>"
            f"<td class='right'>{_e(utils.moeda(agendamento.valor_liquido))}</td></tr>")
    linhas.append("</table>")
    linhas.append("<table>")
    linhas.append(f"<tr><td class='muted'>{len(agendamentos)} atendimento(s) · "
                  f"{_e(utils.duracao(minutos))} de agenda</td>"
                  f"<td class='right total'>Total previsto: {_e(utils.moeda(total))}</td></tr>")
    linhas.append("</table>")
    if not agendamentos:
        linhas.append('<div class="box">Nenhum atendimento agendado para este dia.</div>')

    corpo = (_cabecalho(empresa, "Agenda do dia", titulo_periodo or utils.data_extenso(dia))
             + "".join(linhas) + _rodape())
    return _documento("Agenda do dia", corpo)


# ------------------------------------------------------------------ saída
def salvar_pdf(html: str, caminho: Path | str) -> Path:
    """Gera um PDF a partir do HTML.

    Usa `QPdfWriter` (não passa pelo subsistema de impressão do Windows), então
    funciona também em servidores, sessões remotas e dentro do executável.
    """
    from PySide6.QtCore import QMarginsF, QSizeF
    from PySide6.QtGui import QPageLayout, QPageSize, QPainter, QPdfWriter, QTextDocument

    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)

    escritor = QPdfWriter(str(caminho))
    escritor.setPageSize(QPageSize(QPageSize.A4))
    escritor.setPageMargins(QMarginsF(15, 15, 15, 15), QPageLayout.Millimeter)
    escritor.setResolution(300)
    escritor.setTitle("AgendaPro")

    documento = QTextDocument()
    documento.setHtml(html)
    documento.setPageSize(QSizeF(escritor.width(), escritor.height()))

    pintor = QPainter(escritor)
    try:
        deslocamento = 0.0
        altura_pagina = float(escritor.height())
        altura_total = float(documento.size().height())
        while True:
            pintor.save()
            pintor.translate(0, -deslocamento)
            documento.drawContents(pintor)
            pintor.restore()
            deslocamento += altura_pagina
            if deslocamento >= altura_total:
                break
            escritor.newPage()
    finally:
        pintor.end()
    return caminho


def imprimir(pai, html: str, titulo: str = "Imprimir") -> bool:
    """Abre a caixa de impressão do Windows (inclui 'Microsoft Print to PDF')."""
    from PySide6.QtGui import QTextDocument
    from PySide6.QtPrintSupport import QPrintDialog, QPrinter

    documento = QTextDocument()
    documento.setHtml(html)
    impressora = QPrinter(QPrinter.HighResolution)
    dialogo = QPrintDialog(impressora, pai)
    dialogo.setWindowTitle(titulo)
    if dialogo.exec() != QPrintDialog.Accepted:
        return False
    documento.print_(impressora)
    return True


def abrir_previa(html: str, titulo: str = "documento") -> Path:
    """Salva o HTML em arquivo temporário e abre no navegador padrão."""
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices

    nome = f"agendapro_{titulo.lower().replace(' ', '_')}_{datetime.now():%Y%m%d_%H%M%S}.html"
    destino = Path(tempfile.gettempdir()) / nome
    destino.write_text(html, encoding="utf-8")
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(destino)))
    return destino


def recibo_do_agendamento(bd: Banco | None = None, agendamento_id: int = 0) -> tuple[str, object]:
    """Monta o recibo já com pagamentos e produtos do atendimento."""
    from app.db.repositories import AgendamentoRepo

    bd = bd or banco_padrao
    agendamento = AgendamentoRepo(bd).obter(agendamento_id)
    if agendamento is None:
        raise ValueError("Agendamento não encontrado.")
    pagamentos = _pagamentos(bd, agendamento_id)
    vendas = VendaRepo(bd).por_agendamento(agendamento_id)
    return recibo_html(agendamento, empresas_dados(bd), pagamentos, vendas), agendamento


def _pagamentos(bd: Banco, agendamento_id: int) -> list:
    from app.domain.models import Pagamento

    return [Pagamento.de_row(r) for r in bd.consultar(
        "SELECT * FROM pagamentos WHERE agendamento_id=? ORDER BY data", (agendamento_id,))]
