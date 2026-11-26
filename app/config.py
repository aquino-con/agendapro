# -*- coding: utf-8 -*-
"""Configurações e caminhos do AgendaPro.

O aplicativo roda 100% local. Quando empacotado como .exe, a pasta `dados/`
é criada ao lado do executável, mantendo o app portátil.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def _pasta_base() -> Path:
    """Pasta onde ficam dados do usuário (banco, backups, logs)."""
    if getattr(sys, "frozen", False):  # rodando como .exe do PyInstaller
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


BASE_DIR = _pasta_base()
DATA_DIR = BASE_DIR / "dados"
BACKUP_DIR = DATA_DIR / "backups"
LOG_DIR = DATA_DIR / "logs"
DB_PATH = DATA_DIR / "agenda.db"

APP_NAME = "AgendaPro"
APP_SLOGAN = "Gestão inteligente de agenda"
ORG_NAME = "AgendaPro"

# ------------------------------------------------------------------ preferências
FUSO_PADRAO = "America/Sao_Paulo"
MOEDA = "R$"
FORMATO_DATA = "dd/MM/yyyy"
FORMATO_HORA = "HH:mm"

# intervalo entre checagens da fila de sincronização (segundos)
SYNC_INTERVALO_S = 60
# duração padrão de um encaixe rápido (minutos)
DURACAO_PADRAO_MIN = 30

STATUS_AGENDAMENTO = [
    ("agendado", "Agendado"),
    ("confirmado", "Confirmado"),
    ("em_atendimento", "Em atendimento"),
    ("concluido", "Concluído"),
    ("cancelado", "Cancelado"),
    ("faltou", "Não compareceu"),
]

FORMAS_PAGAMENTO = ["Pix", "Cartão de crédito", "Cartão de débito", "Dinheiro", "Transferência"]
CATEGORIAS_DESPESA = ["Insumos", "Aluguel", "Fixo", "Marketing", "Equipe", "Impostos", "Outros"]


def garantir_pastas() -> None:
    """Cria as pastas necessárias na primeira execução."""
    for pasta in (DATA_DIR, BACKUP_DIR, LOG_DIR):
        pasta.mkdir(parents=True, exist_ok=True)


def config_get(chave: str, padrao: str = "") -> str:
    """Lê uma preferência salva em dados/config.ini (sem dependências externas)."""
    caminho = DATA_DIR / "config.ini"
    if not caminho.exists():
        return padrao
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        if "=" in linha:
            k, v = linha.split("=", 1)
            if k.strip() == chave:
                return v.strip()
    return padrao


def config_set(chave: str, valor: str) -> None:
    """Grava uma preferência em dados/config.ini preservando as demais."""
    garantir_pastas()
    caminho = DATA_DIR / "config.ini"
    itens: dict[str, str] = {}
    if caminho.exists():
        for linha in caminho.read_text(encoding="utf-8").splitlines():
            if "=" in linha:
                k, v = linha.split("=", 1)
                itens[k.strip()] = v.strip()
    itens[chave] = str(valor)
    conteudo = "\n".join(f"{k}={v}" for k, v in sorted(itens.items())) + "\n"
    caminho.write_text(conteudo, encoding="utf-8")


def recurso(caminho_relativo: str) -> Path:
    """Resolve um recurso interno, funcionando também dentro do .exe."""
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", os.path.dirname(sys.executable)))
        return base / caminho_relativo
    return Path(__file__).resolve().parent / caminho_relativo
