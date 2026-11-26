# -*- coding: utf-8 -*-
"""Ponto de entrada do AgendaPro.

Uso:
    python -m app.main            # abre o sistema normalmente
    python -m app.main --demo     # carrega dados de exemplo na primeira execução
"""
from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QMessageBox

from app import config
from app.db import migrations
from app.db.connection import banco
from app.services import seed
from app.ui import icons, theme
from app.ui.login import DialogoLogin
from app.ui.main_window import JanelaPrincipal

PAGINAS_AUTOTESTE = ["dashboard", "agenda", "agendamentos", "clientes", "servicos",
                     "produtos", "profissionais", "financeiro", "comissoes", "relatorios",
                     "configuracoes"]


def _preparar_banco(com_demo: bool) -> None:
    config.garantir_pastas()
    migrations.inicializar(banco)
    if com_demo:
        seed.popular_demo(banco)


def autoteste(argv: list[str]) -> int:
    """Verificação automática do executável: abre todas as telas e gera uma imagem.

    Usado para conferir que o .exe empacotado realmente funciona
    (roda em modo offscreen, sem depender de tela).
    """
    config.garantir_pastas()
    migrations.inicializar(banco)
    semeado = seed.popular_demo(banco, forcar=seed.base_vazia(banco))

    aplicativo = QApplication(argv)
    aplicativo.setStyleSheet(theme.folha_de_estilo())
    janela = JanelaPrincipal(banco, {"nome": "Autoteste", "perfil": "Verificação"})
    janela.resize(1440, 900)
    janela.show()

    for chave in PAGINAS_AUTOTESTE:
        janela.trocar_pagina(chave)
        for _ in range(4):
            aplicativo.processEvents()
    imagem = config.DATA_DIR / "autoteste.png"
    janela.grab().save(str(imagem))
    janela.agendador.parar()
    janela.close()
    banco.fechar()
    print(f"autoteste concluido: {imagem} (dados de exemplo: {bool(semeado)})")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    com_demo = "--demo" in argv

    aplicativo = QApplication(argv)
    aplicativo.setApplicationName(config.APP_NAME)
    aplicativo.setOrganizationName(config.ORG_NAME)
    aplicativo.setApplicationVersion("1.0.0")
    aplicativo.setWindowIcon(icons.icone_do_app())
    fonte = QFont("Segoe UI", 10)
    aplicativo.setFont(fonte)
    aplicativo.setStyleSheet(theme.folha_de_estilo())

    # qualquer falha ao abrir o banco vira uma mensagem legível — importante no .exe,
    # que roda sem console e não mostraria o erro de outra forma
    try:
        _preparar_banco(com_demo)
    except Exception as erro:  # noqa: BLE001
        QMessageBox.critical(
            None, "Não foi possível abrir o banco de dados",
            f"{type(erro).__name__}: {erro}\n\n"
            f"Pasta de dados: {config.DATA_DIR}\n"
            "Verifique se você tem permissão de escrita nessa pasta e se o arquivo "
            "agenda.db não está aberto em outro programa.")
        return 2

    # primeira execução: oferece dados de exemplo para aprender o sistema
    if seed.base_vazia(banco) and not com_demo:
        resposta = QMessageBox.question(
            None, "Primeira execução",
            "Bem-vindo ao AgendaPro!\n\nDeseja carregar dados de exemplo "
            "(profissionais, serviços, clientes e uma semana de agenda) para explorar o sistema?\n\n"
            "Você pode apagar tudo depois em Configurações.")
        if resposta == QMessageBox.Yes:
            seed.popular_demo(banco)

    login = DialogoLogin(banco)
    if login.exec() != DialogoLogin.Accepted:
        banco.fechar()
        return 0

    janela = JanelaPrincipal(banco, login.usuario)
    janela.show()
    return aplicativo.exec()


if __name__ == "__main__":
    if "--autoteste" in sys.argv:
        raise SystemExit(autoteste(sys.argv))
    raise SystemExit(main())
