# -*- coding: utf-8 -*-
"""Janela principal: barra lateral, barra superior e pilha de telas."""
from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QSize, QThreadPool, Qt, QTimer, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QMainWindow, QMenu, QPushButton, QStackedWidget,
    QStatusBar, QVBoxLayout, QWidget,
)

from app import config, utils
from app.db.repositories import LembreteRepo, SyncRepo
from app.db.connection import Banco, banco as banco_padrao
from app.services import integracoes, rotinas
from app.ui import icons, theme
from app.ui.agendador import Agendador
from app.ui.widgets import Chip, Divisor, sombra

MENU = [
    ("dashboard", "grid", "Dashboard"),
    ("agenda", "calendar", "Agenda"),
    ("agendamentos", "list", "Agendamentos"),
    ("clientes", "users", "Clientes"),
    ("servicos", "tag", "Serviços"),
    ("produtos", "box", "Produtos e PDV"),
    ("profissionais", "shield", "Profissionais"),
    ("financeiro", "money", "Financeiro"),
    ("comissoes", "percent", "Comissões"),
    ("relatorios", "chart", "Relatórios"),
    ("configuracoes", "gear", "Configurações"),
]


class BotaoMenu(QPushButton):
    def __init__(self, chave: str, icone: str, texto: str, pai: QWidget | None = None):
        super().__init__("  " + texto, pai)
        self.chave = chave
        self.icone = icone
        self.setObjectName("Nav")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(42)
        self.setIconSize(QSize(18, 18))
        self._atualizar_icone(False)

    def _atualizar_icone(self, ativo: bool) -> None:
        cor = theme.cor("primary") if ativo else theme.cor("sub")
        self.setIcon(icons.icone(self.icone, cor, 18))

    def setChecked(self, ativo: bool) -> None:  # noqa: N802
        super().setChecked(ativo)
        self._atualizar_icone(ativo)


