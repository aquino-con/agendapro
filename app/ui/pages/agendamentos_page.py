# -*- coding: utf-8 -*-
"""Lista de agendamentos com filtros, status e exportação."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton,
    QVBoxLayout, QWidget,
)

from app import config, utils
from app.db.repositories import AgendamentoRepo, ProfissionalRepo
from app.domain import agenda as regras
from app.ui import icons, theme
from app.ui.dialogs import DialogoAgendamento
from app.ui.pagina import Pagina
from app.ui.widgets import (
    Card, CabecalhoCard, Chip, ChipStatus, Divisor, botao, botao_primario, campo_busca, item, tabela,
)


class PaginaAgendamentos(Pagina):
    titulo = "Agendamentos"
    subtitulo = ""
    acao_principal = "Novo agendamento"
    icone_acao = "plus"

    def __init__(self, janela, pai: QWidget | None = None):
        super().__init__(janela, pai)
        self.repo = AgendamentoRepo(self.bd)
        self.inicio = date.today() - timedelta(days=7)
        self.fim = date.today() + timedelta(days=21)
        self.status_filtro: str | None = None

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(24, 20, 24, 20)
        raiz.setSpacing(14)

        # ------------------------------------------------------------ filtros
        barra = QHBoxLayout()
        barra.setSpacing(8)
        self.busca = campo_busca("Buscar por cliente ou serviço...", 300)
        self.busca.textChanged.connect(lambda _: self.atualizar())
        barra.addWidget(self.busca)
        barra.addStretch(1)

        self.combo_prof = QComboBox()
        self.combo_prof.setMinimumWidth(180)
        self.combo_prof.currentIndexChanged.connect(lambda _: self.atualizar())
        barra.addWidget(self.combo_prof)

        exportar = botao("Exportar CSV", "download")
        exportar.clicked.connect(self._exportar)
        barra.addWidget(exportar)

        imprimir = botao("Imprimir recibo", "printer")
        imprimir.setToolTip("Imprime o recibo do agendamento selecionado")
        imprimir.clicked.connect(self._imprimir_recibo)
        barra.addWidget(imprimir)
        raiz.addLayout(barra)

        # segunda linha: filtros por situação (não competem por espaço com a busca)
        barra_status = QHBoxLayout()
        barra_status.setSpacing(8)
        self.chips: dict[str | None, QPushButton] = {}
        for chave, texto in [(None, "Todos")] + config.STATUS_AGENDAMENTO:
            b = QPushButton(texto)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setMinimumHeight(34)
            b.clicked.connect(lambda _, c=chave: self._filtrar_status(c))
            self.chips[chave] = b
            barra_status.addWidget(b)
        barra_status.addStretch(1)
        raiz.addLayout(barra_status)

        # ------------------------------------------------------------ tabela
        cartao = Card()
        cabecalho = CabecalhoCard("Agendamentos do período", "")
        self.lb_resumo = QLabel("")
        self.lb_resumo.setObjectName("SubTitulo")
        cabecalho.adicionar(self.lb_resumo)
        self.btn_anterior = botao("", "chevron-left")
        self.btn_anterior.setFixedWidth(40)
        self.btn_anterior.clicked.connect(lambda: self._deslocar(-30))
        self.btn_proximo = botao("", "chevron-right")
        self.btn_proximo.setFixedWidth(40)
        self.btn_proximo.clicked.connect(lambda: self._deslocar(30))
        cabecalho.adicionar(self.btn_anterior)
        cabecalho.adicionar(self.btn_proximo)
        cartao.corpo().addWidget(cabecalho)

        self.tabela = tabela(
            ["DATA / HORA", "CLIENTE", "SERVIÇO", "PROFISSIONAL", "VALOR", "STATUS", ""],
            [140, 240, 200, 160, 110, 150, 60])
        self.tabela.doubleClicked.connect(self._editar_linha)
        cartao.corpo().addWidget(self.tabela, 1)
        raiz.addWidget(cartao, 1)

        self._selecionado_chip = None
        self._sincronizar_profissionais()

    # ------------------------------------------------------------ filtros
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

    def _filtrar_status(self, chave: str | None) -> None:
        self.status_filtro = chave
        self.atualizar()

    def _deslocar(self, dias: int) -> None:
        self.inicio += timedelta(days=dias)
        self.fim += timedelta(days=dias)
        self.atualizar()

    def _estilo_chip(self, botao_chip: QPushButton, ativo: bool) -> None:
        if ativo:
            botao_chip.setStyleSheet(
                f"QPushButton {{ background: {theme.cor('primary_l')}; color: {theme.cor('primary')};"
                f" border: 1px solid {theme.cor('primary_l')}; border-radius: 18px;"
                f" padding: 0 14px; font-weight: 700; }}")
        else:
            botao_chip.setStyleSheet(
                f"QPushButton {{ background: {theme.cor('card')}; color: {theme.cor('sub')};"
                f" border: 1px solid {theme.cor('border')}; border-radius: 18px;"
                f" padding: 0 14px; font-weight: 500; }}")

    # ------------------------------------------------------------ dados
    def atualizar(self) -> None:
        self._sincronizar_profissionais()
        for chave, botao_chip in self.chips.items():
            self._estilo_chip(botao_chip, chave == self.status_filtro)

        profissional_id = self.combo_prof.currentData()
        status = [self.status_filtro] if self.status_filtro else None
        registros = self.repo.listar_periodo(
            self.inicio, self.fim, int(profissional_id) if profissional_id else None,
            status, self.busca.text().strip())

        self.subtitulo = (f"{len(registros)} registro(s) · "
                          f"{utils.data_br(self.inicio)} a {utils.data_br(self.fim)}")
        self.janela.superior.definir(self.titulo, self.subtitulo, self.acao_principal, self.icone_acao)
        self.lb_resumo.setText(self.subtitulo)

        self.tabela.setRowCount(0)
        for agendamento in registros:
            linha = self.tabela.rowCount()
            self.tabela.insertRow(linha)
            self.tabela.setItem(linha, 0, item(
                f"{utils.data_curta(agendamento.inicio)} · {utils.hora_br(agendamento.inicio)}",
                True))
            self.tabela.setItem(linha, 1, item(agendamento.cliente_nome))
            self.tabela.setItem(linha, 2, item(agendamento.servico_nome or "Atendimento"))
            self.tabela.setItem(linha, 3, item(agendamento.profissional_nome))
            self.tabela.setItem(linha, 4, item(utils.moeda(agendamento.valor_liquido), True,
                                               alinhamento=Qt.AlignRight | Qt.AlignVCenter))
            self.tabela.setCellWidget(linha, 5, ChipStatus(agendamento.status))
            acoes = QLabel()
            acoes.setPixmap(icons.pixmap("chevron-right", theme.cor("muted"), 16))
            acoes.setAlignment(Qt.AlignCenter)
            acoes.setToolTip("Duplo clique para editar")
            self.tabela.setCellWidget(linha, 6, acoes)
            self.tabela.item(linha, 0).setData(Qt.UserRole, agendamento.id)

    # ------------------------------------------------------------ ações
    def _linha_selecionada(self) -> int | None:
        linha = self.tabela.currentRow()
        if linha < 0:
            return None
        celula = self.tabela.item(linha, 0)
        return celula.data(Qt.UserRole) if celula else None

    def _editar_linha(self) -> None:
        identificador = self._linha_selecionada()
        if identificador:
            dialogo = DialogoAgendamento(self.janela, agendamento_id=int(identificador))
            if dialogo.exec() == QDialog.Accepted:
                self.janela.atualizar_tudo()

    def executar_acao_principal(self) -> None:
        dialogo = DialogoAgendamento(self.janela, dia=date.today())
        if dialogo.exec() == QDialog.Accepted:
            self.janela.atualizar_tudo()

    def _imprimir_recibo(self) -> None:
        """Imprime (ou salva em PDF) o recibo do agendamento selecionado."""
        from app.services import impressao

        identificador = self._linha_selecionada()
        if not identificador:
            QMessageBox.information(self, "Selecione um agendamento",
                                    "Escolha uma linha da tabela para imprimir o recibo.")
            return
        try:
            html, agendamento = impressao.recibo_do_agendamento(self.bd, int(identificador))
        except ValueError as erro:
            QMessageBox.warning(self, "Recibo indisponível", str(erro))
            return
        try:
            if impressao.imprimir(self.janela, html, f"Recibo — {agendamento.cliente_nome}"):
                self.janela.barra_status.showMessage("Recibo enviado para a impressora.", 6000)
        except Exception as erro:  # noqa: BLE001
            resposta = QMessageBox.question(
                self, "Não foi possível imprimir",
                f"{erro}\n\nDeseja salvar o recibo em PDF?")
            if resposta == QMessageBox.Yes:
                self._salvar_recibo_pdf(html, agendamento)

    def _salvar_recibo_pdf(self, html: str, agendamento) -> None:
        from pathlib import Path

        from app.services import impressao

        sugestao = f"recibo_{agendamento.cliente_nome.split()[0].lower()}_{agendamento.id}.pdf"
        caminho, _ = QFileDialog.getSaveFileName(
            self, "Salvar recibo em PDF", str(Path.home() / sugestao), "PDF (*.pdf)")
        if caminho:
            impressao.salvar_pdf(html, caminho)
            self.janela.barra_status.showMessage(f"Recibo salvo em {caminho}", 8000)

    def _exportar(self) -> None:
        caminho, _ = QFileDialog.getSaveFileName(
            self, "Exportar agendamentos", str(config.DATA_DIR / "agendamentos.csv"),
            "CSV (*.csv)")
        if not caminho:
            return
        profissional_id = self.combo_prof.currentData()
        registros = self.repo.listar_periodo(
            self.inicio, self.fim, int(profissional_id) if profissional_id else None,
            [self.status_filtro] if self.status_filtro else None, self.busca.text().strip())
        linhas = [{
            "Data": utils.data_br(r.inicio),
            "Hora": utils.hora_br(r.inicio),
            "Cliente": r.cliente_nome,
            "Telefone": r.cliente_telefone or "",
            "Serviço": r.servico_nome or "",
            "Profissional": r.profissional_nome,
            "Duração (min)": r.duracao_min,
            "Valor": f"{r.valor_liquido:.2f}".replace(".", ","),
            "Status": r.status,
            "Observações": r.observacoes or "",
        } for r in registros]
        from app.services import backup

        backup.exportar_csv(linhas, caminho)
        QMessageBox.information(self, "Exportação concluída",
                                f"{len(linhas)} registro(s) exportado(s) para:\n{caminho}")
