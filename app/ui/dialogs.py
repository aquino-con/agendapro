# -*- coding: utf-8 -*-
"""Diálogos de cadastro e edição do AgendaPro."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

from PySide6.QtCore import QDate, QSize, Qt, QTime, Signal
from PySide6.QtGui import QColor, QDoubleValidator
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QCompleter, QDateEdit, QDialog, QDoubleSpinBox, QFormLayout,
    QFrame, QGridLayout, QHeaderView, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
    QMessageBox, QPlainTextEdit, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem,
    QTimeEdit, QVBoxLayout, QWidget,
)

from app import config, utils
from app.db.repositories import (
    AgendamentoRepo, BloqueioRepo, ClienteRepo, EstoqueRepo, FinanceiroRepo,
    HorarioRepo, ProdutoRepo, ProfissionalRepo, ServicoRepo, VendaRepo,
)
from app.domain import agenda
from app.domain.models import (
    Agendamento, Bloqueio, Cliente, Despesa, Pagamento, Produto, Profissional, Servico,
    Venda, VendaItem, dt_iso, para_dt,
)
from app.ui import icons, theme
from app.ui.widgets import Card, CabecalhoCard, Chip, Divisor, botao, botao_primario, rotulo

ESTILO_DIALOGO = f"""
QDialog {{ background: {theme.cor('bg')}; }}
QLabel {{ font-size: 13px; }}
"""


class DialogoBase(QDialog):
    def __init__(self, janela, titulo: str, largura: int = 760, altura: int = 620):
        super().__init__(janela)
        self.janela = janela
        self.bd = janela.bd if janela else None
        self.salvo = False
        self.setWindowTitle(titulo)
        self.setStyleSheet(ESTILO_DIALOGO)
        self.setMinimumSize(largura, altura)
        self.raiz = QVBoxLayout(self)
        self.raiz.setContentsMargins(20, 18, 20, 18)
        self.raiz.setSpacing(14)

        cabecalho = QHBoxLayout()
        self.lb_titulo = QLabel(titulo)
        self.lb_titulo.setStyleSheet("font-size: 18px; font-weight: 700;")
        cabecalho.addWidget(self.lb_titulo)
        cabecalho.addStretch(1)
        fechar = QPushButton()
        fechar.setIcon(icons.icone("x", theme.cor("muted"), 18))
        fechar.setFixedSize(32, 32)
        fechar.setStyleSheet("border: none; background: transparent;")
        fechar.setCursor(Qt.PointingHandCursor)
        fechar.clicked.connect(self.reject)
        cabecalho.addWidget(fechar)
        self.raiz.addLayout(cabecalho)

    def rodape(self, texto_ok: str = "Salvar", com_excluir: bool = False) -> QHBoxLayout:
        linha = QHBoxLayout()
        if com_excluir:
            self.botao_excluir = botao("Excluir", "trash", "Perigo")
            linha.addWidget(self.botao_excluir)
        linha.addStretch(1)
        cancelar = botao("Cancelar")
        cancelar.clicked.connect(self.reject)
        self.botao_salvar = botao_primario(texto_ok, "check")
        self.botao_salvar.clicked.connect(self.accept)
        linha.addWidget(cancelar)
        linha.addWidget(self.botao_salvar)
        return linha

    def aviso(self, titulo: str, mensagem: str, erro: bool = True) -> None:
        caixa = QMessageBox(self)
        caixa.setWindowTitle(titulo)
        caixa.setText(mensagem)
        caixa.setIcon(QMessageBox.Warning if erro else QMessageBox.Information)
        caixa.exec()


def combo_clientes(bd, selecionado: int | None = None) -> QComboBox:
    combo = QComboBox()
    combo.setEditable(True)
    combo.setInsertPolicy(QComboBox.NoInsert)
    combo.lineEdit().setPlaceholderText("Digite para buscar o cliente...")
    for cliente in ClienteRepo(bd).listar(limite=2000):
        combo.addItem(f"{cliente.nome}  ·  {cliente.telefone or 'sem telefone'}", cliente.id)
    if selecionado:
        indice = combo.findData(selecionado)
        if indice >= 0:
            combo.setCurrentIndex(indice)
    completer = QCompleter(combo.model(), combo)
    completer.setCaseSensitivity(Qt.CaseInsensitive)
    completer.setFilterMode(Qt.MatchContains)
    combo.setCompleter(completer)
    combo.setMinimumHeight(40)
    return combo


def combo_profissionais(bd, selecionado: int | None = None, com_todos: bool = False) -> QComboBox:
    combo = QComboBox()
    if com_todos:
        combo.addItem("Todos os profissionais", None)
    for prof in ProfissionalRepo(bd).listar():
        combo.addItem(prof.nome, prof.id)
    if selecionado:
        indice = combo.findData(selecionado)
        if indice >= 0:
            combo.setCurrentIndex(indice)
    combo.setMinimumHeight(40)
    return combo


def combo_servicos(bd, selecionado: int | None = None, com_vazio: bool = False) -> QComboBox:
    combo = QComboBox()
    if com_vazio:
        combo.addItem("Sem serviço", None)
    for servico in ServicoRepo(bd).listar():
        combo.addItem(f"{servico.nome}  ·  {utils.duracao(servico.duracao_min)}  ·  "
                      f"{utils.moeda(servico.preco)}", servico.id)
    if selecionado:
        indice = combo.findData(selecionado)
        if indice >= 0:
            combo.setCurrentIndex(indice)
    combo.setMinimumHeight(40)
    return combo


def combo_status(selecionado: str = "agendado") -> QComboBox:
    combo = QComboBox()
    for chave, rotulo_txt in config.STATUS_AGENDAMENTO:
        combo.addItem(rotulo_txt, chave)
    indice = combo.findData(selecionado)
    if indice >= 0:
        combo.setCurrentIndex(indice)
    combo.setMinimumHeight(40)
    return combo


def dinheiro(valor: float = 0.0) -> QDoubleSpinBox:
    campo = QDoubleSpinBox()
    campo.setMaximum(1_000_000.0)
    campo.setDecimals(2)
    campo.setPrefix("R$ ")
    campo.setGroupSeparatorShown(True)
    campo.setValue(float(valor or 0))
    campo.setMinimumHeight(40)
    return campo


# =====================================================================  agendamento
class SeletorHorarios(QWidget):
    """Grade de horários livres — a inteligência de encaixe em botões."""

    escolhido = Signal(object)

    def __init__(self, pai: QWidget | None = None, colunas: int = 4):
        super().__init__(pai)
        self.colunas = colunas
        self.grade = QGridLayout(self)
        self.grade.setSpacing(8)
        self.grade.setContentsMargins(0, 0, 0, 0)
        self._botoes: list[QPushButton] = []
        self._selecionado: datetime | None = None

    def definir_slots(self, slots: list[datetime], selecionado: datetime | None = None) -> None:
        while self.grade.count():
            item = self.grade.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        self._botoes = []
        self._selecionado = selecionado
        if not slots:
            aviso = QLabel("Nenhum horário livre neste dia para este profissional.")
            aviso.setStyleSheet(f"color: {theme.cor('muted')};")
            self.grade.addWidget(aviso, 0, 0, 1, self.colunas)
            return
        for i, slot in enumerate(slots):
            b = QPushButton(slot.strftime("%H:%M"))
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setMinimumHeight(38)
            ativo = bool(selecionado and slot == selecionado)
            b.setChecked(ativo)
            b.setStyleSheet(self._estilo(ativo))
            b.clicked.connect(lambda _, s=slot: self._escolher(s))
            self.grade.addWidget(b, i // self.colunas, i % self.colunas)
            self._botoes.append(b)

    def _estilo(self, ativo: bool) -> str:
        if ativo:
            return (f"QPushButton {{ background: {theme.cor('primary')}; color: #FFFFFF;"
                    f" border: none; border-radius: 10px; font-weight: 700; }}")
        return (f"QPushButton {{ background: #FFFFFF; border: 1px solid {theme.cor('border')};"
                f" border-radius: 10px; font-weight: 600; }}"
                f"QPushButton:hover {{ background: {theme.cor('primary_l')};"
                f" border-color: {theme.cor('primary')}; }}")

    def _escolher(self, slot: datetime) -> None:
        self._selecionado = slot
        for i, botao_hora in enumerate(self._botoes):
            ativo = botao_hora.text() == slot.strftime("%H:%M")
            botao_hora.setChecked(ativo)
            botao_hora.setStyleSheet(self._estilo(ativo))
        self.escolhido.emit(slot)

    def selecionado(self) -> datetime | None:
        return self._selecionado


class DialogoAgendamento(DialogoBase):
    def __init__(self, janela, agendamento_id: int | None = None, dia: date | None = None,
                 hora: datetime | None = None, profissional_id: int | None = None):
        editando = agendamento_id is not None
        super().__init__(janela, "Editar agendamento" if editando else "Novo agendamento", 900, 700)
        self.agendamento_id = agendamento_id
        self.bd = janela.bd
        self.repo = AgendamentoRepo(self.bd)

        corpo = QHBoxLayout()
        corpo.setSpacing(16)

        # ---------------------------------------------------------- coluna do formulário
        formulario = Card()
        coluna = formulario.corpo()
        coluna.setSpacing(12)

        grade = QGridLayout()
        grade.setHorizontalSpacing(14)
        grade.setVerticalSpacing(12)

        self.combo_cliente = combo_clientes(self.bd)
        linha_cliente = QHBoxLayout()
        linha_cliente.setSpacing(8)
        linha_cliente.addWidget(self.combo_cliente, 1)
        b_novo_cliente = botao("Novo", "plus")
        b_novo_cliente.setFixedWidth(88)
        b_novo_cliente.clicked.connect(self._novo_cliente)
        linha_cliente.addWidget(b_novo_cliente)

        self.combo_servico = combo_servicos(self.bd)
        self.combo_servico.currentIndexChanged.connect(self._servico_mudou)

        self.combo_prof = combo_profissionais(self.bd)
        self.combo_prof.currentIndexChanged.connect(self._recarregar_slots)

        self.campo_data = QDateEdit()
        self.campo_data.setCalendarPopup(True)
        self.campo_data.setDisplayFormat("dd/MM/yyyy")
        self.campo_data.setDate(QDate.fromString((dia or date.today()).isoformat(), Qt.ISODate))
        self.campo_data.dateChanged.connect(lambda _: self._recarregar_slots())

        self.campo_duracao = QSpinBox()
        self.campo_duracao.setRange(5, 720)
        self.campo_duracao.setSingleStep(5)
        self.campo_duracao.setSuffix(" min")
        self.campo_duracao.setValue(config.DURACAO_PADRAO_MIN)
        self.campo_duracao.setMinimumHeight(40)
        self.campo_duracao.valueChanged.connect(lambda _: self._recarregar_slots())

        self.campo_valor = dinheiro()
        self.campo_desconto = dinheiro()
        self.combo_status_campo = combo_status()
        self.campo_obs = QPlainTextEdit()
        self.campo_obs.setPlaceholderText("Preferências, alergias, observações do atendimento...")
        self.campo_obs.setFixedHeight(74)

        grade.addWidget(rotulo("Cliente", "Rotulo"), 0, 0)
        grade.addLayout(linha_cliente, 1, 0, 1, 2)
        grade.addWidget(rotulo("Serviço", "Rotulo"), 0, 2)
        grade.addWidget(self.combo_servico, 1, 2, 1, 2)
        grade.addWidget(rotulo("Profissional", "Rotulo"), 2, 0)
        grade.addWidget(self.combo_prof, 3, 0, 1, 2)
        grade.addWidget(rotulo("Data", "Rotulo"), 2, 2)
        grade.addWidget(self.campo_data, 3, 2)
        grade.addWidget(rotulo("Duração", "Rotulo"), 2, 3)
        grade.addWidget(self.campo_duracao, 3, 3)
        grade.addWidget(rotulo("Valor", "Rotulo"), 4, 0)
        grade.addWidget(self.campo_valor, 5, 0)
        grade.addWidget(rotulo("Desconto", "Rotulo"), 4, 1)
        grade.addWidget(self.campo_desconto, 5, 1)
        grade.addWidget(rotulo("Situação", "Rotulo"), 4, 2, 1, 2)
        grade.addWidget(self.combo_status_campo, 5, 2, 1, 2)
        grade.setColumnStretch(0, 3)
        grade.setColumnStretch(1, 2)
        grade.setColumnStretch(2, 2)
        grade.setColumnStretch(3, 2)
        coluna.addLayout(grade)

        coluna.addWidget(rotulo("Observações", "Rotulo"))
        coluna.addWidget(self.campo_obs)
        coluna.addWidget(Divisor())
        coluna.addWidget(rotulo("Horários disponíveis", "Rotulo"))
        self.lb_slots = rotulo("Escolha o profissional e a data.", "SubTitulo")
        coluna.addWidget(self.lb_slots)
        self.seletor = SeletorHorarios(colunas=5)
        coluna.addWidget(self.seletor)
        coluna.addStretch(1)
        corpo.addWidget(formulario, 3)

        # ---------------------------------------------------------- coluna do resumo
        self.painel = Card()
        resumo = self.painel.corpo()
        resumo.setSpacing(10)
        titulo_resumo = rotulo("Resumo do agendamento", "TituloCard")
        resumo.addWidget(titulo_resumo)
        resumo.addWidget(Divisor())
        self.linhas: dict[str, QLabel] = {}
        for chave, texto in (("cliente", "Cliente"), ("servico", "Serviço"),
                             ("profissional", "Profissional"), ("quando", "Data e hora"),
                             ("duracao", "Duração"), ("valor", "Valor")):
            linha = QHBoxLayout()
            linha.addWidget(rotulo(texto, "SubTitulo"))
            linha.addStretch(1)
            valor = QLabel("—")
            valor.setStyleSheet("font-weight: 600;")
            valor.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            valor.setWordWrap(True)
            linha.addWidget(valor, 1)
            resumo.addLayout(linha)
            self.linhas[chave] = valor
        resumo.addWidget(Divisor())
        self.lb_total = QLabel("R$ 0,00")
        self.lb_total.setStyleSheet("font-size: 20px; font-weight: 700;")
        linha_total = QHBoxLayout()
        linha_total.addWidget(rotulo("Total", "SubTitulo"))
        linha_total.addStretch(1)
        linha_total.addWidget(self.lb_total)
        resumo.addLayout(linha_total)

        self.check_lembrete = QCheckBox("Agendar lembrete automático (24h antes)")
        self.check_lembrete.setChecked(True)
        resumo.addWidget(self.check_lembrete)
        self.check_whats = QCheckBox("Preparar mensagem de confirmação no WhatsApp")
        self.check_whats.setChecked(True)
        resumo.addWidget(self.check_whats)
        resumo.addStretch(1)

        self.caixa_sugestao = QFrame()
        self.caixa_sugestao.setStyleSheet(
            f"QFrame {{ background: #F7FAFF; border: 1px solid #D9E6FF; border-radius: 12px; }}")
        sugestao = QVBoxLayout(self.caixa_sugestao)
        sugestao.setContentsMargins(14, 12, 14, 12)
        sugestao.setSpacing(6)
        cab = QHBoxLayout()
        icone = QLabel()
        icone.setPixmap(icons.pixmap("sparkle", theme.cor("primary"), 18))
        titulo_sug = QLabel("Sugestão inteligente")
        titulo_sug.setStyleSheet(
            f"color: {theme.cor('primary')}; font-weight: 700; font-size: 12.5px; border: none;")
        cab.addWidget(icone)
        cab.addWidget(titulo_sug)
        cab.addStretch(1)
        sugestao.addLayout(cab)
        self.lb_sugestao = QLabel("—")
        self.lb_sugestao.setWordWrap(True)
        self.lb_sugestao.setStyleSheet(f"color: {theme.cor('sub')}; font-size: 11.5px; border: none;")
        sugestao.addWidget(self.lb_sugestao)
        self.botao_sugestao = QPushButton("Usar este horário")
        self.botao_sugestao.setCursor(Qt.PointingHandCursor)
        self.botao_sugestao.setMinimumHeight(34)
        self.botao_sugestao.clicked.connect(self._usar_sugestao)
        sugestao.addWidget(self.botao_sugestao)
        resumo.addWidget(self.caixa_sugestao)
        corpo.addWidget(self.painel, 2)

        self.raiz.addLayout(corpo, 1)
        self.raiz.addLayout(self.rodape("Salvar agendamento", editando))

        self._slots: list[datetime] = []
        self._sugestao: datetime | None = None

        if editando:
            self._carregar(agendamento_id)
        else:
            if profissional_id:
                indice = self.combo_prof.findData(profissional_id)
                if indice >= 0:
                    self.combo_prof.setCurrentIndex(indice)
            self._servico_mudou()
            if hora:
                self._slot_pretendido = hora
            self._recarregar_slots()
            if hora and hora in self._slots:
                self.seletor._escolher(hora)

        self.combo_cliente.currentTextChanged.connect(self._atualizar_resumo)
        self.combo_servico.currentTextChanged.connect(self._atualizar_resumo)
        self.combo_prof.currentTextChanged.connect(self._atualizar_resumo)
        self.campo_valor.valueChanged.connect(self._atualizar_resumo)
        self.campo_desconto.valueChanged.connect(self._atualizar_resumo)
        self.campo_duracao.valueChanged.connect(self._atualizar_resumo)
        self.campo_data.dateChanged.connect(self._atualizar_resumo)
        self.seletor.escolhido.connect(lambda _: self._atualizar_resumo())
        self._atualizar_resumo()

    # ------------------------------------------------------------- carregamento
    def _carregar(self, agendamento_id: int) -> None:
        agendamento = self.repo.obter(agendamento_id)
        if agendamento is None:
            return
        indice = self.combo_cliente.findData(agendamento.cliente_id)
        if indice < 0:
            cliente = ClienteRepo(self.bd).obter(agendamento.cliente_id)
            if cliente:
                self.combo_cliente.addItem(f"{cliente.nome}  ·  {cliente.telefone or ''}", cliente.id)
                indice = self.combo_cliente.count() - 1
        self.combo_cliente.setCurrentIndex(indice)
        if agendamento.servico_id:
            i = self.combo_servico.findData(agendamento.servico_id)
            if i >= 0:
                self.combo_servico.setCurrentIndex(i)
        i = self.combo_prof.findData(agendamento.profissional_id)
        if i >= 0:
            self.combo_prof.setCurrentIndex(i)
        inicio = agendamento.inicio_dt or datetime.now()
        self.campo_data.setDate(QDate(inicio.year, inicio.month, inicio.day))
        self.campo_duracao.setValue(agendamento.duracao_min)
        self.campo_valor.setValue(agendamento.valor)
        self.campo_desconto.setValue(agendamento.desconto)
        self.campo_obs.setPlainText(agendamento.observacoes or "")
        i = self.combo_status_campo.findData(agendamento.status)
        if i >= 0:
            self.combo_status_campo.setCurrentIndex(i)
        self._recarregar_slots(preferido=inicio)

    def _novo_cliente(self) -> None:
        dialogo = DialogoCliente(self.janela)
        if dialogo.exec() == QDialog.Accepted:
            self.combo_cliente.clear()
            for cliente in ClienteRepo(self.bd).listar(limite=2000):
                self.combo_cliente.addItem(f"{cliente.nome}  ·  {cliente.telefone or ''}", cliente.id)
            indice = self.combo_cliente.findData(dialogo.cliente_id)
            if indice >= 0:
                self.combo_cliente.setCurrentIndex(indice)

    # ------------------------------------------------------------- dados vivos
    def _servico_mudou(self) -> None:
        servico = self.servico_atual()
        if servico:
            self.campo_duracao.setValue(int(servico.duracao_min))
            self.campo_valor.setValue(float(servico.preco))

    def servico_atual(self) -> Servico | None:
        servico_id = self.combo_servico.currentData()
        return ServicoRepo(self.bd).obter(int(servico_id)) if servico_id else None

    def _profissional_atual(self) -> int | None:
        valor = self.combo_prof.currentData()
        return int(valor) if valor else None

    def _data_atual(self) -> date:
        return self.campo_data.date().toPython()

    def _recarregar_slots(self, preferido: datetime | None = None) -> None:
        # aceita ser chamado como slot de sinal, mas só um datetime serve como
        # "horário preferido" (QDate/int vindos de sinais são ignorados)
        if not isinstance(preferido, datetime):
            preferido = None
        profissional_id = self._profissional_atual()
        dia = self._data_atual()
        duracao = self.campo_duracao.value()
        if not profissional_id:
            self.seletor.definir_slots([])
            self.lb_slots.setText("Cadastre um profissional para ver os horários.")
            self._atualizar_resumo()
            return
        self._slots = agenda.slots_livres(
            profissional_id, dia, duracao, 15, self.agendamento_id, self.bd)
        self.seletor.definir_slots(self._slots, preferido)
        if self._slots:
            self.lb_slots.setText(
                f"{len(self._slots)} horário(s) livre(s) em {utils.data_br(dia)} "
                f"para {self.combo_prof.currentText()}")
        else:
            self.lb_slots.setText(f"Nenhum horário livre em {utils.data_br(dia)}. Tente outra data.")
        self._calcular_sugestao()
        self._atualizar_resumo()

    def _calcular_sugestao(self) -> None:
        if self._slots:
            self._sugestao = self._slots[0]
            self.lb_sugestao.setText(
                f"Primeiro horário livre: {self._sugestao:%d/%m às %H:%M}. "
                f"Encaixes reduzem horários vazios e aumentam o faturamento do dia.")
            self.botao_sugestao.setVisible(True)
            return
        profissional_id = self._profissional_atual()
        if not profissional_id:
            return
        proximo = agenda.proximo_encaixe(
            profissional_id, datetime.now(), self.campo_duracao.value(), 30, self.bd)
        if proximo:
            self._sugestao = proximo
            self.lb_sugestao.setText(
                f"O próximo horário livre com este profissional é "
                f"{utils.data_extenso(proximo)} às {proximo:%H:%M}.")
            self.botao_sugestao.setVisible(True)
        else:
            self._sugestao = None
            self.botao_sugestao.setVisible(False)
            self.lb_sugestao.setText("Agenda cheia nos próximos 30 dias. Considere abrir horário extra.")

    def _usar_sugestao(self) -> None:
        if not self._sugestao:
            return
        if self._sugestao.date() != self._data_atual():
            self.campo_data.setDate(QDate(self._sugestao.year, self._sugestao.month, self._sugestao.day))
            self._recarregar_slots(preferido=self._sugestao)
        else:
            self.seletor._escolher(self._sugestao)

    def _atualizar_resumo(self) -> None:
        self.linhas["cliente"].setText(self.combo_cliente.currentText().split("  ·  ")[0] or "—")
        self.linhas["servico"].setText(self.combo_servico.currentText().split("  ·  ")[0] or "—")
        self.linhas["profissional"].setText(self.combo_prof.currentText() or "—")
        inicio = self.seletor.selecionado() or self._sugestao
        if isinstance(inicio, datetime):
            self.linhas["quando"].setText(f"{utils.data_br(inicio)} às {inicio:%H:%M}")
        else:
            self.linhas["quando"].setText(f"{utils.data_br(self._data_atual())} — escolha um horário")
        self.linhas["duracao"].setText(utils.duracao(self.campo_duracao.value()))
        liquido = self.campo_valor.value() - self.campo_desconto.value()
        self.linhas["valor"].setText(utils.moeda(liquido))
        self.lb_total.setText(utils.moeda(liquido))

    # ------------------------------------------------------------- gravação
    def accept(self) -> None:  # noqa: N802
        cliente_id = self.combo_cliente.currentData()
        profissional_id = self._profissional_atual()
        servico_id = self.combo_servico.currentData()
        inicio = self.seletor.selecionado()
        if cliente_id is None:
            self.aviso("Cliente obrigatório", "Selecione um cliente para o agendamento.")
            return
        if not profissional_id:
            self.aviso("Profissional obrigatório", "Selecione o profissional responsável.")
            return
        if inicio is None:
            self.aviso("Horário obrigatório", "Escolha um dos horários livres da lista.")
            return

        duracao = self.campo_duracao.value()
        valor = self.campo_valor.value()
        status = self.combo_status_campo.currentData()
        observacoes = self.campo_obs.toPlainText().strip()

        if self.agendamento_id is None:
            ok, mensagem, novo_id = agenda.agendar(
                int(cliente_id), int(profissional_id), servico_id, inicio, duracao, valor,
                observacoes, bd=self.bd)
            if not ok:
                self.aviso("Não foi possível agendar", mensagem)
                return
            if status != "agendado":
                agenda.alterar_status(novo_id, status, self.bd)
            self._pos_salvar(novo_id, inicio)
        else:
            atual = self.repo.obter(self.agendamento_id)
            assert atual is not None
            fim = inicio + timedelta(minutes=duracao)
            choque = agenda.conflito(profissional_id, inicio, fim, self.agendamento_id, self.bd)
            if choque is not None:
                self.aviso("Conflito de horário",
                           f"Já existe atendimento das "
                           f"{para_dt(choque.inicio):%H:%M} às {para_dt(choque.fim):%H:%M} "
                           f"com {choque.cliente_nome}.")
                return
            if agenda.conflito_bloqueio(profissional_id, inicio, fim, self.bd):
                self.aviso("Período bloqueado", "Existe um bloqueio de agenda neste horário.")
                return
            atual.cliente_id = int(cliente_id)
            atual.profissional_id = int(profissional_id)
            atual.servico_id = servico_id
            atual.inicio = dt_iso(inicio)
            atual.fim = dt_iso(fim)
            atual.duracao_min = duracao
            atual.valor = valor
            atual.desconto = self.campo_desconto.value()
            atual.status = status
            atual.observacoes = observacoes
            self.repo.atualizar(atual)
            self._pos_salvar(self.agendamento_id, inicio)

        self.salvo = True
        super().accept()

    def _pos_salvar(self, agendamento_id: int | None, inicio: datetime) -> None:
        if agendamento_id and self.check_lembrete.isChecked():
            from app.db.repositories import LembreteRepo
            from app.services.integracoes import WhatsApp

            cliente_nome = self.combo_cliente.currentText().split("  ·  ")[0]
            servico_nome = self.combo_servico.currentText().split("  ·  ")[0]
            enviar = datetime.combine(inicio.date(), time(9, 0)) - timedelta(days=1)
            if enviar < datetime.now():
                enviar = inicio - timedelta(hours=2)
            LembreteRepo(self.bd).agendar(
                agendamento_id, enviar,
                WhatsApp.modelo_lembrete(cliente_nome, servico_nome, inicio))
        if agendamento_id:
            from app.db.repositories import AuditoriaRepo

            AuditoriaRepo(self.bd).registrar(
                "agendamento", agendamento_id, "salvar",
                f"{dt_iso(inicio)} | usuário {self.janela.usuario.get('nome', '')}")


# =====================================================================  cliente
class DialogoCliente(DialogoBase):
    def __init__(self, janela, cliente_id: int | None = None):
        super().__init__(janela, "Editar cliente" if cliente_id else "Novo cliente", 640, 620)
        self.cliente_id = cliente_id
        self.bd = janela.bd
        self.repo = ClienteRepo(self.bd)

        cartao = Card()
        formulario = QFormLayout()
        cartao.corpo().addLayout(formulario)
        formulario.setSpacing(12)
        formulario.setLabelAlignment(Qt.AlignLeft)
        formulario.setRowWrapPolicy(QFormLayout.WrapLongRows)

        self.campo_nome = QLineEdit()
        self.campo_telefone = QLineEdit()
        self.campo_telefone.setPlaceholderText("(11) 98888-7777")
        self.campo_email = QLineEdit()
        self.campo_nascimento = QDateEdit()
        self.campo_nascimento.setCalendarPopup(True)
        self.campo_nascimento.setDisplayFormat("dd/MM/yyyy")
        self.campo_nascimento.setSpecialValueText("Não informado")
        self.campo_nascimento.setMinimumDate(QDate(1900, 1, 1))
        self.campo_nascimento.setDate(QDate(1990, 1, 1))
        self.campo_documento = QLineEdit()
        self.campo_endereco = QLineEdit()
        self.campo_tags = QLineEdit()
        self.campo_tags.setPlaceholderText("VIP, Indicação, Retorno...")
        self.campo_obs = QPlainTextEdit()
        self.campo_obs.setFixedHeight(86)
        self.check_ativo = QCheckBox("Cliente ativo")
        self.check_ativo.setChecked(True)

        for rotulo_txt, widget in (
            ("Nome completo *", self.campo_nome),
            ("Telefone / WhatsApp", self.campo_telefone),
            ("E-mail", self.campo_email),
            ("Data de nascimento", self.campo_nascimento),
            ("Documento", self.campo_documento),
            ("Endereço", self.campo_endereco),
            ("Etiquetas", self.campo_tags),
            ("Observações", self.campo_obs),
        ):
            widget.setMinimumHeight(40)
            formulario.addRow(rotulo(rotulo_txt, "Rotulo"), widget)
        formulario.addRow("", self.check_ativo)
        self.raiz.addWidget(cartao, 1)
        self.raiz.addLayout(self.rodape("Salvar cliente", bool(cliente_id)))

        if cliente_id:
            cliente = self.repo.obter(cliente_id)
            if cliente:
                self.campo_nome.setText(cliente.nome)
                self.campo_telefone.setText(cliente.telefone or "")
                self.campo_email.setText(cliente.email or "")
                self.campo_documento.setText(cliente.documento or "")
                self.campo_endereco.setText(cliente.endereco or "")
                self.campo_tags.setText(cliente.tags or "")
                self.campo_obs.setPlainText(cliente.observacoes or "")
                self.check_ativo.setChecked(bool(cliente.ativo))
                if cliente.nascimento:
                    self.campo_nascimento.setDate(QDate.fromString(cliente.nascimento, Qt.ISODate))
            self.botao_excluir.clicked.connect(self._excluir)

    def _excluir(self) -> None:
        resposta = QMessageBox.question(
            self, "Excluir cliente",
            "O cliente será desativado, mas o histórico continua guardado. Continuar?")
        if resposta == QMessageBox.Yes and self.cliente_id:
            self.repo.excluir(self.cliente_id)
            self.salvo = True
            super().accept()

    def accept(self) -> None:  # noqa: N802
        if not self.campo_nome.text().strip():
            self.aviso("Nome obrigatório", "Informe o nome do cliente.")
            return
        cliente = self.repo.obter(self.cliente_id) if self.cliente_id else Cliente()
        cliente.nome = self.campo_nome.text().strip()
        cliente.telefone = self.campo_telefone.text().strip()
        cliente.email = self.campo_email.text().strip()
        cliente.documento = self.campo_documento.text().strip()
        cliente.endereco = self.campo_endereco.text().strip()
        cliente.tags = self.campo_tags.text().strip()
        cliente.observacoes = self.campo_obs.toPlainText().strip()
        cliente.ativo = 1 if self.check_ativo.isChecked() else 0
        data_nasc = self.campo_nascimento.date()
        cliente.nascimento = data_nasc.toString("yyyy-MM-dd") if data_nasc.year() > 1900 else ""
        self.cliente_id = self.repo.salvar(cliente)
        self.salvo = True
        super().accept()


# =====================================================================  serviço
class DialogoServico(DialogoBase):
    def __init__(self, janela, servico_id: int | None = None):
        super().__init__(janela, "Editar serviço" if servico_id else "Novo serviço", 560, 560)
        self.servico_id = servico_id
        self.bd = janela.bd
        self.repo = ServicoRepo(self.bd)

        cartao = Card()
        formulario = QFormLayout()
        cartao.corpo().addLayout(formulario)
        formulario.setSpacing(12)
        self.campo_nome = QLineEdit()
        self.campo_descricao = QLineEdit()
        self.campo_duracao = QSpinBox()
        self.campo_duracao.setRange(5, 720)
        self.campo_duracao.setSingleStep(5)
        self.campo_duracao.setSuffix(" min")
        self.campo_duracao.setValue(30)
        self.campo_preco = dinheiro()
        self.combo_cor = QComboBox()
        for nome, codigo in (("Azul", "#2563EB"), ("Verde", "#0F9D58"), ("Roxo", "#6D4AFF"),
                             ("Teal", "#0E8C99"), ("Âmbar", "#C97A00"), ("Rosa", "#C92F72")):
            self.combo_cor.addItem(nome, codigo)
        self.check_ativo = QCheckBox("Serviço ativo")
        self.check_ativo.setChecked(True)

        for rotulo_txt, widget in (("Nome *", self.campo_nome), ("Descrição", self.campo_descricao),
                                   ("Duração", self.campo_duracao), ("Preço", self.campo_preco),
                                   ("Cor na agenda", self.combo_cor)):
            widget.setMinimumHeight(40)
            formulario.addRow(rotulo(rotulo_txt, "Rotulo"), widget)
        formulario.addRow("", self.check_ativo)
        self.raiz.addWidget(cartao, 1)
        self.raiz.addLayout(self.rodape("Salvar serviço", bool(servico_id)))

        if servico_id:
            servico = self.repo.obter(servico_id)
            if servico:
                self.campo_nome.setText(servico.nome)
                self.campo_descricao.setText(servico.descricao or "")
                self.campo_duracao.setValue(int(servico.duracao_min))
                self.campo_preco.setValue(float(servico.preco))
                indice = self.combo_cor.findData(servico.cor)
                if indice >= 0:
                    self.combo_cor.setCurrentIndex(indice)
                self.check_ativo.setChecked(bool(servico.ativo))
            self.botao_excluir.clicked.connect(self._excluir)

    def _excluir(self) -> None:
        if QMessageBox.question(self, "Excluir serviço",
                                "Desativar este serviço? O histórico é preservado.") == QMessageBox.Yes:
            self.repo.excluir(self.servico_id)
            self.salvo = True
            super().accept()

    def accept(self) -> None:  # noqa: N802
        if not self.campo_nome.text().strip():
            self.aviso("Nome obrigatório", "Informe o nome do serviço.")
            return
        servico = self.repo.obter(self.servico_id) if self.servico_id else Servico()
        servico.nome = self.campo_nome.text().strip()
        servico.descricao = self.campo_descricao.text().strip()
        servico.duracao_min = self.campo_duracao.value()
        servico.preco = self.campo_preco.value()
        servico.cor = self.combo_cor.currentData()
        servico.ativo = 1 if self.check_ativo.isChecked() else 0
        self.servico_id = self.repo.salvar(servico)
        self.salvo = True
        super().accept()


# =====================================================================  profissional
class DialogoProfissional(DialogoBase):
    def __init__(self, janela, profissional_id: int | None = None):
        super().__init__(janela, "Editar profissional" if profissional_id else "Novo profissional",
                         560, 600)
        self.profissional_id = profissional_id
        self.bd = janela.bd
        self.repo = ProfissionalRepo(self.bd)

        cartao = Card()
        formulario = QFormLayout()
        cartao.corpo().addLayout(formulario)
        formulario.setSpacing(12)
        self.campo_nome = QLineEdit()
        self.campo_cargo = QLineEdit()
        self.campo_cargo.setPlaceholderText("Barbeiro, Cabeleireira, Esteticista...")
        self.campo_telefone = QLineEdit()
        self.campo_email = QLineEdit()
        self.campo_comissao = QDoubleSpinBox()
        self.campo_comissao.setRange(0, 100)
        self.campo_comissao.setSuffix(" %")
        self.campo_comissao.setDecimals(1)
        self.campo_comissao.setToolTip("Percentual sobre o valor dos serviços concluídos")
        self.campo_comissao_produtos = QDoubleSpinBox()
        self.campo_comissao_produtos.setRange(0, 100)
        self.campo_comissao_produtos.setSuffix(" %")
        self.campo_comissao_produtos.setDecimals(1)
        self.campo_comissao_produtos.setToolTip(
            "Percentual sobre os produtos vendidos dentro dos atendimentos deste profissional")
        self.combo_cor = QComboBox()
        for nome, codigo in (("Azul", "#2563EB"), ("Verde", "#0F9D58"), ("Roxo", "#6D4AFF"),
                             ("Teal", "#0E8C99"), ("Âmbar", "#C97A00"), ("Rosa", "#C92F72")):
            self.combo_cor.addItem(nome, codigo)
        self.check_ativo = QCheckBox("Profissional ativo")
        self.check_ativo.setChecked(True)

        for rotulo_txt, widget in (("Nome *", self.campo_nome), ("Função", self.campo_cargo),
                                   ("Telefone", self.campo_telefone), ("E-mail", self.campo_email),
                                   ("Comissão em serviços", self.campo_comissao),
                                   ("Comissão em produtos", self.campo_comissao_produtos),
                                   ("Cor na agenda", self.combo_cor)):
            widget.setMinimumHeight(40)
            formulario.addRow(rotulo(rotulo_txt, "Rotulo"), widget)
        formulario.addRow("", self.check_ativo)
        self.raiz.addWidget(cartao, 1)
        self.raiz.addLayout(self.rodape("Salvar profissional", bool(profissional_id)))

        if profissional_id:
            profissional = self.repo.obter(profissional_id)
            if profissional:
                self.campo_nome.setText(profissional.nome)
                self.campo_cargo.setText(profissional.cargo or "")
                self.campo_telefone.setText(profissional.telefone or "")
                self.campo_email.setText(profissional.email or "")
                self.campo_comissao.setValue(float(profissional.comissao_pct))
                self.campo_comissao_produtos.setValue(float(profissional.comissao_produtos_pct))
                indice = self.combo_cor.findData(profissional.cor)
                if indice >= 0:
                    self.combo_cor.setCurrentIndex(indice)
                self.check_ativo.setChecked(bool(profissional.ativo))
            self.botao_excluir.clicked.connect(self._excluir)

    def _excluir(self) -> None:
        if QMessageBox.question(self, "Excluir profissional",
                                "Desativar este profissional?") == QMessageBox.Yes:
            self.repo.excluir(self.profissional_id)
            self.salvo = True
            super().accept()

    def accept(self) -> None:  # noqa: N802
        if not self.campo_nome.text().strip():
            self.aviso("Nome obrigatório", "Informe o nome do profissional.")
            return
        profissional = self.repo.obter(self.profissional_id) if self.profissional_id else Profissional()
        profissional.nome = self.campo_nome.text().strip()
        profissional.cargo = self.campo_cargo.text().strip()
        profissional.telefone = self.campo_telefone.text().strip()
        profissional.email = self.campo_email.text().strip()
        profissional.comissao_pct = self.campo_comissao.value()
        profissional.comissao_produtos_pct = self.campo_comissao_produtos.value()
        profissional.cor = self.combo_cor.currentData()
        profissional.ativo = 1 if self.check_ativo.isChecked() else 0
        self.profissional_id = self.repo.salvar(profissional)
        self.salvo = True
        super().accept()


# =====================================================================  lançamentos
class DialogoPagamento(DialogoBase):
    def __init__(self, janela, agendamento: Agendamento | None = None):
        super().__init__(janela, "Registrar recebimento", 520, 520)
        self.bd = janela.bd
        self.agendamento = agendamento

        cartao = Card()
        formulario = QFormLayout()
        cartao.corpo().addLayout(formulario)
        formulario.setSpacing(12)
        self.campo_descricao = QLineEdit(
            f"{agendamento.servico_nome or 'Atendimento'} — {agendamento.cliente_nome}"
            if agendamento else "")
        self.campo_valor = dinheiro(agendamento.valor_liquido if agendamento else 0.0)
        self.combo_forma = QComboBox()
        self.combo_forma.addItems(config.FORMAS_PAGAMENTO)
        self.combo_tipo = QComboBox()
        self.combo_tipo.addItem("Sinal", "sinal")
        self.combo_tipo.addItem("Pagamento final", "final")
        self.combo_tipo.addItem("Avulso", "avulso")
        self.combo_status = QComboBox()
        self.combo_status.addItem("Recebido", "recebido")
        self.combo_status.addItem("Pendente", "pendente")
        self.campo_data = QDateEdit()
        self.campo_data.setCalendarPopup(True)
        self.campo_data.setDisplayFormat("dd/MM/yyyy")
        self.campo_data.setDate(QDate.currentDate())

        for rotulo_txt, widget in (("Descrição", self.campo_descricao), ("Valor *", self.campo_valor),
                                   ("Forma de pagamento", self.combo_forma), ("Tipo", self.combo_tipo),
                                   ("Situação", self.combo_status), ("Data", self.campo_data)):
            widget.setMinimumHeight(40)
            formulario.addRow(rotulo(rotulo_txt, "Rotulo"), widget)
        self.raiz.addWidget(cartao, 1)
        self.raiz.addLayout(self.rodape("Registrar", "check"))

    def accept(self) -> None:  # noqa: N802
        if self.campo_valor.value() <= 0:
            self.aviso("Valor inválido", "Informe um valor maior que zero.")
            return
        FinanceiroRepo(self.bd).registrar_pagamento(Pagamento(
            agendamento_id=self.agendamento.id if self.agendamento else None,
            descricao=self.campo_descricao.text().strip(),
            valor=self.campo_valor.value(),
            forma=self.combo_forma.currentText(),
            tipo=self.combo_tipo.currentData(),
            data=self.campo_data.date().toString("yyyy-MM-dd"),
            status=self.combo_status.currentData()))
        self.salvo = True
        super().accept()


class DialogoDespesa(DialogoBase):
    def __init__(self, janela, despesa_id: int | None = None):
        super().__init__(janela, "Nova despesa", 520, 460)
        self.bd = janela.bd
        cartao = Card()
        formulario = QFormLayout()
        cartao.corpo().addLayout(formulario)
        formulario.setSpacing(12)
        self.campo_descricao = QLineEdit()
        self.combo_categoria = QComboBox()
        self.combo_categoria.addItems(config.CATEGORIAS_DESPESA)
        self.campo_valor = dinheiro()
        self.campo_data = QDateEdit()
        self.campo_data.setCalendarPopup(True)
        self.campo_data.setDisplayFormat("dd/MM/yyyy")
        self.campo_data.setDate(QDate.currentDate())
        self.check_recorrente = QCheckBox("Despesa recorrente (mensal)")

        for rotulo_txt, widget in (("Descrição *", self.campo_descricao),
                                   ("Categoria", self.combo_categoria), ("Valor *", self.campo_valor),
                                   ("Data", self.campo_data)):
            widget.setMinimumHeight(40)
            formulario.addRow(rotulo(rotulo_txt, "Rotulo"), widget)
        formulario.addRow("", self.check_recorrente)
        self.raiz.addWidget(cartao, 1)
        self.raiz.addLayout(self.rodape("Registrar despesa", "check"))

    def accept(self) -> None:  # noqa: N802
        if not self.campo_descricao.text().strip() or self.campo_valor.value() <= 0:
            self.aviso("Dados incompletos", "Informe a descrição e um valor maior que zero.")
            return
        FinanceiroRepo(self.bd).registrar_despesa(Despesa(
            descricao=self.campo_descricao.text().strip(),
            categoria=self.combo_categoria.currentText(),
            valor=self.campo_valor.value(),
            data=self.campo_data.date().toString("yyyy-MM-dd"),
            recorrente=1 if self.check_recorrente.isChecked() else 0))
        self.salvo = True
        super().accept()


# =====================================================================  bloqueio
class DialogoBloqueio(DialogoBase):
    def __init__(self, janela, dia: date | None = None):
        super().__init__(janela, "Bloquear horário", 520, 480)
        self.bd = janela.bd
        cartao = Card()
        formulario = QFormLayout()
        cartao.corpo().addLayout(formulario)
        formulario.setSpacing(12)
        self.combo_prof = combo_profissionais(self.bd, com_todos=True)
        self.campo_data = QDateEdit()
        self.campo_data.setCalendarPopup(True)
        self.campo_data.setDisplayFormat("dd/MM/yyyy")
        self.campo_data.setDate(QDate.fromString((dia or date.today()).isoformat(), Qt.ISODate))
        self.campo_inicio = QTimeEdit(QTime(12, 0))
        self.campo_inicio.setDisplayFormat("HH:mm")
        self.campo_fim = QTimeEdit(QTime(13, 0))
        self.campo_fim.setDisplayFormat("HH:mm")
        self.campo_motivo = QLineEdit("Almoço")
        for rotulo_txt, widget in (("Profissional", self.combo_prof), ("Data", self.campo_data),
                                   ("Início", self.campo_inicio), ("Fim", self.campo_fim),
                                   ("Motivo", self.campo_motivo)):
            widget.setMinimumHeight(40)
            formulario.addRow(rotulo(rotulo_txt, "Rotulo"), widget)
        self.raiz.addWidget(cartao, 1)
        self.raiz.addLayout(self.rodape("Bloquear", "check"))

    def accept(self) -> None:  # noqa: N802
        dia = self.campo_data.date().toPython()
        inicio = datetime.combine(dia, self.campo_inicio.time().toPython())
        fim = datetime.combine(dia, self.campo_fim.time().toPython())
        if fim <= inicio:
            self.aviso("Período inválido", "O horário final deve ser depois do inicial.")
            return
        BloqueioRepo(self.bd).salvar(Bloqueio(
            profissional_id=self.combo_prof.currentData(),
            inicio=dt_iso(inicio), fim=dt_iso(fim),
            motivo=self.campo_motivo.text().strip() or "Bloqueio"))
        self.salvo = True
        super().accept()

# =====================================================================  produto
class DialogoProduto(DialogoBase):
    """Cadastro de produto com margem calculada em tempo real."""

    def __init__(self, janela, produto_id: int | None = None):
        super().__init__(janela, "Editar produto" if produto_id else "Novo produto", 600, 640)
        self.produto_id = produto_id
        self.bd = janela.bd
        self.repo = ProdutoRepo(self.bd)

        cartao = Card()
        formulario = QFormLayout()
        cartao.corpo().addLayout(formulario)
        formulario.setSpacing(12)

        self.campo_nome = QLineEdit()
        self.campo_categoria = QComboBox()
        self.campo_categoria.setEditable(True)
        self.campo_categoria.addItems(["Finalizador", "Higiene", "Tratamento", "Barbearia",
                                       "Coloração", "Acessório", "Geral"])
        self.campo_sku = QLineEdit()
        self.campo_sku.setPlaceholderText("Código interno (opcional)")
        self.campo_unidade = QComboBox()
        self.campo_unidade.addItems(["un", "ml", "g", "kit", "cx"])
        self.campo_custo = dinheiro()
        self.campo_venda = dinheiro()
        self.campo_estoque = QDoubleSpinBox()
        self.campo_estoque.setRange(0, 100000)
        self.campo_estoque.setDecimals(0)
        self.campo_estoque.setSuffix(" un")
        self.campo_minimo = QDoubleSpinBox()
        self.campo_minimo.setRange(0, 100000)
        self.campo_minimo.setDecimals(0)
        self.campo_minimo.setSuffix(" un")
        self.campo_obs = QLineEdit()
        self.check_ativo = QCheckBox("Produto ativo")
        self.check_ativo.setChecked(True)
        self.check_validade = QCheckBox("Controla validade (lote e vencimento)")
        self.check_validade.setToolTip(
            "Marque para produtos que vencem. O PDV passa a consumir o lote que vence "
            "primeiro e a recusar unidades vencidas.")

        for rotulo_txt, widget in (("Nome *", self.campo_nome), ("Categoria", self.campo_categoria),
                                   ("Código (SKU)", self.campo_sku), ("Unidade", self.campo_unidade),
                                   ("Preço de custo", self.campo_custo),
                                   ("Preço de venda *", self.campo_venda),
                                   ("Estoque inicial", self.campo_estoque),
                                   ("Estoque mínimo (alerta)", self.campo_minimo),
                                   ("Observações", self.campo_obs)):
            widget.setMinimumHeight(38)
            formulario.addRow(rotulo(rotulo_txt, "Rotulo"), widget)
        formulario.addRow("", self.check_ativo)
        formulario.addRow("", self.check_validade)

        self.lb_margem = QLabel("")
        self.lb_margem.setStyleSheet(
            f"background: {theme.cor('primary_l')}; color: {theme.cor('primary')};"
            f" border-radius: 10px; padding: 10px 12px; font-weight: 600;")
        cartao.corpo().addWidget(self.lb_margem)
        self.raiz.addWidget(cartao, 1)
        self.raiz.addLayout(self.rodape("Salvar produto", bool(produto_id)))

        self.campo_custo.valueChanged.connect(self._atualizar_margem)
        self.campo_venda.valueChanged.connect(self._atualizar_margem)

        if produto_id:
            produto = self.repo.obter(produto_id)
            if produto:
                self.campo_nome.setText(produto.nome)
                self.campo_categoria.setCurrentText(produto.categoria or "Geral")
                self.campo_sku.setText(produto.sku or "")
                indice = self.campo_unidade.findText(produto.unidade or "un")
                if indice >= 0:
                    self.campo_unidade.setCurrentIndex(indice)
                self.campo_custo.setValue(float(produto.preco_custo))
                self.campo_venda.setValue(float(produto.preco_venda))
                self.campo_estoque.setValue(float(produto.estoque))
                self.campo_estoque.setEnabled(False)
                self.campo_estoque.setToolTip("Use 'Movimentar estoque' para alterar o saldo.")
                self.campo_minimo.setValue(float(produto.estoque_minimo))
                self.campo_obs.setText(produto.observacoes or "")
                self.check_ativo.setChecked(bool(produto.ativo))
                self.check_validade.setChecked(bool(produto.controla_validade))
            self.botao_excluir.clicked.connect(self._excluir)
        self._atualizar_margem()

    def _atualizar_margem(self) -> None:
        custo, venda = self.campo_custo.value(), self.campo_venda.value()
        margem = venda - custo
        percentual = (margem / venda * 100) if venda else 0.0
        situacao = "lucro" if margem >= 0 else "prejuízo"
        self.lb_margem.setText(
            f"Margem por unidade: {utils.moeda(margem)} ({percentual:.1f}%) — {situacao} "
            f"sobre o preço de venda")

    def _excluir(self) -> None:
        if QMessageBox.question(self, "Excluir produto",
                                "Desativar este produto? O histórico de vendas é preservado."
                                ) == QMessageBox.Yes:
            self.repo.excluir(self.produto_id)
            self.salvo = True
            super().accept()

    def accept(self) -> None:  # noqa: N802
        if not self.campo_nome.text().strip():
            self.aviso("Nome obrigatório", "Informe o nome do produto.")
            return
        if self.campo_venda.value() <= 0:
            self.aviso("Preço inválido", "Informe o preço de venda do produto.")
            return
        produto = self.repo.obter(self.produto_id) if self.produto_id else Produto()
        produto.nome = self.campo_nome.text().strip()
        produto.categoria = self.campo_categoria.currentText().strip() or "Geral"
        produto.sku = self.campo_sku.text().strip()
        produto.unidade = self.campo_unidade.currentText()
        produto.preco_custo = self.campo_custo.value()
        produto.preco_venda = self.campo_venda.value()
        produto.estoque_minimo = self.campo_minimo.value()
        produto.observacoes = self.campo_obs.text().strip()
        produto.ativo = 1 if self.check_ativo.isChecked() else 0
        produto.controla_validade = 1 if self.check_validade.isChecked() else 0
        if not self.produto_id:
            produto.estoque = self.campo_estoque.value()
        self.produto_id = self.repo.salvar(produto)
        # ao ligar o controle em um produto que já tinha saldo, cria o lote inicial
        if produto.controla_validade:
            from app.services import lotes

            lotes.ativar_controle(self.bd, int(self.produto_id), True)
        self.salvo = True
        super().accept()


# =====================================================================  estoque
class DialogoMovimentoEstoque(DialogoBase):
    """Entrada, saída ou ajuste de estoque com saldo antes/depois."""

    def __init__(self, janela, produto_id: int | None = None):
        super().__init__(janela, "Movimentar estoque", 560, 520)
        self.bd = janela.bd
        self.produto_id = produto_id

        cartao = Card()
        formulario = QFormLayout()
        cartao.corpo().addLayout(formulario)
        formulario.setSpacing(12)

        self.combo_produto = QComboBox()
        for produto in ProdutoRepo(self.bd).listar():
            self.combo_produto.addItem(f"{produto.nome} · saldo {produto.estoque:g}", produto.id)
        if produto_id:
            indice = self.combo_produto.findData(produto_id)
            if indice >= 0:
                self.combo_produto.setCurrentIndex(indice)
        self.combo_tipo = QComboBox()
        self.combo_tipo.addItem("Entrada (compra/recebimento)", "entrada")
        self.combo_tipo.addItem("Saída (perda, uso interno)", "saida")
        self.combo_tipo.addItem("Ajuste (contagem física)", "ajuste")
        self.campo_quantidade = QDoubleSpinBox()
        self.campo_quantidade.setRange(0, 100000)
        self.campo_quantidade.setDecimals(0)
        self.campo_quantidade.setValue(1)
        self.campo_motivo = QLineEdit()
        self.campo_motivo.setPlaceholderText("Ex.: compra do fornecedor, contagem do mês...")

        for rotulo_txt, widget in (("Produto *", self.combo_produto), ("Tipo", self.combo_tipo),
                                   ("Quantidade *", self.campo_quantidade),
                                   ("Motivo", self.campo_motivo)):
            widget.setMinimumHeight(38)
            formulario.addRow(rotulo(rotulo_txt, "Rotulo"), widget)

        # campos de lote/validade (aparecem só para produtos que controlam validade)
        self.campo_lote = QLineEdit()
        self.campo_lote.setPlaceholderText("Código do lote do fornecedor")
        self.campo_lote.setMinimumHeight(38)
        self.campo_validade = QDateEdit()
        self.campo_validade.setCalendarPopup(True)
        self.campo_validade.setDisplayFormat("dd/MM/yyyy")
        self.campo_validade.setDate(QDate.currentDate().addMonths(6))
        self.campo_validade.setMinimumHeight(38)
        self.check_sem_validade = QCheckBox("Lote sem data de validade")
        self.combo_lote_ajuste = QComboBox()
        self.combo_lote_ajuste.setMinimumHeight(38)

        self.linha_lote = QWidget()
        coluna_lote = QVBoxLayout(self.linha_lote)
        coluna_lote.setContentsMargins(0, 0, 0, 0)
        coluna_lote.setSpacing(6)
        coluna_lote.addWidget(rotulo("Lote *", "Rotulo"))
        coluna_lote.addWidget(self.campo_lote)
        coluna_lote.addWidget(rotulo("Validade", "Rotulo"))
        coluna_lote.addWidget(self.campo_validade)
        coluna_lote.addWidget(self.check_sem_validade)
        formulario.addRow(self.linha_lote)

        self.linha_ajuste = QWidget()
        coluna_ajuste = QVBoxLayout(self.linha_ajuste)
        coluna_ajuste.setContentsMargins(0, 0, 0, 0)
        coluna_ajuste.addWidget(rotulo("Lote a ajustar *", "Rotulo"))
        coluna_ajuste.addWidget(self.combo_lote_ajuste)
        formulario.addRow(self.linha_ajuste)

        self.lb_lotes = QLabel("")
        self.lb_lotes.setWordWrap(True)
        self.lb_lotes.setStyleSheet(
            f"background: #F8FAFD; border: 1px solid {theme.cor('border2')};"
            f" border-radius: 10px; padding: 10px 12px; color: {theme.cor('sub')};")
        formulario.addRow(self.lb_lotes)

        self.lb_saldo = QLabel("")
        self.lb_saldo.setStyleSheet(
            f"background: #F8FAFD; border: 1px solid {theme.cor('border2')};"
            f" border-radius: 10px; padding: 10px 12px; color: {theme.cor('sub')};")
        cartao.corpo().addWidget(self.lb_saldo)
        self.raiz.addWidget(cartao, 1)
        self.raiz.addLayout(self.rodape("Aplicar movimentação", "check"))

        self.combo_produto.currentIndexChanged.connect(self._atualizar_saldo)
        self.combo_tipo.currentIndexChanged.connect(self._atualizar_saldo)
        self.campo_quantidade.valueChanged.connect(self._atualizar_saldo)
        self.check_sem_validade.toggled.connect(
            lambda marcado: self.campo_validade.setEnabled(not marcado))
        self._atualizar_saldo()

    def _produto(self):
        identificador = self.combo_produto.currentData()
        return ProdutoRepo(self.bd).obter(int(identificador)) if identificador else None

    def _atualizar_campos_de_lote(self, produto) -> None:
        from app.services import lotes as servico_lotes

        controla = bool(produto and produto.controla_lote)
        tipo = self.combo_tipo.currentData()
        self.linha_lote.setVisible(controla and tipo == "entrada")
        self.linha_ajuste.setVisible(controla and tipo == "ajuste")
        if not controla:
            self.lb_lotes.setVisible(False)
            return
        self.lb_lotes.setVisible(True)
        if tipo == "entrada":
            self.lb_lotes.setText(
                "Produto com controle de validade: informe o lote e a validade recebidos.")
            return
        if tipo == "saida":
            self.lb_lotes.setText(
                "Produto com controle de validade: a saída consome automaticamente o lote "
                "que vence primeiro (FEFO). Unidades vencidas não são vendidas.")
            return
        # ajuste: escolhe o lote da contagem
        self.combo_lote_ajuste.clear()
        for lote in servico_lotes.listar(self.bd, int(produto.id), apenas_com_saldo=True):
            validade = utils.data_br(lote.validade) if lote.validade else "sem validade"
            self.combo_lote_ajuste.addItem(
                f"{lote.lote or '(sem código)'} · {validade} · {lote.quantidade:g} "
                f"{produto.unidade}", lote.id)
        if self.combo_lote_ajuste.count() == 0:
            self.lb_lotes.setText(
                "Nenhum lote com saldo para ajustar. Registre uma entrada primeiro.")
        else:
            self.lb_lotes.setText("Escolha o lote e informe a quantidade contada.")

    def _atualizar_saldo(self) -> None:
        produto = self._produto()
        if produto is None:
            self.lb_saldo.setText("Cadastre um produto para movimentar o estoque.")
            self.linha_lote.setVisible(False)
            self.linha_ajuste.setVisible(False)
            self.lb_lotes.setVisible(False)
            return
        self._atualizar_campos_de_lote(produto)
        tipo = self.combo_tipo.currentData()
        quantidade = self.campo_quantidade.value()
        if tipo == "entrada":
            novo, verbo = produto.estoque + quantidade, "passará a"
        elif tipo == "saida":
            novo, verbo = produto.estoque - quantidade, "passará a"
        else:
            novo, verbo = quantidade, "será ajustado para"
        alerta = "  ⚠ saldo abaixo do mínimo configurado" if novo <= produto.estoque_minimo else ""
        self.lb_saldo.setText(
            f"Saldo atual: {produto.estoque:g} {produto.unidade} → {verbo} {novo:g} "
            f"{produto.unidade}.{alerta}")

    def accept(self) -> None:  # noqa: N802
        produto = self._produto()
        if produto is None:
            self.aviso("Produto obrigatório", "Escolha o produto que será movimentado.")
            return
        tipo = self.combo_tipo.currentData()
        quantidade = self.campo_quantidade.value()
        if tipo in ("entrada", "saida") and quantidade <= 0:
            self.aviso("Quantidade inválida", "Informe uma quantidade maior que zero.")
            return
        if produto.controla_lote and tipo == "entrada" and not self.campo_lote.text().strip():
            self.aviso("Lote obrigatório",
                       "Este produto controla validade: informe o código do lote recebido.")
            return
        validade = ""
        if produto.controla_lote and tipo == "entrada" and not self.check_sem_validade.isChecked():
            validade = self.campo_validade.date().toString("yyyy-MM-dd")
        lote_id = (self.combo_lote_ajuste.currentData()
                   if produto.controla_lote and tipo == "ajuste" else None)
        if produto.controla_lote and tipo == "ajuste" and not lote_id:
            self.aviso("Lote obrigatório", "Escolha o lote que será ajustado.")
            return
        try:
            EstoqueRepo(self.bd).movimentar(
                int(produto.id), tipo, quantidade,
                self.campo_motivo.text().strip() or self.combo_tipo.currentText(),
                self.janela.usuario.get("nome", "sistema") if self.janela else "sistema",
                lote=self.campo_lote.text().strip(), validade=validade,
                lote_id=int(lote_id) if lote_id else None)
        except ValueError as erro:
            self.aviso("Não foi possível movimentar", str(erro))
            return
        self.salvo = True
        super().accept()


# =====================================================================  lotes e validade
class DialogoCarrinhosSuspensos(DialogoBase):
    """Vendas suspensas: escolher uma para retomar ou descartar."""

    def __init__(self, janela):
        super().__init__(janela, "Vendas suspensas", 760, 560)
        self.bd = janela.bd
        self.carrinho: dict | None = None

        cartao = Card()
        cabecalho = CabecalhoCard(
            "Vendas suspensas", "Carrinhos guardados no balcão para retomar depois")
        self.lb_total = QLabel("")
        self.lb_total.setObjectName("SubTitulo")
        cabecalho.adicionar(self.lb_total)
        cartao.corpo().addWidget(cabecalho)

        self.tabela = QTableWidget(0, 4)
        self.tabela.setHorizontalHeaderLabels(["QUANDO", "IDENTIFICAÇÃO", "ITENS", "TOTAL"])
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setShowGrid(False)
        self.tabela.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabela.setSelectionMode(QTableWidget.SingleSelection)
        self.tabela.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tabela.verticalHeader().setDefaultSectionSize(44)
        self.tabela.itemDoubleClicked.connect(lambda _: self._retomar())
        cartao.corpo().addWidget(self.tabela, 1)

        self.lb_itens = QLabel("")
        self.lb_itens.setWordWrap(True)
        self.lb_itens.setObjectName("SubTitulo")
        self.tabela.itemSelectionChanged.connect(self._mostrar_itens)
        cartao.corpo().addWidget(self.lb_itens)
        self.raiz.addWidget(cartao, 1)

        rodape = QHBoxLayout()
        retomar = botao_primario("Retomar venda", "upload")
        retomar.clicked.connect(self._retomar)
        descartar = botao("Descartar", "trash", "Perigo")
        descartar.clicked.connect(self._descartar)
        rodape.addWidget(retomar)
        rodape.addWidget(descartar)
        rodape.addStretch(1)
        fechar = botao("Fechar")
        fechar.clicked.connect(self.reject)
        rodape.addWidget(fechar)
        self.raiz.addLayout(rodape)

        self._lista: list[dict] = []
        self._recarregar()

    def _recarregar(self) -> None:
        from app.db.repositories import CarrinhoRepo

        self._lista = CarrinhoRepo(self.bd).listar()
        self.lb_total.setText(f"{len(self._lista)} carrinho(s) guardado(s)")
        self.tabela.setRowCount(0)
        for registro in self._lista:
            linha = self.tabela.rowCount()
            self.tabela.insertRow(linha)
            self.tabela.setItem(linha, 0, QTableWidgetItem(
                utils.data_br(registro["criado_em"]) + " " +
                utils.hora_br(registro["criado_em"])))
            self.tabela.setItem(linha, 1, QTableWidgetItem(
                registro["descricao"] or registro["cliente_nome"]))
            self.tabela.setItem(linha, 2, QTableWidgetItem(str(registro["linhas_carrinho"])))
            self.tabela.setItem(linha, 3, QTableWidgetItem(utils.moeda(registro["total"])))
        if self._lista:
            self.tabela.selectRow(0)
        else:
            self.lb_itens.setText("Nenhuma venda suspensa no momento.")

    def _selecionado(self) -> dict | None:
        linha = self.tabela.currentRow()
        if 0 <= linha < len(self._lista):
            return self._lista[linha]
        return None

    def _mostrar_itens(self) -> None:
        from app.db.repositories import CarrinhoRepo

        registro = self._selecionado()
        if registro is None:
            return
        itens = CarrinhoRepo(self.bd).desserializar(registro["itens"])
        self.lb_itens.setText("Itens: " + ", ".join(
            f"{item.descricao} x{item.quantidade:g}" for item in itens))

    def _retomar(self) -> None:
        from app.db.repositories import CarrinhoRepo

        registro = self._selecionado()
        if registro is None:
            QMessageBox.information(self, "Selecione um carrinho",
                                    "Escolha a venda suspensa que será retomada.")
            return
        self.carrinho = CarrinhoRepo(self.bd).obter(int(registro["id"]))
        self.salvo = True
        super().accept()

    def _descartar(self) -> None:
        from app.db.repositories import CarrinhoRepo

        registro = self._selecionado()
        if registro is None:
            return
        if QMessageBox.question(
                self, "Descartar carrinho",
                f"Descartar o carrinho \"{registro['descricao'] or registro['cliente_nome']}\" "
                f"de {utils.moeda(registro['total'])}?") != QMessageBox.Yes:
            return
        CarrinhoRepo(self.bd).remover(int(registro["id"]))
        self._recarregar()


# =====================================================================  lotes e validade
class DialogoLotes(DialogoBase):
    """Lotes e validade de um produto: conferência, ajuste e baixa de vencidos."""

    def __init__(self, janela, produto_id: int):
        from app.services import lotes as servico_lotes

        super().__init__(janela, "Lotes e validade", 840, 640)
        self.bd = janela.bd
        self.produto_id = int(produto_id)
        self.produto = ProdutoRepo(self.bd).obter(self.produto_id)
        if self.produto is None:
            raise ValueError("Produto não encontrado.")
        self.setWindowTitle(f"Lotes e validade — {self.produto.nome}")

        cartao = Card()
        coluna = cartao.corpo()
        cabecalho = QHBoxLayout()
        coluna_titulo = QVBoxLayout()
        coluna_titulo.setSpacing(2)
        coluna_titulo.addWidget(rotulo(self.produto.nome, "TituloCard"))
        coluna_titulo.addWidget(rotulo(
            f"Saldo atual {self.produto.estoque:g} {self.produto.unidade}"
            + ("" if self.produto.controla_lote else "  ·  produto sem controle de validade"),
            "SubTitulo"))
        cabecalho.addLayout(coluna_titulo)
        cabecalho.addStretch(1)
        coluna.addLayout(cabecalho)
        coluna.addWidget(Divisor())

        self.tabela = QTableWidget(0, 5)
        self.tabela.setHorizontalHeaderLabels(
            ["LOTE", "VALIDADE", "DIAS", "QUANTIDADE", "SITUAÇÃO"])
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setShowGrid(False)
        self.tabela.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabela.setSelectionMode(QTableWidget.SingleSelection)
        self.tabela.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tabela.verticalHeader().setDefaultSectionSize(44)
        coluna.addWidget(self.tabela, 1)

        self.lb_resumo = QLabel("")
        self.lb_resumo.setWordWrap(True)
        self.lb_resumo.setStyleSheet(f"color: {theme.cor('sub')};")
        coluna.addWidget(self.lb_resumo)
        self.raiz.addWidget(cartao, 1)

        rodape = QHBoxLayout()
        b_entrada = botao("Entrada de lote", "plus")
        b_entrada.clicked.connect(self._entrada)
        b_ajuste = botao("Ajustar lote selecionado", "edit")
        b_ajuste.clicked.connect(self._ajustar)
        self.b_baixa = botao("Dar baixa nos vencidos", "trash", "Perigo")
        self.b_baixa.clicked.connect(self._dar_baixa)
        rodape.addWidget(b_entrada)
        rodape.addWidget(b_ajuste)
        rodape.addWidget(self.b_baixa)
        rodape.addStretch(1)
        fechar = botao_primario("Fechar", "check")
        fechar.clicked.connect(self.accept)
        rodape.addWidget(fechar)
        self.raiz.addLayout(rodape)

        self._recarregar()

    def _recarregar(self) -> None:
        from app.services import lotes as servico_lotes

        lotes = servico_lotes.listar(self.bd, self.produto_id)
        config = regras_pdv.configuracao(self.bd)
        self.tabela.setRowCount(0)
        for lote in lotes:
            linha = self.tabela.rowCount()
            self.tabela.insertRow(linha)
            self.tabela.setItem(linha, 0, QTableWidgetItem(lote.lote or "(sem código)"))
            self.tabela.setItem(linha, 1, QTableWidgetItem(
                utils.data_br(lote.validade) if lote.validade else "sem validade"))
            dias = lote.dias_para_vencer()
            self.tabela.setItem(linha, 2, QTableWidgetItem("—" if dias is None else str(dias)))
            self.tabela.setItem(linha, 3, QTableWidgetItem(
                f"{lote.quantidade:g} {self.produto.unidade}"))
            situacao = lote.situacao(alerta_dias=config.validade_dias)
            cor, fundo = self._cores_situacao(situacao)
            self.tabela.setCellWidget(linha, 4, Chip(situacao.capitalize(), cor, fundo))

        valido = servico_lotes.disponivel_valido(self.bd, self.produto_id)
        vencido = servico_lotes.disponivel_vencido(self.bd, self.produto_id)
        conferencia = servico_lotes.conferir_saldo(self.bd, self.produto_id)
        self.lb_resumo.setText(
            f"Disponível válido: {valido:g} {self.produto.unidade}"
            + (f"  ·  Vencido: {vencido:g} {self.produto.unidade}" if vencido else "")
            + ("" if conferencia["confere"]
               else f"  ·  ⚠ soma dos lotes ({conferencia['lotes']:g}) difere do saldo "
                    f"({conferencia['estoque']:g})"))
        self.b_baixa.setEnabled(vencido > 0)

    @staticmethod
    def _cores_situacao(situacao: str) -> tuple[str, str]:
        return {
            "vencido": (theme.cor("red"), theme.cor("red_l")),
            "vence em breve": (theme.cor("amber"), theme.cor("amber_l")),
            "sem validade": (theme.cor("sub"), theme.cor("border2")),
        }.get(situacao, (theme.cor("green"), theme.cor("green_l")))

    def _entrada(self) -> None:
        dialogo = DialogoMovimentoEstoque(self.janela, self.produto_id)
        dialogo.combo_tipo.setCurrentIndex(dialogo.combo_tipo.findData("entrada"))
        if dialogo.exec() == QDialog.Accepted:
            self.salvo = True
            self.produto = ProdutoRepo(self.bd).obter(self.produto_id)
            self._recarregar()

    def _ajustar(self) -> None:
        from app.services import lotes as servico_lotes

        linha = self.tabela.currentRow()
        lotes = servico_lotes.listar(self.bd, self.produto_id)
        if not (0 <= linha < len(lotes)):
            self.aviso("Selecione um lote", "Escolha o lote que será ajustado.")
            return
        lote = lotes[linha]
        quantidade, ok = QInputDialog.getDouble(
            self, "Ajustar lote",
            f"Quantidade contada para o lote {lote.lote or '(sem código)'} "
            f"({utils.data_br(lote.validade) if lote.validade else 'sem validade'}):",
            float(lote.quantidade), 0, 1_000_000, 0)
        if not ok:
            return
        try:
            servico_lotes.ajustar(self.bd, self.produto_id, int(lote.id), quantidade,
                                  "Ajuste de contagem",
                                  self.janela.usuario.get("nome", "sistema"))
        except ValueError as erro:
            self.aviso("Não foi possível ajustar", str(erro))
            return
        self.salvo = True
        self.produto = ProdutoRepo(self.bd).obter(self.produto_id)
        self._recarregar()

    def _dar_baixa(self) -> None:
        from app.services import lotes as servico_lotes

        vencidos = servico_lotes.disponivel_vencido(self.bd, self.produto_id)
        resposta = QMessageBox.question(
            self, "Dar baixa nos vencidos",
            f"{vencidos:g} {self.produto.unidade} vencidas serão zeradas e registradas "
            f"como perda.\n\nConfirmar?")
        if resposta != QMessageBox.Yes:
            return
        resultado = servico_lotes.dar_baixa_vencidos(
            self.bd, self.produto_id, "Perda por vencimento",
            self.janela.usuario.get("nome", "sistema"))
        QMessageBox.information(
            self, "Baixa registrada",
            f"{resultado['lotes']} lote(s) e {resultado['unidades']:g} unidade(s) baixadas.")
        self.salvo = True
        self.produto = ProdutoRepo(self.bd).obter(self.produto_id)
        self._recarregar()