class BarraLateral(QFrame):
    """Menu lateral claro, com status de sincronização sempre visível."""

    navegou = Signal(str)
    sair = Signal()

    def __init__(self, janela, pai: QWidget | None = None):
        super().__init__(pai)
        self.janela = janela
        self.setFixedWidth(240)
        self.setStyleSheet(
            f"QFrame {{ background: {theme.cor('card')};"
            f" border-right: 1px solid {theme.cor('border')}; }}")
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(12, 18, 12, 16)
        coluna.setSpacing(4)

        # marca
        marca = QWidget()
        linha = QHBoxLayout(marca)
        linha.setContentsMargins(8, 0, 8, 12)
        linha.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(icons.logo_pixmap(38))
        linha.addWidget(logo)
        textos = QVBoxLayout()
        textos.setSpacing(0)
        titulo = QLabel(config.APP_NAME)
        titulo.setStyleSheet("font-size: 17px; font-weight: 700; letter-spacing: -0.2px;")
        slogan = QLabel(config.APP_SLOGAN)
        slogan.setObjectName("SubTitulo")
        slogan.setStyleSheet(f"color: {theme.cor('muted')}; font-size: 10.5px;")
        textos.addWidget(titulo)
        textos.addWidget(slogan)
        linha.addLayout(textos)
        linha.addStretch(1)
        coluna.addWidget(marca)

        etiqueta = QLabel("MENU")
        etiqueta.setObjectName("SecaoMenu")
        etiqueta.setContentsMargins(12, 8, 0, 6)
        coluna.addWidget(etiqueta)

        self.botoes: dict[str, BotaoMenu] = {}
        for chave, icone, texto in MENU:
            b = BotaoMenu(chave, icone, texto)
            b.clicked.connect(lambda _, c=chave: self.navegou.emit(c))
            coluna.addWidget(b)
            self.botoes[chave] = b

        coluna.addStretch(1)

        # status de sincronização
        self.cartao_status = QFrame()
        self.cartao_status.setStyleSheet(
            f"QFrame {{ background: #F8FAFD; border: 1px solid {theme.cor('border2')};"
            f" border-radius: 12px; }}")
        status = QVBoxLayout(self.cartao_status)
        status.setContentsMargins(14, 12, 14, 12)
        status.setSpacing(3)
        self.lb_status = QLabel("●  Verificando conexão...")
        self.lb_status.setStyleSheet(
            f"color: {theme.cor('text')}; font-size: 12px; font-weight: 600; border: none;")
        self.lb_atualizacao = QLabel("—")
        self.lb_atualizacao.setStyleSheet(
            f"color: {theme.cor('muted')}; font-size: 10.5px; border: none;")
        self.lb_backup = QLabel("Backup local ativo")
        self.lb_backup.setStyleSheet(
            f"color: {theme.cor('sub')}; font-size: 10.5px; border: none;")
        self.lb_fila = QLabel("Fila de sincronização: 0")
        self.lb_fila.setStyleSheet(
            f"color: {theme.cor('muted')}; font-size: 10.5px; border: none;")
        status.addWidget(self.lb_status)
        status.addWidget(self.lb_atualizacao)
        status.addWidget(self.lb_fila)
        status.addWidget(self.lb_backup)
        coluna.addWidget(self.cartao_status)
        coluna.addSpacing(8)

        coluna.addWidget(Divisor())

        # usuário
        usuario = QWidget()
        linha_usuario = QHBoxLayout(usuario)
        linha_usuario.setContentsMargins(4, 10, 4, 0)
        linha_usuario.setSpacing(10)
        self.avatar = QLabel()
        self.avatar.setPixmap(icons.avatar_pixmap("AP", theme.cor("purple_l"), theme.cor("purple"), 36))
        self.avatar.setCursor(Qt.PointingHandCursor)
        linha_usuario.addWidget(self.avatar)
        dados = QVBoxLayout()
        dados.setSpacing(0)
        self.lb_usuario = QLabel("Profissional")
        self.lb_usuario.setStyleSheet("font-size: 12.5px; font-weight: 600;")
        self.lb_cargo = QLabel("Administrador")
        self.lb_cargo.setStyleSheet(f"color: {theme.cor('muted')}; font-size: 10.5px;")
        dados.addWidget(self.lb_usuario)
        dados.addWidget(self.lb_cargo)
        linha_usuario.addLayout(dados)
        linha_usuario.addStretch(1)
        botao_sair = QPushButton()
        botao_sair.setIcon(icons.icone("logout", theme.cor("muted"), 18))
        botao_sair.setFixedSize(30, 30)
        botao_sair.setStyleSheet("border: none; background: transparent;")
        botao_sair.setCursor(Qt.PointingHandCursor)
        botao_sair.setToolTip("Sair do sistema")
        botao_sair.clicked.connect(self.sair.emit)
        linha_usuario.addWidget(botao_sair)
        coluna.addWidget(usuario)

    def selecionar(self, chave: str) -> None:
        for nome, botao in self.botoes.items():
            botao.setChecked(nome == chave)

    def definir_usuario(self, nome: str, cargo: str) -> None:
        self.lb_usuario.setText(nome or "Profissional")
        self.lb_cargo.setText(cargo or "Administrador")
        iniciais = "".join(p[0] for p in (nome or "AP").split()[:2]).upper()
        self.avatar.setPixmap(icons.avatar_pixmap(iniciais, theme.cor("purple_l"), theme.cor("purple"), 36))

    def definir_status(self, online: bool, fila: int, ultimo: str = "") -> None:
        if online:
            self.lb_status.setText("●  Sincronizado")
            self.lb_status.setStyleSheet(
                f"color: {theme.cor('text')}; font-size: 12px; font-weight: 600; border: none;")
        else:
            self.lb_status.setText("●  Modo offline")
            self.lb_status.setStyleSheet(
                f"color: {theme.cor('amber')}; font-size: 12px; font-weight: 600; border: none;")
        self.lb_atualizacao.setText(
            f"Última atualização {ultimo}" if ultimo else "Trabalhando com dados locais")
        self.lb_fila.setText(f"Fila de sincronização: {fila}")

    def definir_backup(self, texto: str) -> None:
        self.lb_backup.setText(texto)


