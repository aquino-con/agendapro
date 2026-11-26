# -*- coding: utf-8 -*-
"""Agenda: visões de dia, semana e mês com grade interativa."""
from __future__ import annotations

import calendar
from datetime import date, datetime, time, timedelta
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton,
    QStackedWidget, QVBoxLayout, QWidget,
)

from app import utils
from app.db.repositories import AgendamentoRepo, BloqueioRepo, HorarioRepo, ProfissionalRepo
from app.domain import agenda as regras
from app.domain.models import para_dt
from app.ui import icons, theme
from app.ui.dialogs import DialogoAgendamento, DialogoBloqueio
from app.ui.pagina import Pagina
from app.ui.widgets import (
    Avatar, Card, CabecalhoCard, Chip, ChipStatus, Divisor, Segmentado, botao, limpar_layout,
)

HORA_INI, HORA_FIM = 8, 19
ALTURA_HORA = 56
ALTURA_CABECALHO = 52
LARGURA_HORAS = 66
DIAS_CURTOS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]


# =====================================================================  grade semanal
class GradeSemana(QWidget):
    """Grade de horários — blocos coloridos, linha do agora e clique para agir."""

    abriu = Signal(int)             # duplo clique em um agendamento
    selecionou = Signal(int)        # clique simples
    livre = Signal(object)          # clique em horário vazio

    def __init__(self, pai: QWidget | None = None):
        super().__init__(pai)
        self.inicio = date.today() - timedelta(days=date.today().weekday())
        self.dias = 6
        self.agendamentos: list = []
        self.bloqueios: list = []
        self._areas: dict[int, QRectF] = {}
        self._selecionado: int | None = None
        self.setMouseTracking(True)
        self.setMinimumHeight(ALTURA_CABECALHO + (HORA_FIM - HORA_INI) * ALTURA_HORA + 8)
        self.setSizePolicy(self.sizePolicy().horizontalPolicy(), self.sizePolicy().verticalPolicy())

    # ------------------------------------------------------------- dados
    def definir(self, inicio: date, dias: int, agendamentos: list, bloqueios: list,
                selecionado: int | None = None) -> None:
        self.inicio = inicio
        self.dias = dias
        self.agendamentos = agendamentos
        self.bloqueios = bloqueios
        self._selecionado = selecionado
        self.update()

    def _coluna(self) -> float:
        return (self.width() - LARGURA_HORAS) / float(self.dias)

    def _y(self, momento: datetime) -> float:
        minutos = (momento.hour * 60 + momento.minute) - HORA_INI * 60
        return ALTURA_CABECALHO + (minutos / 60.0) * ALTURA_HORA

    def _dia_indice(self, momento: datetime) -> int:
        return (momento.date() - self.inicio).days

    # ------------------------------------------------------------- pintura
    def paintEvent(self, evento) -> None:  # noqa: N802
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        largura = self.width()
        coluna = self._coluna()
        fim_y = ALTURA_CABECALHO + (HORA_FIM - HORA_INI) * ALTURA_HORA

        # cabeçalho
        pintor.fillRect(QRectF(0, 0, largura, ALTURA_CABECALHO), QColor("#FBFCFE"))
        pintor.setPen(QPen(QColor(theme.cor("border")), 1))
        pintor.drawLine(QPointF(0, ALTURA_CABECALHO), QPointF(largura, ALTURA_CABECALHO))
        hoje = date.today()
        for i in range(self.dias):
            dia = self.inicio + timedelta(days=i)
            x = LARGURA_HORAS + coluna * i
            centro = QRectF(x, 6, coluna, ALTURA_CABECALHO - 12)
            if dia == hoje:
                pilula = QPainterPath()
                pilula.addRoundedRect(QRectF(x + coluna / 2 - 44, 9, 88, 34), 9, 9)
                pintor.fillPath(pilula, QBrush(QColor(theme.cor("primary_l"))))
            pintor.setPen(QColor(theme.cor("primary") if dia == hoje else theme.cor("muted")))
            pintor.setFont(self._fonte(8, dia == hoje))
            pintor.drawText(QRectF(centro.x(), 14, coluna, 16), Qt.AlignCenter,
                            DIAS_CURTOS[dia.weekday()])
            pintor.setPen(QColor(theme.cor("primary") if dia == hoje else theme.cor("sub")))
            pintor.setFont(self._fonte(10, True))
            pintor.drawText(QRectF(centro.x(), 28, coluna, 18), Qt.AlignCenter, str(dia.day))
            if i:
                pintor.setPen(QPen(QColor(theme.cor("border2")), 1))
                pintor.drawLine(QPointF(x, 4), QPointF(x, fim_y))

        # faixas de horário
        for hora in range(HORA_INI, HORA_FIM + 1):
            y = ALTURA_CABECALHO + (hora - HORA_INI) * ALTURA_HORA
            pintor.setPen(QPen(QColor(theme.cor("border2")), 1))
            pintor.drawLine(QPointF(8, y), QPointF(largura - 8, y))
            if hora < HORA_FIM:
                pintor.setPen(QColor(theme.cor("muted")))
                pintor.setFont(self._fonte(8, True))
                pintor.drawText(QRectF(16, y + 6, 52, 16), Qt.AlignLeft, f"{hora:02d}:00")
                pintor.setPen(QColor("#BFCAD8"))
                pintor.setFont(self._fonte(7.5))
                pintor.drawText(QRectF(16, y + 22, 52, 14), Qt.AlignLeft, f"{hora:02d}:30")

        # fora do expediente e intervalo
        for i in range(self.dias):
            dia = self.inicio + timedelta(days=i)
            regra = regras.horario_do_dia(dia, self.bd_ref) if getattr(self, "bd_ref", None) else None
            x = LARGURA_HORAS + coluna * i
            if regra is None or not regra["ativo"]:
                pintor.fillRect(QRectF(x + 2, ALTURA_CABECALHO + 1, coluna - 4,
                                       fim_y - ALTURA_CABECALHO - 2), QColor("#F4F6FA"))
                continue
            abre = self._hora(regra["abre"])
            fecha = self._hora(regra["fecha"])
            if abre and abre.hour > HORA_INI:
                pintor.fillRect(QRectF(x + 2, ALTURA_CABECALHO + 1, coluna - 4,
                                       (abre.hour - HORA_INI) * ALTURA_HORA), QColor("#F4F6FA"))
            if fecha and fecha.hour < HORA_FIM:
                topo = ALTURA_CABECALHO + (fecha.hour - HORA_INI) * ALTURA_HORA
                pintor.fillRect(QRectF(x + 2, topo, coluna - 4, fim_y - topo), QColor("#F4F6FA"))
            int_i, int_f = self._hora(regra["intervalo_i"]), self._hora(regra["intervalo_f"])
            if int_i and int_f:
                topo = self._y(datetime.combine(dia, int_i))
                altura = self._y(datetime.combine(dia, int_f)) - topo
                pintor.fillRect(QRectF(x + 2, topo, coluna - 4, altura), QColor("#F4F6FA"))

        # bloqueios
        for bloqueio in self.bloqueios:
            ini, fim = para_dt(bloqueio["inicio"]), para_dt(bloqueio["fim"])
            if not ini or not fim:
                continue
            indice = self._dia_indice(ini)
            if not (0 <= indice < self.dias):
                continue
            x = LARGURA_HORAS + coluna * indice
            topo, base = self._y(ini), self._y(fim)
            pintor.fillRect(QRectF(x + 4, topo, coluna - 8, max(6.0, base - topo)),
                            QColor("#E7ECF3"))
            pintor.setPen(QColor("#9AA8B8"))
            pintor.setFont(self._fonte(7.5, True))
            pintor.drawText(QRectF(x + 12, topo + 4, coluna - 24, 16), Qt.AlignLeft,
                            bloqueio["motivo"] or "Bloqueio")

        # agendamentos
        self._areas = {}
        for agendamento in self.agendamentos:
            ini, fim = agendamento.inicio_dt, agendamento.fim_dt
            if not ini or not fim:
                continue
            indice = self._dia_indice(ini)
            if not (0 <= indice < self.dias):
                continue
            x = LARGURA_HORAS + coluna * indice + 5
            topo = self._y(ini) + 2
            altura = max(26.0, self._y(fim) - self._y(ini) - 5)
            area = QRectF(x, topo, coluna - 10, altura)
            self._areas[int(agendamento.id)] = area
            cor = agendamento.servico_cor or agendamento.profissional_cor or theme.cor("primary")
            fundo = utils.fundo_suave(cor, 0.86)
            if agendamento.status in ("cancelado", "faltou"):
                fundo, cor = "#F1F4F8", "#9AA8B8"
            caminho = QPainterPath()
            caminho.addRoundedRect(area, 8, 8)
            pintor.fillPath(caminho, QBrush(QColor(fundo)))
            if int(agendamento.id) == self._selecionado:
                pintor.setPen(QPen(QColor(theme.cor("primary")), 2))
                pintor.setBrush(Qt.NoBrush)
                pintor.drawPath(caminho)
            barra = QPainterPath()
            barra.addRoundedRect(QRectF(area.x(), area.y(), 4, area.height()), 2, 2)
            pintor.fillPath(barra, QBrush(QColor(cor)))

            pintor.setPen(QColor(theme.cor("text")))
            pintor.setFont(self._fonte(8.5, True))
            pintor.drawText(QRectF(area.x() + 12, area.y() + 4, area.width() - 16, 16),
                            Qt.AlignLeft | Qt.AlignVCenter,
                            self._elidir(pintor, agendamento.servico_nome or "Atendimento",
                                         area.width() - 18))
            if altura > 40:
                pintor.setPen(QColor(theme.cor("sub")))
                pintor.setFont(self._fonte(8))
                pintor.drawText(QRectF(area.x() + 12, area.y() + 20, area.width() - 16, 15),
                                Qt.AlignLeft | Qt.AlignVCenter,
                                self._elidir(pintor, agendamento.cliente_nome, area.width() - 18))
            if altura > 60:
                pintor.setPen(QColor(cor))
                pintor.setFont(self._fonte(7.5, True))
                pintor.drawText(QRectF(area.x() + 12, area.y() + 36, area.width() - 16, 14),
                                Qt.AlignLeft | Qt.AlignVCenter,
                                f"{ini:%H:%M}–{fim:%H:%M} · {utils.duracao(agendamento.duracao_min)}")

        # linha do agora
        agora = datetime.now()
        if self.inicio <= agora.date() <= self.inicio + timedelta(days=self.dias - 1):
            indice = (agora.date() - self.inicio).days
            y = self._y(agora)
            if ALTURA_CABECALHO < y < fim_y:
                x = LARGURA_HORAS + coluna * indice
                pintor.setPen(QPen(QColor(theme.cor("red")), 2))
                pintor.drawLine(QPointF(x + 2, y), QPointF(x + coluna - 2, y))
                pintor.setBrush(QBrush(QColor(theme.cor("red"))))
                pintor.setPen(Qt.NoPen)
                pintor.drawEllipse(QPointF(x + 5, y), 4.5, 4.5)
        pintor.end()

    @staticmethod
    def _fonte(tamanho: float, negrito: bool = False) -> QFont:
        fonte = QFont("Segoe UI")
        fonte.setPointSizeF(tamanho)
        fonte.setBold(negrito)
        return fonte

    @staticmethod
    def _hora(texto) -> time | None:
        if not texto:
            return None
        try:
            h, m = str(texto).split(":")[:2]
            return time(int(h), int(m))
        except ValueError:
            return None

    @staticmethod
    def _elidir(pintor: QPainter, texto: str, largura: float) -> str:
        metricas = pintor.fontMetrics()
        return metricas.elidedText(texto, Qt.ElideRight, int(max(20, largura)))

    # ------------------------------------------------------------- interação
    def _no_horario(self, pos) -> tuple[int, datetime] | None:
        coluna = self._coluna()
        if pos.x() < LARGURA_HORAS or pos.y() < ALTURA_CABECALHO:
            return None
        indice = int((pos.x() - LARGURA_HORAS) // coluna)
        if not (0 <= indice < self.dias):
            return None
        minutos = (pos.y() - ALTURA_CABECALHO) / ALTURA_HORA * 60 + HORA_INI * 60
        minutos = max(0, min(23 * 60 + 59, int(minutos // 15 * 15)))
        dia = self.inicio + timedelta(days=indice)
        return indice, datetime.combine(dia, time(minutos // 60, minutos % 60))

    def mousePressEvent(self, evento) -> None:  # noqa: N802
        pos = evento.position()
        for identificador, area in self._areas.items():
            if area.contains(pos):
                self._selecionado = identificador
                self.update()
                self.selecionou.emit(identificador)
                return
        alvo = self._no_horario(pos)
        if alvo:
            self._selecionado = None
            self.update()
            self.livre.emit(alvo[1])

    def mouseDoubleClickEvent(self, evento) -> None:  # noqa: N802
        pos = evento.position()
        for identificador, area in self._areas.items():
            if area.contains(pos):
                self.abriu.emit(identificador)
                return

    def definir_selecionado(self, identificador: int | None) -> None:
        self._selecionado = identificador
        self.update()


# =====================================================================  grade mensal
class GradeMes(QWidget):
    """Resumo do mês: quantidade de atendimentos e receita por dia."""

    escolheu_dia = Signal(object)

    def __init__(self, pai: QWidget | None = None):
        super().__init__(pai)
        self.ano = date.today().year
        self.mes = date.today().month
        self.resumo: dict[str, tuple[int, float]] = {}
        self.setMinimumHeight(560)

    def definir(self, ano: int, mes: int, resumo: dict[str, tuple[int, float]]) -> None:
        self.ano, self.mes, self.resumo = ano, mes, resumo
        self.update()

    def _celulas(self) -> list[list[date | None]]:
        primeiro = date(self.ano, self.mes, 1)
        semanas: list[list[date | None]] = []
        semana: list[date | None] = [None] * primeiro.weekday()
        for dia in range(1, calendar.monthrange(self.ano, self.mes)[1] + 1):
            semana.append(date(self.ano, self.mes, dia))
            if len(semana) == 7:
                semanas.append(semana)
                semana = []
        if semana:
            semana += [None] * (7 - len(semana))
            semanas.append(semana)
        return semanas

    def paintEvent(self, evento) -> None:  # noqa: N802
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        semanas = self._celulas()
        largura = self.width() / 7.0
        altura = (self.height() - 34) / max(1, len(semanas))
        hoje = date.today()

        pintor.setFont(GradeSemana._fonte(8.5, True))
        for i, nome in enumerate(DIAS_CURTOS):
            pintor.setPen(QColor(theme.cor("muted")))
            pintor.drawText(QRectF(i * largura, 4, largura, 22), Qt.AlignCenter, nome)

        for linha, semana in enumerate(semanas):
            for coluna, dia in enumerate(semana):
                area = QRectF(coluna * largura + 4, 30 + linha * altura + 4,
                              largura - 8, altura - 8)
                if dia is None:
                    continue
                quantidade, receita = self.resumo.get(dia.isoformat(), (0, 0.0))
                caminho = QPainterPath()
                caminho.addRoundedRect(area, 10, 10)
                if dia == hoje:
                    fundo = QColor(theme.cor("primary_l"))
                elif quantidade:
                    fundo = QColor("#F7FAFF")
                else:
                    fundo = QColor("#FBFCFE")
                pintor.fillPath(caminho, QBrush(fundo))
                pintor.setPen(QPen(QColor(theme.cor("border2")), 1))
                pintor.setBrush(Qt.NoBrush)
                pintor.drawPath(caminho)

                pintor.setPen(QColor(theme.cor("primary") if dia == hoje else theme.cor("text")))
                pintor.setFont(GradeSemana._fonte(10, True))
                pintor.drawText(QRectF(area.x() + 10, area.y() + 8, 30, 18), Qt.AlignLeft, str(dia.day))
                if quantidade:
                    pintor.setPen(QColor(theme.cor("primary")))
                    pintor.setFont(GradeSemana._fonte(8, True))
                    pintor.drawText(QRectF(area.x(), area.y() + 10, area.width() - 10, 16),
                                    Qt.AlignRight, f"{quantidade} atend.")
                    pintor.setPen(QColor(theme.cor("sub")))
                    pintor.setFont(GradeSemana._fonte(8))
                    pintor.drawText(QRectF(area.x() + 10, area.y() + 28, area.width() - 20, 16),
                                    Qt.AlignLeft, utils.moeda(receita))
                    ocupacao = min(1.0, quantidade / 12.0)
                    trilha = QRectF(area.x() + 10, area.bottom() - 12, area.width() - 20, 5)
                    caminho2 = QPainterPath()
                    caminho2.addRoundedRect(trilha, 2.5, 2.5)
                    pintor.fillPath(caminho2, QBrush(QColor("#E7ECF3")))
                    preenchido = QPainterPath()
                    preenchido.addRoundedRect(
                        QRectF(trilha.x(), trilha.y(), max(3.0, trilha.width() * ocupacao), 5), 2.5, 2.5)
                    pintor.fillPath(preenchido, QBrush(QColor(theme.cor("primary"))))
        pintor.end()

    def mousePressEvent(self, evento) -> None:  # noqa: N802
        semanas = self._celulas()
        largura = self.width() / 7.0
        altura = (self.height() - 34) / max(1, len(semanas))
        coluna = int(evento.position().x() // largura)
        linha = int((evento.position().y() - 30) // altura)
        if 0 <= linha < len(semanas) and 0 <= coluna < 7:
            dia = semanas[linha][coluna]
            if dia:
                self.escolheu_dia.emit(dia)


# =====================================================================  página
class PaginaAgenda(Pagina):
    titulo = "Agenda"
    subtitulo = ""
    acao_principal = "Novo agendamento"
    icone_acao = "plus"

    def __init__(self, janela, pai: QWidget | None = None):
        super().__init__(janela, pai)
        self.repo = AgendamentoRepo(self.bd)
        self.repo_bloqueios = BloqueioRepo(self.bd)
        self.hoje = date.today()
        self.referencia = self.hoje
        self.visao = "Semana"
        self.selecionado: int | None = None
        self._periodo = (self.hoje - timedelta(days=self.hoje.weekday()),
                         self.hoje - timedelta(days=self.hoje.weekday()) + timedelta(days=5))

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(24, 20, 24, 20)
        raiz.setSpacing(14)

        # ---------------------------------------------------------- barra de ferramentas
        barra = QHBoxLayout()
        barra.setSpacing(8)
        self.botao_anterior = botao("", "chevron-left")
        self.botao_anterior.setFixedWidth(42)
        self.botao_anterior.clicked.connect(lambda: self._navegar(-1))
        self.botao_proximo = botao("", "chevron-right")
        self.botao_proximo.setFixedWidth(42)
        self.botao_proximo.clicked.connect(lambda: self._navegar(1))
        self.botao_hoje = botao("Hoje")
        self.botao_hoje.clicked.connect(self._ir_para_hoje)
        self.lb_periodo = QLabel("")
        self.lb_periodo.setStyleSheet("font-weight: 700; font-size: 13.5px;")
        barra.addWidget(self.botao_anterior)
        barra.addWidget(self.botao_proximo)
        barra.addWidget(self.botao_hoje)
        barra.addSpacing(6)
        barra.addWidget(self.lb_periodo)
        barra.addStretch(1)

        self.combo_prof = QComboBox()
        self.combo_prof.setMinimumWidth(190)
        self.combo_prof.currentIndexChanged.connect(lambda _: self.atualizar())
        barra.addWidget(self.combo_prof)

        self.segmentado = Segmentado(["Dia", "Semana", "Mês"], "Semana")
        self.segmentado.mudou.connect(self._mudar_visao)
        barra.addWidget(self.segmentado)

        self.botao_bloquear = botao("", "clock")
        self.botao_bloquear.setFixedWidth(42)
        self.botao_bloquear.setToolTip("Bloquear horário na agenda")
        self.botao_bloquear.clicked.connect(self._bloquear)
        barra.addWidget(self.botao_bloquear)

        self.botao_imprimir = botao("", "printer")
        self.botao_imprimir.setFixedWidth(42)
        self.botao_imprimir.setToolTip("Imprimir a agenda do dia (ou da semana) e salvar em PDF")
        self.botao_imprimir.clicked.connect(self._imprimir_agenda)
        barra.addWidget(self.botao_imprimir)
        raiz.addLayout(barra)

        # ---------------------------------------------------------- corpo
        corpo = QHBoxLayout()
        corpo.setSpacing(16)

        self.cartao_grade = Card()
        self.cartao_grade.corpo().setContentsMargins(10, 10, 10, 10)
        self.pilha = QStackedWidget()
        self.grade = GradeSemana()
        self.grade.bd_ref = self.bd
        self.grade.selecionou.connect(self._selecionar)
        self.grade.abriu.connect(self._editar)
        self.grade.livre.connect(self._novo_no_horario)
        self.mes = GradeMes()
        self.mes.escolheu_dia.connect(self._abrir_dia)
        self.pilha.addWidget(self.grade)
        self.pilha.addWidget(self.mes)
        self.cartao_grade.corpo().addWidget(self.pilha)
        corpo.addWidget(self.cartao_grade, 1)

        self.painel = Card()
        self.painel.setFixedWidth(330)
        self.painel.corpo().setSpacing(10)
        self.painel_visivel = False
        self.painel.setVisible(False)
        corpo.addWidget(self.painel)
        raiz.addLayout(corpo, 1)

        self._sincronizar_profissionais()

    # ------------------------------------------------------------- auxiliares
    def _sincronizar_profissionais(self) -> None:
        atual = self.combo_prof.currentData() if self.combo_prof.count() else None
        self.combo_prof.blockSignals(True)
        self.combo_prof.clear()
        self.combo_prof.addItem("Todos os profissionais", None)
        for profissional in ProfissionalRepo(self.bd).listar():
            self.combo_prof.addItem(profissional.nome, profissional.id)
        if atual:
            indice = self.combo_prof.findData(atual)
            if indice >= 0:
                self.combo_prof.setCurrentIndex(indice)
        self.combo_prof.blockSignals(False)

    def _mudar_visao(self, visao: str) -> None:
        self.visao = visao
        self.pilha.setCurrentWidget(self.mes if visao == "Mês" else self.grade)
        self.atualizar()

    def _ir_para_hoje(self) -> None:
        self.referencia = date.today()
        self.atualizar()

    def _navegar(self, passo: int) -> None:
        if self.visao == "Dia":
            self.referencia += timedelta(days=passo)
        elif self.visao == "Semana":
            self.referencia += timedelta(days=7 * passo)
        else:
            mes = self.referencia.month + passo
            ano = self.referencia.year + (mes - 1) // 12
            mes = (mes - 1) % 12 + 1
            self.referencia = date(ano, mes, min(self.referencia.day, 28))
        self.atualizar()

    def _abrir_dia(self, dia: date) -> None:
        self.referencia = dia
        self.segmentado.definir("Dia")
        self._mudar_visao("Dia")

    # ------------------------------------------------------------- atualização
    def atualizar(self) -> None:
        self._sincronizar_profissionais()
        profissional_id = self.combo_prof.currentData()
        profissional_id = int(profissional_id) if profissional_id else None

        if self.visao == "Dia":
            inicio = self.referencia
            dias = 1
            self._periodo = (inicio, inicio)
            self.lb_periodo.setText(utils.data_extenso(inicio))
        elif self.visao == "Semana":
            inicio = self.referencia - timedelta(days=self.referencia.weekday())
            dias = 6
            self._periodo = (inicio, inicio + timedelta(days=5))
            self.lb_periodo.setText("Semana de " + utils.periodo_br(*self._periodo))
        else:
            inicio = self.referencia.replace(day=1)
            dias = 0
            self._periodo = (inicio, date(inicio.year, inicio.month,
                                          calendar.monthrange(inicio.year, inicio.month)[1]))
            self.lb_periodo.setText(
                f"{utils.MESES[inicio.month - 1].capitalize()} de {inicio.year}")

        self.subtitulo = self.lb_periodo.text()
        self.janela.superior.definir(self.titulo, self.subtitulo, self.acao_principal, self.icone_acao)

        if self.visao == "Mês":
            self._atualizar_mes()
            return

        agendamentos = self.repo.listar_periodo(self._periodo[0], self._periodo[1], profissional_id)
        bloqueios = [dict(linha) for linha in self.bd.consultar(
            "SELECT * FROM bloqueios WHERE date(inicio) <= ? AND date(fim) >= ? "
            "AND (profissional_id IS NULL OR ? IS NULL OR profissional_id = ?)",
            (self._periodo[1].isoformat(), self._periodo[0].isoformat(),
             profissional_id, profissional_id))]
        self.grade.bd_ref = self.bd
        self.grade.definir(inicio, dias, agendamentos, bloqueios, self.selecionado)
        if self.selecionado:
            self._selecionar(self.selecionado)
        else:
            self.painel.setVisible(False)
            self.painel_visivel = False

    def _atualizar_mes(self) -> None:
        inicio, fim = self._periodo
        linhas = self.bd.consultar(
            """SELECT date(inicio) AS dia, COUNT(*) AS quantidade,
                      COALESCE(SUM(valor - desconto),0) AS receita
                 FROM agendamentos
                WHERE date(inicio) BETWEEN ? AND ? AND status <> 'cancelado'
                GROUP BY date(inicio)""", (inicio.isoformat(), fim.isoformat()))
        resumo = {linha["dia"]: (int(linha["quantidade"]), float(linha["receita"]))
                  for linha in linhas}
        self.mes.definir(inicio.year, inicio.month, resumo)

    # ------------------------------------------------------------- painel lateral
    def _selecionar(self, agendamento_id: int) -> None:
        agendamento = self.repo.obter(agendamento_id)
        if agendamento is None:
            return
        self.selecionado = agendamento_id
        self.grade.definir_selecionado(agendamento_id)
        self._montar_painel(agendamento)
        self.painel.setVisible(True)
        self.painel_visivel = True

    def _limpar_painel(self) -> None:
        limpar_layout(self.painel.corpo())

    def _limpar_layout(self, layout) -> None:
        limpar_layout(layout)

    def _montar_painel(self, agendamento) -> None:
        self._limpar_painel()
        coluna = self.painel.corpo()
        desempenho = CabecalhoCard("Detalhes do agendamento", utils.data_extenso(agendamento.inicio))
        fechar = QPushButton()
        fechar.setIcon(icons.icone("x", theme.cor("muted"), 16))
        fechar.setFixedSize(28, 28)
        fechar.setStyleSheet("border: none; background: transparent;")
        fechar.clicked.connect(self._fechar_painel)
        desempenho.adicionar(fechar)
        coluna.addWidget(desempenho)
        coluna.addWidget(Divisor())

        topo = QHBoxLayout()
        cor = agendamento.servico_cor or agendamento.profissional_cor or theme.cor("primary")
        topo.addWidget(Avatar(agendamento.iniciais, cor, utils.fundo_suave(cor), 44))
        dados = QVBoxLayout()
        dados.setSpacing(1)
        nome = QLabel(agendamento.cliente_nome)
        nome.setStyleSheet("font-size: 15px; font-weight: 700;")
        telefone = QLabel(utils.telefone_formatado(agendamento.cliente_telefone or ""))
        telefone.setObjectName("SubTitulo")
        dados.addWidget(nome)
        dados.addWidget(telefone)
        topo.addLayout(dados, 1)
        coluna.addLayout(topo)
        coluna.addWidget(ChipStatus(agendamento.status))

        for rotulo_txt, valor in (
            ("Serviço", agendamento.servico_nome or "Atendimento"),
            ("Profissional", agendamento.profissional_nome),
            ("Início", f"{utils.hora_br(agendamento.inicio)} · {utils.data_br(agendamento.inicio)}"),
            ("Duração", utils.duracao(agendamento.duracao_min)),
            ("Valor", utils.moeda(agendamento.valor_liquido)),
        ):
            linha = QHBoxLayout()
            linha.addWidget(self._rotulo(rotulo_txt))
            linha.addStretch(1)
            conteudo = QLabel(valor)
            conteudo.setStyleSheet("font-weight: 600;")
            conteudo.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            linha.addWidget(conteudo)
            coluna.addLayout(linha)

        if agendamento.observacoes:
            coluna.addWidget(Divisor())
            coluna.addWidget(self._rotulo("Observações"))
            obs = QLabel(agendamento.observacoes)
            obs.setWordWrap(True)
            obs.setStyleSheet(f"color: {theme.cor('sub')};")
            coluna.addWidget(obs)

        coluna.addWidget(Divisor())
        coluna.addWidget(self._rotulo("Ações rápidas"))
        grade = QVBoxLayout()
        grade.setSpacing(8)
        acoes = [
            ("Confirmar presença", "check", lambda: self._mudar_status(agendamento.id, "confirmado")),
            ("Iniciar atendimento", "clock", lambda: self._mudar_status(agendamento.id, "em_atendimento")),
            ("Concluir e receber", "money", lambda: self._concluir(agendamento)),
            ("Enviar WhatsApp", "chat", lambda: self._whatsapp(agendamento)),
            ("Vender produtos", "cart", lambda: self._vender_produtos(agendamento)),
            ("Imprimir recibo", "printer", lambda: self._imprimir_recibo(agendamento.id)),
            ("Salvar recibo em PDF", "download", lambda: self._salvar_recibo_pdf(agendamento.id)),
            ("Editar agendamento", "edit", lambda: self._editar(agendamento.id)),
            ("Cancelar agendamento", "x", lambda: self._mudar_status(agendamento.id, "cancelado")),
        ]
        for texto, icone, funcao in acoes:
            botao_acao = botao(texto, icone, "Perigo" if texto.startswith("Cancelar") else None)
            botao_acao.clicked.connect(funcao)
            grade.addWidget(botao_acao)
        coluna.addLayout(grade)
        coluna.addStretch(1)

    @staticmethod
    def _rotulo(texto: str) -> QLabel:
        lb = QLabel(texto)
        lb.setObjectName("Rotulo")
        return lb

    def _fechar_painel(self) -> None:
        self.selecionado = None
        self.painel.setVisible(False)
        self.grade.definir_selecionado(None)

    # ------------------------------------------------------------- ações
    def _mudar_status(self, agendamento_id: int, status: str) -> None:
        ok, mensagem = regras.alterar_status(agendamento_id, status, self.bd)
        if not ok:
            from PySide6.QtWidgets import QMessageBox

            QMessageBox.warning(self, "Não foi possível alterar", mensagem)
            return
        if status == "cancelado":
            self.selecionado = None
            self.painel.setVisible(False)
        self.atualizar()

    def _concluir(self, agendamento) -> None:
        """Fechamento unificado: serviço + produtos + pagamento dividido."""
        from app.ui.pdv import DialogoFechamento

        try:
            dialogo = DialogoFechamento(self.janela, int(agendamento.id))
        except ValueError as erro:
            QMessageBox.warning(self, "Atendimento indisponível", str(erro))
            return
        if dialogo.exec() == QDialog.Accepted:
            self.janela.atualizar_tudo()
            self._selecionar(agendamento.id)
            if dialogo.resultado:
                self.janela.barra_status.showMessage(
                    f"Atendimento concluído · total {utils.moeda(dialogo.resultado['total'])}"
                    + (f" · troco {utils.moeda(dialogo.resultado['troco'])}"
                       if dialogo.resultado["troco"] else ""), 8000)
            dialogo.perguntar_impressao()
        else:
            self.atualizar()

    def _whatsapp(self, agendamento) -> None:
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        from app.services.integracoes import WhatsApp

        inicio = agendamento.inicio_dt or datetime.now()
        mensagem = WhatsApp.modelo_confirmacao(
            agendamento.cliente_nome, agendamento.servico_nome or "atendimento",
            inicio, agendamento.profissional_nome)
        QDesktopServices.openUrl(QUrl(WhatsApp.link(agendamento.cliente_telefone or "", mensagem)))

    def _editar(self, agendamento_id: int) -> None:
        dialogo = DialogoAgendamento(self.janela, agendamento_id=agendamento_id)
        if dialogo.exec() == QDialog.Accepted:
            self.janela.atualizar_tudo()
            self._selecionar(agendamento_id)

    def _novo_no_horario(self, momento: datetime) -> None:
        dialogo = DialogoAgendamento(
            self.janela, dia=momento.date(), hora=momento,
            profissional_id=self.combo_prof.currentData())
        if dialogo.exec() == QDialog.Accepted:
            self.janela.atualizar_tudo()

    def _bloquear(self) -> None:
        dialogo = DialogoBloqueio(self.janela, self.referencia)
        if dialogo.exec() == QDialog.Accepted:
            self.atualizar()

    # ------------------------------------------------------------- PDV e impressão
    def _vender_produtos(self, agendamento) -> None:
        from app.db.repositories import ProdutoRepo
        from app.ui.pdv import DialogoVenda

        if not ProdutoRepo(self.bd).listar():
            QMessageBox.information(self, "Nenhum produto cadastrado",
                                    "Cadastre produtos em 'Produtos e PDV' para vender no atendimento.")
            return
        dialogo = DialogoVenda(self.janela, self.repo.obter(agendamento.id))
        if dialogo.exec() == QDialog.Accepted:
            self.janela.atualizar_tudo()
            self._selecionar(agendamento.id)
            self.janela.barra_status.showMessage(
                f"Venda #{dialogo.venda_id} registrada no atendimento.", 6000)

    def _imprimir_recibo(self, agendamento_id: int) -> None:
        from app.services import impressao

        try:
            html, agendamento = impressao.recibo_do_agendamento(self.bd, int(agendamento_id))
            if impressao.imprimir(self.janela, html, f"Recibo — {agendamento.cliente_nome}"):
                self.janela.barra_status.showMessage("Recibo enviado para a impressora.", 6000)
        except Exception as erro:  # noqa: BLE001 - impressão nunca deve derrubar o sistema
            QMessageBox.warning(
                self, "Não foi possível imprimir",
                f"{erro}\n\nUse 'Salvar recibo em PDF' e imprima o arquivo pelo leitor de PDF.")

    def _salvar_recibo_pdf(self, agendamento_id: int) -> None:
        from app.services import impressao

        try:
            html, agendamento = impressao.recibo_do_agendamento(self.bd, int(agendamento_id))
        except ValueError as erro:
            QMessageBox.warning(self, "Recibo indisponível", str(erro))
            return
        sugestao = (f"recibo_{agendamento.cliente_nome.split()[0].lower()}_"
                    f"{agendamento.id}.pdf")
        caminho, _ = QFileDialog.getSaveFileName(
            self, "Salvar recibo em PDF", str(Path.home() / sugestao), "PDF (*.pdf)")
        if not caminho:
            return
        impressao.salvar_pdf(html, caminho)
        self.janela.barra_status.showMessage(f"Recibo salvo em {caminho}", 8000)

    def _imprimir_agenda(self) -> None:
        from app.services import impressao

        profissional_id = self.combo_prof.currentData()
        agendamentos = self.repo.listar_periodo(
            self._periodo[0], self._periodo[1], int(profissional_id) if profissional_id else None)
        titulo = (utils.data_extenso(self.referencia) if self.visao == "Dia"
                  else ("Semana de " + utils.periodo_br(*self._periodo) if self.visao == "Semana"
                        else f"{utils.MESES[self._periodo[0].month - 1].capitalize()} de "
                             f"{self._periodo[0].year}"))
        html = impressao.agenda_dia_html(agendamentos, self._periodo[0],
                                         impressao.empresas_dados(self.bd), titulo)
        try:
            if impressao.imprimir(self.janela, html, "Agenda"):
                self.janela.barra_status.showMessage("Agenda enviada para a impressora.", 6000)
        except Exception as erro:  # noqa: BLE001
            QMessageBox.warning(
                self, "Não foi possível imprimir",
                f"{erro}\n\nUse 'Exportar CSV' ou salve em PDF pelo navegador.")

    def executar_acao_principal(self) -> None:
        dialogo = DialogoAgendamento(self.janela, dia=self.referencia)
        if dialogo.exec() == QDialog.Accepted:
            self.janela.atualizar_tudo()
