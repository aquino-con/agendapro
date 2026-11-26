# -*- coding: utf-8 -*-
"""Tela de acesso: login local, criação da primeira conta e modo somente local."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
    QVBoxLayout, QWidget,
)

from app import config
from app.db.repositories import UsuarioRepo
from app.services import seguranca
from app.ui import icons, theme
from app.ui.widgets import Card, Chip, Divisor, botao, botao_primario


class DialogoLogin(QDialog):
    """Aparece antes da janela principal. Pode ser dispensado no modo local."""

    def __init__(self, bd, pai: QWidget | None = None):
        super().__init__(pai)
        self.bd = bd
        self.repo = UsuarioRepo(bd)
        self.usuario: dict | None = None
        self.primeiro_acesso = self.repo.contar() == 0
        self.setWindowTitle(f"{config.APP_NAME} — Acesso")
        self.setWindowIcon(icons.icone_do_app())
        self.setMinimumSize(920, 560)
        self.setStyleSheet(f"QDialog {{ background: {theme.cor('bg')}; }}")

        externo = QHBoxLayout(self)
        externo.setContentsMargins(0, 0, 0, 0)
        externo.setSpacing(0)
        externo.addWidget(self._painel_marca(), 1)
        externo.addWidget(self._painel_formulario(), 1)

    # ------------------------------------------------------------- painel esquerdo
    def _painel_marca(self) -> QWidget:
        painel = QWidget()
        painel.setStyleSheet(
            f"background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #EAF1FF,"
            f" stop:0.55 #F3F7FF, stop:1 #FFFFFF);")
        coluna = QVBoxLayout(painel)
        coluna.setContentsMargins(56, 48, 56, 48)
        coluna.setSpacing(14)

        topo = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(icons.logo_pixmap(42))
        topo.addWidget(logo)
        textos = QVBoxLayout()
        textos.setSpacing(0)
        nome = QLabel(config.APP_NAME)
        nome.setStyleSheet("font-size: 18px; font-weight: 700;")
        slogan = QLabel(config.APP_SLOGAN)
        slogan.setObjectName("SubTitulo")
        textos.addWidget(nome)
        textos.addWidget(slogan)
        topo.addLayout(textos)
        topo.addStretch(1)
        coluna.addLayout(topo)
        coluna.addSpacing(30)

        chip = Chip("Versão 1.0 · funciona offline", theme.cor("primary"), theme.cor("primary_l"), False)
        coluna.addWidget(chip, 0, Qt.AlignLeft)
        titulo = QLabel("Sua agenda inteira,\nno seu computador.")
        titulo.setStyleSheet("font-size: 32px; font-weight: 700; letter-spacing: -1px;")
        coluna.addWidget(titulo)
        subtitulo = QLabel(
            "Agendamentos, clientes, serviços, financeiro e lembretes automáticos —\n"
            "funcionando sem internet e sincronizando quando você quiser.")
        subtitulo.setWordWrap(True)
        subtitulo.setStyleSheet(f"color: {theme.cor('sub')}; font-size: 13.5px;")
        coluna.addWidget(subtitulo)
        coluna.addSpacing(10)

        for icone, texto in (
            ("check", "Banco de dados SQLite no seu disco, com backup automático"),
            ("wifi", "Sincronização opcional com Google Agenda e nuvem"),
            ("chat", "Lembretes por WhatsApp para reduzir faltas"),
            ("chart", "Relatórios de ocupação, receita e desempenho da equipe"),
        ):
            linha = QHBoxLayout()
            caixa = QLabel()
            caixa.setFixedSize(32, 32)
            caixa.setAlignment(Qt.AlignCenter)
            caixa.setPixmap(icons.pixmap(icone, theme.cor("primary"), 18))
            caixa.setStyleSheet("background: #FFFFFF; border-radius: 9px;")
            linha.addWidget(caixa)
            etiqueta = QLabel(texto)
            etiqueta.setStyleSheet(f"color: {theme.cor('sub')}; font-size: 13px;")
            linha.addWidget(etiqueta)
            linha.addStretch(1)
            coluna.addLayout(linha)
        coluna.addStretch(1)

        rodape = QLabel("Seus dados são seus: ficam no seu disco, sem envio automático para a internet.")
        rodape.setWordWrap(True)
        rodape.setStyleSheet(f"color: {theme.cor('muted')}; font-size: 11.5px;")
        coluna.addWidget(rodape)
        return painel

    # ------------------------------------------------------------- painel direito
    def _painel_formulario(self) -> QWidget:
        painel = QWidget()
        painel.setStyleSheet(f"background: {theme.cor('card')};")
        coluna = QVBoxLayout(painel)
        coluna.setContentsMargins(56, 48, 56, 48)
        coluna.addStretch(1)

        cartao = Card()
        cartao.corpo().setSpacing(12)
        titulo = QLabel("Criar acesso" if self.primeiro_acesso else "Bem-vindo de volta")
        titulo.setStyleSheet("font-size: 22px; font-weight: 700;")
        cartao.corpo().addWidget(titulo)
        cartao.corpo().addWidget(QLabel(
            "Defina o acesso do administrador deste computador." if self.primeiro_acesso
            else "Acesse sua agenda para continuar."))

        self.campo_nome = QLineEdit()
        self.campo_nome.setPlaceholderText("Seu nome")
        self.campo_nome.setMinimumHeight(40)
        self.campo_email = QLineEdit()
        self.campo_email.setPlaceholderText("seu@email.com")
        self.campo_email.setMinimumHeight(40)
        self.campo_senha = QLineEdit()
        self.campo_senha.setPlaceholderText("Senha")
        self.campo_senha.setEchoMode(QLineEdit.Password)
        self.campo_senha.setMinimumHeight(40)
        self.campo_senha2 = QLineEdit()
        self.campo_senha2.setPlaceholderText("Repita a senha")
        self.campo_senha2.setEchoMode(QLineEdit.Password)
        self.campo_senha2.setMinimumHeight(40)
        self.campo_senha2.setVisible(self.primeiro_acesso)

        if self.primeiro_acesso:
            cartao.corpo().addWidget(self.campo_nome)
            cartao.corpo().addWidget(self.campo_email)
            cartao.corpo().addWidget(self.campo_senha)
            cartao.corpo().addWidget(self.campo_senha2)
        else:
            cartao.corpo().addWidget(self.campo_email)
            cartao.corpo().addWidget(self.campo_senha)
            self.check_lembrar = QCheckBox("Manter conectada neste computador")
            self.check_lembrar.setChecked(True)
            cartao.corpo().addWidget(self.check_lembrar)

        cartao.corpo().addWidget(Divisor())
        self.botao_entrar = botao_primario(
            "Criar acesso e começar" if self.primeiro_acesso else "Entrar", "check")
        self.botao_entrar.clicked.connect(self._entrar)
        cartao.corpo().addWidget(self.botao_entrar)

        self.botao_local = botao("Entrar no modo somente local", "cloud")
        self.botao_local.setToolTip("Usa o sistema sem cadastro — ideal para uso individual")
        self.botao_local.clicked.connect(self._modo_local)
        cartao.corpo().addWidget(self.botao_local)
        coluna.addWidget(cartao)

        aviso = QLabel("A senha protege o acesso ao programa e fica guardada com criptografia "
                       "no seu computador.")
        aviso.setWordWrap(True)
        aviso.setAlignment(Qt.AlignCenter)
        aviso.setStyleSheet(f"color: {theme.cor('muted')}; font-size: 11.5px;")
        coluna.addWidget(aviso)
        coluna.addStretch(1)

        self.campo_senha.returnPressed.connect(self._entrar)
        self.campo_senha2.returnPressed.connect(self._entrar)
        return painel

    # ------------------------------------------------------------- ações
    def _entrar(self) -> None:
        if self.primeiro_acesso:
            self._criar_conta()
            return
        email = self.campo_email.text().strip()
        senha = self.campo_senha.text()
        registro = self.repo.obter_por_email(email)
        if registro is None or not seguranca.verificar(senha, registro["senha_hash"]):
            QMessageBox.warning(self, "Acesso negado", "E-mail ou senha incorretos.")
            return
        self.repo.registrar_acesso(int(registro["id"]))
        self.usuario = {"id": registro["id"], "nome": registro["nome"],
                        "email": registro["email"], "perfil": registro["perfil"]}
        self.accept()

    def _criar_conta(self) -> None:
        nome = self.campo_nome.text().strip()
        email = self.campo_email.text().strip()
        senha = self.campo_senha.text()
        if not nome or not email or not senha:
            QMessageBox.warning(self, "Dados incompletos",
                                "Informe nome, e-mail e senha para criar o acesso.")
            return
        if senha != self.campo_senha2.text():
            QMessageBox.warning(self, "Senhas diferentes", "As duas senhas precisam ser iguais.")
            return
        if len(senha) < 6:
            QMessageBox.warning(self, "Senha curta", "Use uma senha com pelo menos 6 caracteres.")
            return
        usuario_id = self.repo.criar(nome, email, seguranca.gerar_hash(senha))
        self.usuario = {"id": usuario_id, "nome": nome, "email": email, "perfil": "administrador"}
        self.accept()

    def _modo_local(self) -> None:
        self.usuario = {"id": None, "nome": "Profissional", "email": "", "perfil": "Modo local"}
        self.accept()