class BarraSuperior(QFrame):
    """Cabeçalho com título, busca, notificações e ação principal."""

    buscou = Signal(str)
    acao_principal = Signal()
    abrir_notificacoes = Signal()

    def __init__(self, janela, pai: QWidget | None = None):
        super().__init__(pai)
        self.setFixedHeight(76)
        self.setStyleSheet(
            f"QFrame {{ background: {theme.cor('card')};"
            f" border-bottom: 1px solid {theme.cor('border')}; }}")
        linha = QHBoxLayout(self)
        linha.setContentsMargins(24, 12, 24, 12)
        linha.setSpacing(12)

        textos = QVBoxLayout()
        textos.setSpacing(1)
        self.lb_titulo = QLabel("Dashboard")
        self.lb_titulo.setObjectName("TituloTela")
        self.lb_subtitulo = QLabel("")
        self.lb_subtitulo.setObjectName("SubTitulo")
        textos.addWidget(self.lb_titulo)
        textos.addWidget(self.lb_subtitulo)
        linha.addLayout(textos)
        linha.addStretch(1)

        self.campo = QPushButton("  Buscar cliente, serviço ou telefone...")
        self.campo.setIcon(icons.icone("search", theme.cor("muted"), 16))
        self.campo.setIconSize(QSize(16, 16))
        self.campo.setCursor(Qt.PointingHandCursor)
        self.campo.setFixedSize(320, 38)
        self.campo.setStyleSheet(
            f"QPushButton {{ background: #F5F7FB; border: 1px solid {theme.cor('border')};"
            f" border-radius: 10px; color: {theme.cor('muted')}; text-align: left;"
            f" padding-left: 10px; font-weight: 400; }}"
            f"QPushButton:hover {{ background: {theme.cor('hover')}; }}")
        self.campo.setToolTip("Busca global (Ctrl+K)")
        self.campo.clicked.connect(lambda: self.buscou.emit(""))
        linha.addWidget(self.campo)

        self.botao_sino = QPushButton()
        self.botao_sino.setIcon(icons.icone("bell", theme.cor("sub"), 18))
        self.botao_sino.setFixedSize(38, 38)
        self.botao_sino.setCursor(Qt.PointingHandCursor)
        self.botao_sino.setToolTip("Lembretes e alertas")
        self.botao_sino.clicked.connect(self.abrir_notificacoes.emit)
        linha.addWidget(self.botao_sino)
        self.chip_sino = Chip("3", theme.cor("red"), theme.cor("red_l"), False)
        self.chip_sino.setFixedHeight(20)
        self.chip_sino.setFixedWidth(28)
        linha.addWidget(self.chip_sino)

        self.botao_acao = QPushButton("  Novo agendamento")
        self.botao_acao.setObjectName("Primario")
        self.botao_acao.setIcon(icons.icone("plus", "#FFFFFF", 18))
        self.botao_acao.setIconSize(QSize(18, 18))
        self.botao_acao.setMinimumHeight(40)
        self.botao_acao.setCursor(Qt.PointingHandCursor)
        self.botao_acao.clicked.connect(self.acao_principal.emit)
        linha.addWidget(self.botao_acao)

        self.avatar = QLabel()
        self.avatar.setPixmap(icons.avatar_pixmap("AP", theme.cor("primary_l"), theme.cor("primary"), 38))
        linha.addWidget(self.avatar)

    def definir(self, titulo: str, subtitulo: str, acao: str | None = None,
                icone: str = "plus") -> None:
        self.lb_titulo.setText(titulo)
        self.lb_subtitulo.setText(subtitulo)
        self.botao_acao.setVisible(bool(acao))
        if acao:
            self.botao_acao.setText("  " + acao)
            self.botao_acao.setIcon(icons.icone(icone, "#FFFFFF", 18))

    def definir_notificacoes(self, quantidade: int) -> None:
        self.chip_sino.setVisible(quantidade > 0)
        if quantidade:
            self.chip_sino.setText(str(min(quantidade, 99)))

    def definir_usuario(self, nome: str) -> None:
        iniciais = "".join(p[0] for p in (nome or "AP").split()[:2]).upper()
        self.avatar.setPixmap(icons.avatar_pixmap(iniciais, theme.cor("primary_l"), theme.cor("primary"), 38))


