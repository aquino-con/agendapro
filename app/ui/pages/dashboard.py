# -*- coding: utf-8 -*-
"""Dashboard: visão do dia, ocupação da semana e alertas inteligentes."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget,
)

from app import utils as utils_ui
from app.db.repositories import AgendamentoRepo, ProfissionalRepo
from app.domain import agenda
from app.domain.models import para_dt
from app.ui import icons, theme
from app.ui.charts import GraficoBarras
from app.ui.dialogs import DialogoAgendamento
from app.ui.pagina import Pagina
from app.ui.widgets import (
    Avatar, Card, CabecalhoCard, Chip, ChipStatus, Divisor, EstadoVazio, KpiCard, botao,
    limpar_layout,
)

NOMES_TOM = {
    "primary": ("primary", "primary_l"),
    "green": ("green", "green_l"),
    "amber": ("amber", "amber_l"),
    "red": ("red", "red_l"),
    "purple": ("purple", "purple_l"),
    "teal": ("teal", "teal_l"),
}


class LinhaAgendamento(QFrame):
    """Uma linha da lista 'Agenda de hoje'."""

    def __init__(self, agendamento, janela, pai: QWidget | None = None):
        super().__init__(pai)
        self.agendamento = agendamento
        self.janela = janela
        self.setCursor(Qt.PointingHandCursor)
        self.setStyleSheet(f"QFrame {{ background: transparent; border: none; }}")
        linha = QHBoxLayout(self)
        linha.setContentsMargins(4, 10, 4, 10)
        linha.setSpacing(14)

        inicio = agendamento.inicio_dt or datetime.now()
        fim = agendamento.fim_dt or inicio
        coluna_hora = QVBoxLayout()
        coluna_hora.setSpacing(0)
        hora = QLabel(f"{inicio:%H:%M}")
        hora.setStyleSheet("font-size: 13.5px; font-weight: 700;")
        duracao = QLabel(utils_ui.duracao(agendamento.duracao_min))
        duracao.setObjectName("SubTitulo")
        coluna_hora.addWidget(hora)
        coluna_hora.addWidget(duracao)
        bloco_hora = QWidget()
        bloco_hora.setLayout(coluna_hora)
        bloco_hora.setFixedWidth(64)
        linha.addWidget(bloco_hora)

        cor = agendamento.servico_cor or agendamento.profissional_cor or theme.cor("primary")
        barra = QFrame()
        barra.setFixedSize(4, 46)
        barra.setStyleSheet(f"background: {cor}; border-radius: 2px; border: none;")
        linha.addWidget(barra)

        linha.addWidget(Avatar(agendamento.iniciais, cor, utils_ui.fundo_suave(cor), 38))

        coluna_nome = QVBoxLayout()
        coluna_nome.setSpacing(1)
        nome = QLabel(agendamento.cliente_nome)
        nome.setStyleSheet("font-size: 13.5px; font-weight: 600;")
        servico = QLabel(agendamento.servico_nome or "Atendimento")
        servico.setObjectName("SubTitulo")
        coluna_nome.addWidget(nome)
        coluna_nome.addWidget(servico)
        bloco_nome = QWidget()
        bloco_nome.setLayout(coluna_nome)
        linha.addWidget(bloco_nome, 1)

        prof = QLabel(f"com {agendamento.profissional_nome.split()[0]}")
        prof.setStyleSheet(f"color: {theme.cor('muted')}; font-size: 11.5px;")
        linha.addWidget(prof)
        linha.addWidget(ChipStatus(agendamento.status))

    def mousePressEvent(self, evento) -> None:  # noqa: N802
        self.janela.abrir_agendamento(self.agendamento.id)


class CartaoAlerta(QFrame):
    def __init__(self, alerta: dict, pai: QWidget | None = None):
        super().__init__(pai)
        self.setStyleSheet("QFrame { background: transparent; border: none; }")
        tom = alerta.get("tom", "primary")
        cor, fundo = theme.cor_tom(tom)
        linha = QHBoxLayout(self)
        linha.setContentsMargins(0, 6, 0, 6)
        linha.setSpacing(12)
        caixa = QLabel()
        caixa.setFixedSize(36, 36)
        caixa.setAlignment(Qt.AlignCenter)
        caixa.setPixmap(icons.pixmap(alerta.get("icone", "bell"), cor, 18))
        caixa.setStyleSheet(f"background: {fundo}; border-radius: 10px; border: none;")
        linha.addWidget(caixa)
        coluna = QVBoxLayout()
        coluna.setSpacing(1)
        titulo = QLabel(alerta.get("titulo", ""))
        titulo.setStyleSheet("font-size: 12.5px; font-weight: 600;")
        titulo.setWordWrap(True)
        texto = QLabel(alerta.get("texto", ""))
        texto.setObjectName("SubTitulo")
        texto.setWordWrap(True)
        coluna.addWidget(titulo)
        coluna.addWidget(texto)
        linha.addLayout(coluna, 1)


class PaginaDashboard(Pagina):
    titulo = "Dashboard"
    subtitulo = ""
    acao_principal = "Novo agendamento"
    icone_acao = "plus"

    def __init__(self, janela, pai: QWidget | None = None):
        super().__init__(janela, pai)
        self.agendamentos = AgendamentoRepo(self.bd)
        self.hoje = date.today()

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(24, 20, 24, 20)
        raiz.setSpacing(16)

        # ---------------------------------------------------------- KPIs
        self.linha_kpis = QHBoxLayout()
        self.linha_kpis.setSpacing(16)
        self.kpi_total = KpiCard("Agendamentos hoje", "0", "calendar", "", "primary")
        self.kpi_ocupacao = KpiCard("Taxa de ocupação", "0%", "chart", "", "green")
        self.kpi_receita = KpiCard("Receita prevista", "R$ 0,00", "money", "", "purple")
        self.kpi_livres = KpiCard("Horários livres", "0", "clock", "", "amber")
        for kpi in (self.kpi_total, self.kpi_ocupacao, self.kpi_receita, self.kpi_livres):
            self.linha_kpis.addWidget(kpi, 1)
        raiz.addLayout(self.linha_kpis)

        # ---------------------------------------------------------- corpo
        corpo = QHBoxLayout()
        corpo.setSpacing(16)

        self.cartao_agenda = Card()
        cabecalho = CabecalhoCard("Agenda de hoje", "")
        self.chip_data = Chip("", theme.cor("primary"), theme.cor("primary_l"), False)
        cabecalho.adicionar(self.chip_data)
        link = botao("Ver agenda completa", None)
        link.setStyleSheet("border: none; background: transparent; color: %s; font-weight: 700;" %
                           theme.cor("primary"))
        link.clicked.connect(lambda: self.janela.trocar_pagina("agenda"))
        cabecalho.adicionar(link)
        self.cartao_agenda.corpo().addWidget(cabecalho)
        self.cartao_agenda.corpo().addWidget(Divisor())

        self.area_lista = QScrollArea()
        self.area_lista.setWidgetResizable(True)
        self.area_lista.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.conteudo_lista = QWidget()
        self.lista_layout = QVBoxLayout(self.conteudo_lista)
        self.lista_layout.setContentsMargins(0, 0, 6, 0)
        self.lista_layout.setSpacing(0)
        self.lista_layout.addStretch(1)
        self.area_lista.setWidget(self.conteudo_lista)
        self.cartao_agenda.corpo().addWidget(self.area_lista, 1)

        self.rodape_agenda = QFrame()
        self.rodape_agenda.setStyleSheet(
            f"QFrame {{ background: #F8FAFD; border: 1px solid {theme.cor('border2')};"
            f" border-radius: 12px; }}")
        rodape = QHBoxLayout(self.rodape_agenda)
        rodape.setContentsMargins(14, 8, 14, 8)
        icone_mais = QLabel()
        icone_mais.setPixmap(icons.pixmap("plus", theme.cor("primary"), 18))
        self.lb_rodape = QLabel("")
        self.lb_rodape.setStyleSheet(f"color: {theme.cor('sub')}; border: none; font-size: 12.5px;")
        encaixar = botao("Encaixar cliente", None)
        encaixar.setStyleSheet(
            "border: none; background: transparent; color: %s; font-weight: 700;" % theme.cor("primary"))
        encaixar.clicked.connect(self._encaixar)
        rodape.addWidget(icone_mais)
        rodape.addWidget(self.lb_rodape)
        rodape.addStretch(1)
        rodape.addWidget(encaixar)
        self.cartao_agenda.corpo().addWidget(self.rodape_agenda)
        corpo.addWidget(self.cartao_agenda, 3)

        coluna_direita = QVBoxLayout()
        coluna_direita.setSpacing(16)

        cartao_ocupacao = Card()
        cab_ocupacao = CabecalhoCard("Ocupação da semana", "Horários preenchidos por dia")
        self.chip_media = Chip("", theme.cor("green"), theme.cor("green_l"), False)
        cab_ocupacao.adicionar(self.chip_media)
        cartao_ocupacao.corpo().addWidget(cab_ocupacao)
        self.grafico_ocupacao = GraficoBarras(altura=170)
        cartao_ocupacao.corpo().addWidget(self.grafico_ocupacao)
        coluna_direita.addWidget(cartao_ocupacao)

        self.cartao_alertas = Card()
        self.cab_alertas = CabecalhoCard("Alertas inteligentes",
                                         "Gerados automaticamente pelo sistema")
        self.cartao_alertas.corpo().addWidget(self.cab_alertas)
        self.cartao_alertas.corpo().addWidget(Divisor())
        self.alertas_layout = QVBoxLayout()
        self.alertas_layout.setSpacing(2)
        self.cartao_alertas.corpo().addLayout(self.alertas_layout)
        self.cartao_alertas.corpo().addStretch(1)
        coluna_direita.addWidget(self.cartao_alertas, 1)

        corpo.addLayout(coluna_direita, 2)
        raiz.addLayout(corpo, 1)

    # ------------------------------------------------------------- dados
    def atualizar(self) -> None:
        self.hoje = date.today()
        resumo = agenda.resumo_dia(self.hoje, self.bd)
        self.subtitulo = utils_ui.data_extenso(self.hoje) + " · " + self._nome_empresa()

        self.kpi_total.atualizar(str(resumo["total"]),
                                 f"{resumo['concluidos']} concluído(s)", "flat")
        self.kpi_ocupacao.atualizar(f"{resumo['ocupacao']:.0f}%", f"{resumo['horas']}h ocupadas", "flat")
        self.kpi_receita.atualizar(utils_ui.moeda(resumo["previsto"]), "previsto para hoje", "flat")
        livres = len(agenda.horarios_livres_hoje(self.bd))
        self.kpi_livres.atualizar(str(livres), "encaixes possíveis", "flat")

        self.chip_data.setText(utils_ui.data_extenso(self.hoje))
        self._montar_lista()
        self._montar_ocupacao()
        self._montar_alertas()

        self.janela.superior.definir(self.titulo, self.subtitulo, self.acao_principal, self.icone_acao)

    def _nome_empresa(self) -> str:
        from app.db.repositories import ConfigRepo

        return ConfigRepo(self.bd).obter("empresa_nome", "Meu Estúdio")

    def _limpar(self, layout) -> None:
        limpar_layout(layout)

    def _montar_lista(self) -> None:
        limpar_layout(self.lista_layout, manter_final=True)

        agendamentos = self.agendamentos.listar_dia(self.hoje)
        if not agendamentos:
            self.lista_layout.insertWidget(0, EstadoVazio(
                "calendar", "Nenhum atendimento hoje",
                "Aproveite para confirmar os próximos dias ou cadastrar um novo agendamento."))
            self.lb_rodape.setText("Dia livre na agenda")
            return

        for i, agendamento in enumerate(agendamentos):
            linha = LinhaAgendamento(agendamento, self.janela)
            self.lista_layout.insertWidget(i * 2, linha)
            if i < len(agendamentos) - 1:
                separador = Divisor()
                self.lista_layout.insertWidget(i * 2 + 1, separador)

        livres = [s.strftime("%H:%M") for s in agenda.horarios_livres_hoje(self.bd)][:4]
        self.lb_rodape.setText(
            f"{len(agendamentos)} atendimento(s) · horários livres: {', '.join(livres) or 'nenhum'}")

    def _montar_ocupacao(self) -> None:
        segunda = self.hoje - timedelta(days=self.hoje.weekday())
        dados = agenda.ocupacao_semana(segunda, self.bd)
        rotulos = [(utils_ui.DIAS_CURTO[registro["dia"].weekday()], registro["ocupacao"])
                   for registro in dados]
        destaque = next((i for i, r in enumerate(dados) if r["dia"] == self.hoje), -1)
        self.grafico_ocupacao.definir(rotulos, destaque, theme.cor("primary"), "#BFD3F8",
                                      lambda v: f"{v:.0f}%")
        media = sum(r["ocupacao"] for r in dados) / max(1, len(dados))
        self.chip_media.setText(f"Média {media:.0f}%")

    def _montar_alertas(self) -> None:
        limpar_layout(self.alertas_layout)
        alertas = self._alertas_de_validade() + agenda.sugestoes_inteligentes(self.bd, limite=5)
        if not alertas:
            self.alertas_layout.addWidget(EstadoVazio(
                "sparkle", "Tudo em ordem", "Sem alertas para hoje."))
            return
        for alerta in alertas[:5]:
            self.alertas_layout.addWidget(CartaoAlerta(alerta))

    def _alertas_de_validade(self) -> list[dict[str, str]]:
        """Lotes vencidos e a vencer entram no topo dos alertas do dia."""
        from app.services import lotes as servico_lotes
        from app.services import pdv as regras_pdv

        dias = regras_pdv.configuracao(self.bd).validade_dias
        resumo = servico_lotes.resumo_validade(self.bd, dias)
        alertas: list[dict[str, str]] = []
        if resumo["vencidos"]:
            alertas.append({
                "icone": "alert", "tom": "red",
                "titulo": f"{resumo['vencidos']} lote(s) vencido(s) no estoque",
                "texto": f"{resumo['unidades_vencidas']:g} unidade(s) · "
                         f"{utils_ui.moeda(resumo['valor_vencido'])} de custo — "
                         f"dê baixa em Produtos e PDV",
            })
        if resumo["vencendo"]:
            alertas.append({
                "icone": "calendar", "tom": "amber",
                "titulo": f"{resumo['vencendo']} lote(s) vencendo em até {dias} dias",
                "texto": f"{resumo['unidades_vencendo']:g} unidade(s) para girar ou promover",
            })
        return alertas

    # ------------------------------------------------------------- ações
    def executar_acao_principal(self) -> None:
        dialogo = DialogoAgendamento(self.janela, dia=self.hoje)
        if dialogo.exec() == QDialog.Accepted:
            self.janela.atualizar_tudo()

    def _encaixar(self) -> None:
        for profissional in ProfissionalRepo(self.bd).listar():
            slot = agenda.proximo_encaixe(profissional.id, datetime.now(), 30, 1, self.bd)
            if slot and slot.date() == self.hoje:
                dialogo = DialogoAgendamento(self.janela, dia=self.hoje, hora=slot,
                                             profissional_id=profissional.id)
                if dialogo.exec() == QDialog.Accepted:
                    self.janela.atualizar_tudo()
                return
        dialogo = DialogoAgendamento(self.janela, dia=self.hoje)
        if dialogo.exec() == QDialog.Accepted:
            self.janela.atualizar_tudo()
