# -*- coding: utf-8 -*-
"""Camada de acesso ao SQLite: conexão, transações, consultas e backup.

Decisões de escalabilidade:
  * `journal_mode=WAL`  -> leituras não bloqueiam escritas;
  * `synchronous=NORMAL` -> bom equilíbrio entre desempenho e segurança;
  * `foreign_keys=ON`   -> integridade referencial garantida pelo banco;
  * `busy_timeout`      -> evita erro quando duas telas escrevem ao mesmo tempo;
  * uma única conexão compartilhada com trava (RLock), suficiente para desktop
    e muito mais rápido que abrir conexão a cada consulta.
"""
from __future__ import annotations

import shutil
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable, Iterator, Sequence

from app import config


class Banco:
    """Encapsula a conexão SQLite e oferece atalhos de consulta."""

    def __init__(self, caminho: Path | str | None = None) -> None:
        self.caminho = Path(caminho or config.DB_PATH)
        self._conn: sqlite3.Connection | None = None
        self._lock = threading.RLock()

    # ------------------------------------------------------------- ciclo de vida
    @property
    def conexao(self) -> sqlite3.Connection:
        if self._conn is None:
            self.abrir()
        assert self._conn is not None
        return self._conn

    def abrir(self) -> sqlite3.Connection:
        if self._conn is not None:
            return self._conn
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(
            self.caminho,
            check_same_thread=False,
            detect_types=sqlite3.PARSE_DECLTYPES,
            timeout=10,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=10000")
        conn.execute("PRAGMA temp_store=MEMORY")
        self._conn = conn
        return conn

    def fechar(self) -> None:
        with self._lock:
            if self._conn is not None:
                try:
                    self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                except sqlite3.Error:
                    pass
                self._conn.close()
                self._conn = None

    # ------------------------------------------------------------- transações
    @contextmanager
    def transacao(self) -> Iterator[sqlite3.Connection]:
        """Bloco atômico: faz COMMIT no fim ou ROLLBACK em caso de erro."""
        with self._lock:
            conn = self.conexao
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise

    # ------------------------------------------------------------- comandos
    def executar(self, sql: str, params: Sequence[Any] | dict[str, Any] = ()) -> int:
        """Executa um comando e devolve o id inserido (ou o nº de linhas afetadas)."""
        with self.transacao() as conn:
            cur = conn.execute(sql, params)
            return cur.lastrowid if cur.lastrowid else cur.rowcount

    def executar_muitos(self, sql: str, linhas: Iterable[Sequence[Any]]) -> int:
        with self.transacao() as conn:
            cur = conn.executemany(sql, list(linhas))
            return cur.rowcount

    def consultar(self, sql: str, params: Sequence[Any] | dict[str, Any] = ()) -> list[sqlite3.Row]:
        with self._lock:
            return list(self.conexao.execute(sql, params).fetchall())

    def consultar_um(self, sql: str, params: Sequence[Any] | dict[str, Any] = ()) -> sqlite3.Row | None:
        with self._lock:
            return self.conexao.execute(sql, params).fetchone()

    def escalar(self, sql: str, params: Sequence[Any] | dict[str, Any] = (), padrao: Any = 0) -> Any:
        linha = self.consultar_um(sql, params)
        if linha is None:
            return padrao
        valor = linha[0]
        return padrao if valor is None else valor

    # ------------------------------------------------------------- manutenção
    def backup(self, destino: Path | str) -> Path:
        """Cópia consistente do banco (mesmo com o app aberto)."""
        destino = Path(destino)
        destino.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            alvo = sqlite3.connect(destino)
            try:
                self.conexao.backup(alvo)
            finally:
                alvo.close()
        return destino

    def copiar_arquivo(self, destino: Path | str) -> Path:
        """Cópia bruta dos arquivos do banco (uso offline/documental)."""
        destino = Path(destino)
        destino.parent.mkdir(parents=True, exist_ok=True)
        self.fechar()
        shutil.copy2(self.caminho, destino)
        self.abrir()
        return destino

    def restaurar(self, origem: Path | str) -> None:
        origem = Path(origem)
        if not origem.exists():
            raise FileNotFoundError(f"Backup não encontrado: {origem}")
        with self._lock:
            self.fechar()
            shutil.copy2(origem, self.caminho)
            self.abrir()

    def tamanho_mb(self) -> float:
        """Soma banco + arquivos WAL (em modo WAL parte dos dados fica fora do .db)."""
        total = 0
        for sufixo in ("", "-wal", "-shm"):
            arquivo = Path(str(self.caminho) + sufixo)
            try:
                total += arquivo.stat().st_size
            except OSError:
                continue
        return round(total / (1024 * 1024), 2)

    def versao_schema(self) -> int:
        return int(self.escalar("PRAGMA user_version", padrao=0))

    def definir_versao_schema(self, versao: int) -> None:
        with self.transacao() as conn:
            conn.execute(f"PRAGMA user_version={int(versao)}")

    def integridade_ok(self) -> bool:
        return str(self.escalar("PRAGMA integrity_check", padrao="erro")).lower() == "ok"


# Instância única usada por toda a aplicação.
banco = Banco()


def _pasta_sql() -> Path:
    """Pasta dos arquivos .sql, funcionando também dentro do executável."""
    import sys

    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
        for candidata in (base / "app" / "db", base / "db", base):
            if (candidata / "schema.sql").exists():
                return candidata
        return base / "app" / "db"
    return Path(__file__).resolve().parent


def caminho_schema() -> Path:
    """Localiza o schema.sql (esquema inicial, versão 1)."""
    return _pasta_sql() / "schema.sql"


def caminho_sql(nome: str) -> Path:
    """Localiza uma migração em app/db/sql/<nome>."""
    return _pasta_sql() / "sql" / nome