class JanelaPrincipal(QMainWindow):
    def __init__(self, bd: Banco | None = None, usuario: dict | None = None):
        super().__init__()
        self.bd = bd or banco_padrao
        self.usuario = usuario or {"nome": "Profissional", "perfil": "Administrador"}
        self.setWindowTitle(f"{config.APP_NAME} — {config.APP_SLOGAN}")
        self.setWindowIcon(icons.icone_do_app())
        self.resize(1440, 900)
        self.setMinimumSize(1180, 720)

        raiz = QWidget()
        raiz.setObjectName("Raiz")
        externo = QHBoxLayout(raiz)
        externo.setContentsMargins(0, 0, 0, 0)
        externo.setSpacing(0)

        self.lateral = BarraLateral(self)
        externo.addWidget(self.lateral)

        direita = QVBoxLayout()
        direita.setContentsMargins(0, 0, 0, 0)
        direita.setSpacing(0)
        self.superior = BarraSuperior(self)
        direita.addWidget(self.superior)

        self.pilha = QStackedWidget()
        direita.addWidget(self.pilha, 1)
        externo.addLayout(direita, 1)
        self.setCentralWidget(raiz)

        # barra de status com informações técnicas discretas
        self.barra_status = QStatusBar()
        self.setStatusBar(self.barra_status)
        self.lb_banco = QLabel()
        self.lb_versao = QLabel(f"{config.APP_NAME} v1.0 · SQLite local")
        self.barra_status.addWidget(self.lb_banco)
        self.barra_status.addPermanentWidget(self.lb_versao)
        self.barra_status.setSizeGripEnabled(False)

        self.lateral.navegou.connect(self.trocar_pagina)
        self.lateral.sair.connect(self.close)
        self.superior.acao_principal.connect(self._acao_principal)
        self.superior.abrir_notificacoes.connect(lambda: self.trocar_pagina("agendamentos"))
        self.superior.buscou.connect(self._abrir_busca)

        self.paginas: dict[str, QWidget] = {}
        self._info_atual: dict = {}
        self._construir_paginas()
        self.lateral.definir_usuario(self.usuario.get("nome", ""), self.usuario.get("perfil", ""))
        self.superior.definir_usuario(self.usuario.get("nome", ""))
        self.trocar_pagina("dashboard")

        self._timer = QTimer(self)
        self._timer.setInterval(120_000)
        self._timer.timeout.connect(lambda: self.agendador.verificar_rede())
        self._timer.start()

        # rotinas automáticas: backup do dia + sincronização em segundo plano
        self.agendador = Agendador(self.bd, self)
        self.agendador.situacao_atualizada.connect(self._aplicar_situacao)
        self.agendador.backup_realizado.connect(self._registrar_backup)
        QTimer.singleShot(300, self.agendador.iniciar)
        self._atualizar_rodape()

    # ------------------------------------------------------------- construção
    def _construir_paginas(self) -> None:
        from app.ui.pages.agenda_page import PaginaAgenda
        from app.ui.pages.agendamentos_page import PaginaAgendamentos
        from app.ui.pages.clientes_page import PaginaClientes
        from app.ui.pages.comissoes_page import PaginaComissoes
        from app.ui.pages.configuracoes_page import PaginaConfiguracoes
        from app.ui.pages.dashboard import PaginaDashboard
        from app.ui.pages.financeiro_page import PaginaFinanceiro
        from app.ui.pages.produtos_page import PaginaProdutos
        from app.ui.pages.profissionais_page import PaginaProfissionais
        from app.ui.pages.relatorios_page import PaginaRelatorios
        from app.ui.pages.servicos_page import PaginaServicos

        for chave, classe in (
            ("dashboard", PaginaDashboard),
            ("agenda", PaginaAgenda),
            ("agendamentos", PaginaAgendamentos),
            ("clientes", PaginaClientes),
            ("servicos", PaginaServicos),
            ("produtos", PaginaProdutos),
            ("profissionais", PaginaProfissionais),
            ("financeiro", PaginaFinanceiro),
            ("comissoes", PaginaComissoes),
            ("relatorios", PaginaRelatorios),
            ("configuracoes", PaginaConfiguracoes),
        ):
            pagina = classe(self)
            self.paginas[chave] = pagina
            self.pilha.addWidget(pagina)

    # ------------------------------------------------------------- navegação
    def trocar_pagina(self, chave: str) -> None:
        pagina = self.paginas.get(chave)
        if pagina is None:
            return
        self.pilha.setCurrentWidget(pagina)
        self.lateral.selecionar(chave)
        self.superior.definir(
            getattr(pagina, "titulo", config.APP_NAME),
            getattr(pagina, "subtitulo", ""),
            getattr(pagina, "acao_principal", None),
            getattr(pagina, "icone_acao", "plus"))
        pagina.atualizar()
        self._atualizar_rodape()

    def _acao_principal(self) -> None:
        pagina = self.pilha.currentWidget()
        if hasattr(pagina, "executar_acao_principal"):
            pagina.executar_acao_principal()

    def _abrir_busca(self, _termo: str = "") -> None:
        """O botão de busca leva para a lista de clientes com o cursor no campo."""
        self.trocar_pagina("clientes")
        pagina = self.paginas.get("clientes")
        campo = getattr(pagina, "busca", None)
        if campo is not None:
            campo.setFocus()
            campo.selectAll()

    def atualizar_tudo(self) -> None:
        """Recarrega a tela atual e o rodapé (usado após salvar dados)."""
        atual = self.pilha.currentWidget()
        if hasattr(atual, "atualizar"):
            atual.atualizar()
        self._atualizar_rodape()

    # ------------------------------------------------------------- status
    def _atualizar_rodape(self, info: dict | None = None) -> None:
        """Atualiza barra de status e barra lateral.

        Sem `info`, relê apenas os dados locais e **preserva** o último estado de
        conexão conhecido — importante porque este método é chamado a cada troca
        de tela.
        """
        if info:
            self._info_atual.update(info)
        else:
            self._info_atual.update({
                "fila": SyncRepo(self.bd).contagem_pendentes(),
                "lembretes": LembreteRepo(self.bd).contagem_pendentes(),
                "backup_data": rotinas.ultimo_backup(self.bd)["data"],
            })
        dados = self._info_atual
        fila = int(dados.get("fila", 0))
        self.lb_banco.setText(
            f"Banco: {self.bd.caminho}  ·  {self.bd.tamanho_mb()} MB  ·  fila pendente: {fila}")
        if dados.get("backup_data"):
            self.lb_versao.setText(
                f"Último backup: {utils.data_br(dados['backup_data'])} · "
                f"{config.APP_NAME} v1.0 · SQLite local")

        self.lateral.definir_backup(
            f"Backup de {utils.data_br(dados['backup_data'])}" if dados.get("backup_data")
            else "Backup ainda não realizado")

        online = dados.get("online")
        if online is None:
            self.lateral.lb_status.setText("●  Verificando conexão...")
            self.lateral.lb_status.setStyleSheet(
                f"color: {theme.cor('text')}; font-size: 12px; font-weight: 600; border: none;")
            self.lateral.lb_fila.setText(f"Fila de sincronização: {fila}")
        else:
            self.lateral.definir_status(bool(online), fila,
                                        datetime.now().strftime("%H:%M") if online else "")
        self.superior.definir_notificacoes(int(dados.get("lembretes", 0)))

    def _aplicar_situacao(self, info: dict) -> None:
        """Recebe o resultado das rotinas (a verificação de rede roda em thread separada)."""
        self.agendador.liberar_rede()
        if not info:
            return
        self._atualizar_rodape(info)
        self._atualizar_ultima_verificacao()

    def _registrar_backup(self, caminho: str) -> None:
        self.barra_status.showMessage(f"Backup do dia criado: {caminho}", 8000)
        self._atualizar_rodape()   # reflete o novo backup sem perder o estado de conexão

    def _atualizar_ultima_verificacao(self) -> None:
        self.lateral.lb_atualizacao.setText(
            f"Última verificação {datetime.now():%H:%M}")

    def closeEvent(self, evento) -> None:  # noqa: N802
        try:
            self.agendador.parar()
        except Exception:  # noqa: BLE001
            pass
        # espera curta pela verificação de rede, para o processo encerrar de fato
        try:
            QThreadPool.globalInstance().waitForDone(1500)
        except Exception:  # noqa: BLE001
            pass
        try:
            self.bd.fechar()
        except Exception:  # noqa: BLE001
            pass
        super().closeEvent(evento)
