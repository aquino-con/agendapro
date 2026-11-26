# -*- coding: utf-8 -*-
"""Clientes: lista, busca e ficha completa com histórico."""
from __future__ import annotations

from datetime import date, datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QFileDialog, QHBoxLayout, QLabel, QMessageBox, QVBoxLayout, QWidget,
)

from app import config, utils
from app.db.repositories import AgendamentoRepo, ClienteRepo, FinanceiroRepo
from app.services import backup
from app.ui import icons, theme
from app.ui.dialogs import DialogoAgendamento, DialogoCliente
from app.ui.pagina import Pagina
from app.ui.widgets import (
    Avatar, Card, CabecalhoCard, Chip, ChipStatus, Divisor, botao, campo_busca, item,
    limpar_layout, tabela,
)


class PaginaClientes(Pagina):
    titulo = "Clientes"
    subtitulo = ""
    acao_principal = "Novo cliente"
    icone_acao = "plus"

    def __init__(self, janela, pai: QWidget | None = None):
        super().__init__(janela, pai)
        self.repo = ClienteRepo(self.bd)
        self.agendamentos = AgendamentoRepo(self.bd)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(24, 20, 24, 20)
        raiz.setSpacing(14)

        barra = QHBoxLayout()
        barra.setSpacing(8)
        self.busca = campo_busca("Buscar por nome, telefone ou e-mail...", 360)
        self.busca.textChanged.connect(lambda _: self.atualizar())
        barra.addWidget(self.busca)
        self.chip_aniversariantes = botao("Aniversariantes do mês", "calendar")
        self.chip_aniversariantes.setCheckable(True)
        self.chip_aniversariantes.clicked.connect(self._alternar_aniversariantes)
        barra.addWidget(self.chip_aniversariantes)
        barra.addStretch(1)
        exportar = botao("Exportar CSV", "download")
        exportar.clicked.connect(self._exportar)
        barra.addWidget(exportar)
        raiz.addLayout(barra)

        corpo = QHBoxLayout()
        corpo.setSpacing(16)

        cartao = Card()
        cabecalho = CabecalhoCard("Lista de clientes", "Ordenado por nome")
        self.lb_total = QLabel("")
        self.lb_total.setObjectName("SubTitulo")
        cabecalho.adicionar(self.lb_total)
        cartao.corpo().addWidget(cabecalho)
        self.tabela = tabela(
            ["CLIENTE", "CONTATO", "ÚLTIMO ATEND.", "TOTAL GASTO", "ETIQUETAS"],
            [220, 150, 125, 110, 115])
        self.tabela.itemSelectionChanged.connect(self._mostrar_ficha)
        self.tabela.doubleClicked.connect(lambda _: self._editar())
        cartao.corpo().addWidget(self.tabela, 1)
        botao_barra = QHBoxLayout()
        botao_barra.addStretch(1)
        self.botao_editar = botao("Editar cliente", "edit")
        self.botao_editar.clicked.connect(self._editar)
        botao_barra.addWidget(self.botao_editar)
        self.botao_agendar = botao("Agendar", "calendar")
        self.botao_agendar.clicked.connect(self._agendar)
        botao_barra.addWidget(self.botao_agendar)
        cartao.corpo().addLayout(botao_barra)
        corpo.addWidget(cartao, 1)

        self.painel = Card()
        self.painel.setFixedWidth(340)
        corpo.addWidget(self.painel)
        raiz.addLayout(corpo, 1)

        self.mostrar_aniversariantes = False
        self._clientes: list = []
        self._atualizar_ficha_vazia()

    # ------------------------------------------------------------ dados
    def atualizar(self) -> None:
        if self.mostrar_aniversariantes:
            self._clientes = self.repo.aniversariantes(date.today().month)
        else:
            self._clientes = self.repo.listar(self.busca.text().strip(), limite=1000)

        self.subtitulo = f"{len(self._clientes)} cliente(s) exibido(s)"
        self.janela.superior.definir(self.titulo, self.subtitulo, self.acao_principal, self.icone_acao)
        self.lb_total.setText(self.subtitulo)

        self.tabela.setRowCount(0)
        for cliente in self._clientes:
            estatisticas = self.repo.estatisticas(cliente.id or 0)
            linha = self.tabela.rowCount()
            self.tabela.insertRow(linha)
            self.tabela.setItem(linha, 0, item(cliente.nome, True))
            self.tabela.setItem(linha, 1, item(
                f"{utils.telefone_formatado(cliente.telefone)}\n{cliente.email or ''}".strip()))
            self.tabela.setItem(linha, 2, item(
                utils.data_br(estatisticas["ultimo"]) if estatisticas["ultimo"] else "—"))
            self.tabela.setItem(linha, 3, item(utils.moeda(estatisticas["total"]), True,
                                               alinhamento=Qt.AlignRight | Qt.AlignVCenter))
            etiquetas = [t.strip() for t in (cliente.tags or "").split(",") if t.strip()]
            self.tabela.setCellWidget(linha, 4, Chip(etiquetas[0] if etiquetas else "Cliente",
                                                     theme.cor("purple") if etiquetas else theme.cor("sub"),
                                                     theme.cor("purple_l") if etiquetas else theme.cor("border2"),
                                                     False))
            self.tabela.item(linha, 0).setData(Qt.UserRole, cliente.id)
        if self._clientes:
            self.tabela.selectRow(0)
        else:
            self._atualizar_ficha_vazia()

    def _cliente_selecionado(self):
        linha = self.tabela.currentRow()
        if linha < 0:
            return None
        celula = self.tabela.item(linha, 0)
        if celula is None:
            return None
        return self.repo.obter(int(celula.data(Qt.UserRole)))

    # ------------------------------------------------------------ ficha
    def _limpar_painel(self) -> None:
        limpar_layout(self.painel.corpo())

    def _limpar_layout(self, layout) -> None:
        limpar_layout(layout)

    def _atualizar_ficha_vazia(self) -> None:
        self._limpar_painel()
        coluna = self.painel.corpo()
        coluna.addWidget(CabecalhoCard("Ficha do cliente", "Selecione um cliente na lista"))
        coluna.addWidget(Divisor())
        coluna.addStretch(1)
        aviso = QLabel("Nenhum cliente selecionado.")
        aviso.setObjectName("SubTitulo")
        aviso.setAlignment(Qt.AlignCenter)
        coluna.addWidget(aviso)
        coluna.addStretch(1)

    def _mostrar_ficha(self) -> None:
        cliente = self._cliente_selecionado()
        if cliente is None:
            self._atualizar_ficha_vazia()
            return
        self._limpar_painel()
        coluna = self.painel.corpo()
        coluna.addWidget(CabecalhoCard("Ficha do cliente", "Histórico completo"))
        coluna.addWidget(Divisor())

        avatar = Avatar(cliente.iniciais, theme.cor("purple"), theme.cor("purple_l"), 64)
        avatar.setAlignment(Qt.AlignCenter)
        coluna.addWidget(avatar, 0, Qt.AlignHCenter)
        nome = QLabel(cliente.nome)
        nome.setStyleSheet("font-size: 16px; font-weight: 700;")
        nome.setAlignment(Qt.AlignCenter)
        coluna.addWidget(nome)
        etiquetas = [t.strip() for t in (cliente.tags or "").split(",") if t.strip()]
        if etiquetas:
            chip = Chip(etiquetas[0], theme.cor("purple"), theme.cor("purple_l"))
            coluna.addWidget(chip, 0, Qt.AlignHCenter)
        contato = QLabel(f"{utils.telefone_formatado(cliente.telefone)}\n{cliente.email or ''}".strip())
        contato.setObjectName("SubTitulo")
        contato.setAlignment(Qt.AlignCenter)
        coluna.addWidget(contato)

        estatisticas = self.repo.estatisticas(cliente.id or 0)
        cartoes = QHBoxLayout()
        for valor, texto in ((str(estatisticas["atendimentos"]), "Atendimentos"),
                             (utils.moeda(estatisticas["total"]), "Total gasto"),
                             (utils.moeda(estatisticas["ticket_medio"]), "Ticket médio")):
            caixa = QLabel(f"{valor}\n{texto}")
            caixa.setAlignment(Qt.AlignCenter)
            caixa.setStyleSheet(
                f"background: #F8FAFD; border: 1px solid {theme.cor('border2')};"
                f" border-radius: 10px; padding: 8px; font-size: 11px; color: {theme.cor('sub')};")
            cartoes.addWidget(caixa)
        coluna.addLayout(cartoes)
        coluna.addWidget(Divisor())

        titulo = QLabel("Histórico de atendimentos")
        titulo.setObjectName("TituloCard")
        coluna.addWidget(titulo)
        historico = self.repo.historico(cliente.id or 0, 6)
        if not historico:
            vazio = QLabel("Nenhum atendimento registrado ainda.")
            vazio.setObjectName("SubTitulo")
            coluna.addWidget(vazio)
        for registro in historico:
            linha = QHBoxLayout()
            barra = QLabel()
            barra.setFixedSize(4, 34)
            cor = registro.servico_cor or theme.cor("primary")
            barra.setStyleSheet(f"background: {cor}; border-radius: 2px;")
            linha.addWidget(barra)
            textos = QVBoxLayout()
            textos.setSpacing(0)
            servico = QLabel(registro.servico_nome or "Atendimento")
            servico.setStyleSheet("font-weight: 600;")
            quando = QLabel(f"{utils.data_br(registro.inicio)} · {utils.hora_br(registro.inicio)}")
            quando.setObjectName("SubTitulo")
            textos.addWidget(servico)
            textos.addWidget(quando)
            linha.addLayout(textos, 1)
            valor = QLabel(utils.moeda(registro.valor_liquido))
            valor.setStyleSheet("font-weight: 700;")
            linha.addWidget(valor)
            coluna.addLayout(linha)
        coluna.addStretch(1)

    # ------------------------------------------------------------ ações
    def _alternar_aniversariantes(self) -> None:
        self.mostrar_aniversariantes = self.chip_aniversariantes.isChecked()
        self.atualizar()

    def _editar(self) -> None:
        cliente = self._cliente_selecionado()
        if cliente is None:
            QMessageBox.information(self, "Selecione um cliente",
                                    "Escolha um cliente na lista para editar.")
            return
        dialogo = DialogoCliente(self.janela, cliente.id)
        if dialogo.exec() == QDialog.Accepted:
            self.janela.atualizar_tudo()

    def _agendar(self) -> None:
        cliente = self._cliente_selecionado()
        if cliente is None:
            QMessageBox.information(self, "Selecione um cliente",
                                    "Escolha um cliente na lista para agendar.")
            return
        dialogo = DialogoAgendamento(self.janela)
        indice = dialogo.combo_cliente.findData(cliente.id)
        if indice >= 0:
            dialogo.combo_cliente.setCurrentIndex(indice)
        if dialogo.exec() == QDialog.Accepted:
            self.janela.atualizar_tudo()

    def _exportar(self) -> None:
        caminho, _ = QFileDialog.getSaveFileName(
            self, "Exportar clientes", str(config.DATA_DIR / "clientes.csv"), "CSV (*.csv)")
        if not caminho:
            return
        linhas = []
        for cliente in self._clientes:
            estatisticas = self.repo.estatisticas(cliente.id or 0)
            linhas.append({
                "Nome": cliente.nome,
                "Telefone": utils.telefone_formatado(cliente.telefone),
                "E-mail": cliente.email or "",
                "Nascimento": utils.data_br(cliente.nascimento) if cliente.nascimento else "",
                "Etiquetas": cliente.tags or "",
                "Atendimentos": estatisticas["atendimentos"],
                "Total gasto": f"{estatisticas['total']:.2f}".replace(".", ","),
                "Último atendimento": utils.data_br(estatisticas["ultimo"]) if estatisticas["ultimo"] else "",
            })
        backup.exportar_csv(linhas, caminho)
        QMessageBox.information(self, "Exportação concluída",
                                f"{len(linhas)} cliente(s) exportado(s) para:\n{caminho}")

    def executar_acao_principal(self) -> None:
        dialogo = DialogoCliente(self.janela)
        if dialogo.exec() == QDialog.Accepted:
            self.janela.atualizar_tudo()
