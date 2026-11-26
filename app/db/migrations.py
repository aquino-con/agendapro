# -*- coding: utf-8 -*-
"""Migrações versionadas do banco (PRAGMA user_version).

Regra: nunca altere uma migração já publicada. Para evoluir o esquema,
acrescente uma nova entrada em MIGRACOES com a próxima versão.
"""
from __future__ import annotations

import sqlite3
from typing import Callable

from app.db.connection import Banco, caminho_schema, caminho_sql

VERSAO_ATUAL = 7


def _migracao_001(conn: sqlite3.Connection) -> None:
    """Esquema inicial completo (app/db/schema.sql)."""
    sql = caminho_schema().read_text(encoding="utf-8")
    conn.executescript(sql)


def _migracao_002(conn: sqlite3.Connection) -> None:
    """PDV, estoque de produtos e movimentações (app/db/sql/002_*.sql)."""
    sql = caminho_sql("002_produtos_estoque.sql").read_text(encoding="utf-8")
    conn.executescript(sql)


def _migracao_003(conn: sqlite3.Connection) -> None:
    """Fechamento unificado: pagamento dividido e troco (app/db/sql/003_*.sql)."""
    sql = caminho_sql("003_fechamento.sql").read_text(encoding="utf-8")
    conn.executescript(sql)


def _migracao_004(conn: sqlite3.Connection) -> None:
    """Comissão sobre produtos por profissional (app/db/sql/004_*.sql)."""
    sql = caminho_sql("004_comissao_produtos.sql").read_text(encoding="utf-8")
    conn.executescript(sql)


def _migracao_005(conn: sqlite3.Connection) -> None:
    """Lote e validade com consumo FEFO (app/db/sql/005_*.sql)."""
    sql = caminho_sql("005_lotes_validade.sql").read_text(encoding="utf-8")
    conn.executescript(sql)


def _migracao_006(conn: sqlite3.Connection) -> None:
    """Kits e combos (app/db/sql/006_*.sql)."""
    sql = caminho_sql("006_kits.sql").read_text(encoding="utf-8")
    conn.executescript(sql)


def _migracao_007(conn: sqlite3.Connection) -> None:
    """Venda suspensa: carrinho guardado (app/db/sql/007_*.sql)."""
    sql = caminho_sql("007_venda_suspensa.sql").read_text(encoding="utf-8")
    conn.executescript(sql)


MIGRACOES: dict[int, Callable[[sqlite3.Connection], None]] = {
    1: _migracao_001,
    2: _migracao_002,
    3: _migracao_003,
    4: _migracao_004,
    5: _migracao_005,
    6: _migracao_006,
    7: _migracao_007,
}


def aplicar(banco: Banco) -> int:
    """Aplica todas as migrações pendentes e devolve a versão final."""
    versao = banco.versao_schema()
    if versao >= VERSAO_ATUAL:
        return versao

    for alvo in sorted(MIGRACOES):
        if alvo <= versao:
            continue
        with banco.transacao() as conn:
            MIGRACOES[alvo](conn)
            conn.execute(f"PRAGMA user_version={alvo}")
        versao = alvo
    return versao


def inicializar(banco: Banco) -> Banco:
    """Abre o banco, aplica migrações e devolve a instância pronta para uso."""
    banco.abrir()
    aplicar(banco)
    return banco
