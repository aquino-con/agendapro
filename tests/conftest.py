# -*- coding: utf-8 -*-
"""Fixtures compartilhadas dos testes."""
import os
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

# a interface é testada em modo offscreen (sem depender de tela)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.name == "nt" and os.path.isdir(r"C:\Windows\Fonts"):
    os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from app.db import migrations  # noqa: E402
from app.db.connection import Banco  # noqa: E402

# Referência global: sem isso a QApplication pode ser coletada enquanto ainda
# existem widgets vivos, e o interpretador encerra com erro.
_APLICATIVO = None


@pytest.fixture(scope="session")
def aplicativo():
    """Uma única QApplication para toda a sessão de testes."""
    global _APLICATIVO
    if _APLICATIVO is None:
        from PySide6.QtWidgets import QApplication

        from app.ui import theme

        _APLICATIVO = QApplication.instance() or QApplication([])
        _APLICATIVO.setStyleSheet(theme.folha_de_estilo())
    return _APLICATIVO


@pytest.fixture()
def bd(tmp_path):
    """Banco SQLite isolado por teste, com o esquema aplicado."""
    banco_teste = Banco(tmp_path / "teste.db")
    migrations.inicializar(banco_teste)
    yield banco_teste
    banco_teste.fechar()


@pytest.fixture()
def dados(bd):
    """Um profissional, um serviço e dois clientes prontos para uso."""
    from app.domain.models import Cliente, Profissional, Servico

    prof_id = ProfissionalRepo(bd).salvar(
        Profissional(nome="Carlos Mendes", cargo="Barbeiro", cor="#2563EB", comissao_pct=50))
    srv_id = ServicoRepo(bd).salvar(
        Servico(nome="Corte masculino", duracao_min=30, preco=55.0))
    cli1 = ClienteRepo(bd).salvar(Cliente(nome="João Pedro Alves", telefone="(11) 97744-1122"))
    cli2 = ClienteRepo(bd).salvar(Cliente(nome="Marina Alves Costa", telefone="(11) 98812-4477"))
    return {
        "profissional_id": prof_id,
        "servico_id": srv_id,
        "cliente1": cli1,
        "cliente2": cli2,
    }


from app.db.repositories import ClienteRepo, ProfissionalRepo, ServicoRepo  # noqa: E402
