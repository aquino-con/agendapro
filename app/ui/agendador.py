# -*- coding: utf-8 -*-
"""Agendador da interface: backup do dia, sincronização e avisos periódicos.

O trabalho de rede roda em uma thread separada para a janela nunca "congelar"
enquanto o sistema testa a conexão.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Signal

from app.db.connection import Banco, banco as banco_padrao
from app.services import rotinas

# 5 minutos: frequência das verificações leves (backup do dia, fila, lembretes)
INTERVALO_PADRAO_MS = 5 * 60 * 1000


class _SinaisRede(QObject):
    pronto = Signal(dict)
    backup = Signal(str)


class _TarefaRede(QRunnable):
    """Executa as verificações que dependem de internet fora da thread da interface."""

    def __init__(self, bd: Banco, sinais: _SinaisRede):
        super().__init__()
        self.bd = bd
        self.sinais = sinais

    def run(self) -> None:  # pragma: no cover - depende de rede
        try:
            self.sinais.pronto.emit(rotinas.verificar_tudo(self.bd))
        except Exception:  # noqa: BLE001 - rotina de fundo nunca deve derrubar o app
            self.sinais.pronto.emit({})


class Agendador(QObject):
    """Dispara as rotinas automáticas e avisa a interface do resultado."""

    situacao_atualizada = Signal(dict)
    backup_realizado = Signal(str)

    def __init__(self, bd: Banco | None = None, pai: QObject | None = None,
                 intervalo_ms: int = INTERVALO_PADRAO_MS):
        super().__init__(pai)
        self.bd = bd or banco_padrao
        self.intervalo_ms = intervalo_ms
        self._pool = QThreadPool.globalInstance()
        self._sinais = _SinaisRede()
        self._sinais.pronto.connect(self.situacao_atualizada.emit)
        self._sinais.backup.connect(self.backup_realizado.emit)
        self._ocupado = False
        self._timer = QTimer(self)
        self._timer.setInterval(intervalo_ms)
        self._timer.timeout.connect(self.executar)

    # ------------------------------------------------------------- ciclo de vida
    def iniciar(self) -> None:
        """Faz o backup do dia na abertura e passa a verificar periodicamente."""
        self._backup_do_dia()
        self.executar()
        self._timer.start()

    def parar(self) -> None:
        self._timer.stop()

    # ------------------------------------------------------------- rotinas
    def _backup_do_dia(self) -> None:
        try:
            destino = rotinas.backup_automatico(self.bd)
        except Exception:  # noqa: BLE001
            return
        if destino is not None:
            self._sinais.backup.emit(str(destino))

    def executar(self) -> None:
        self._backup_do_dia()
        self.verificar_rede()

    def verificar_rede(self) -> None:
        if self._ocupado:
            return
        self._ocupado = True
        self._pool.start(_TarefaRede(self.bd, self._sinais))

    def liberar_rede(self) -> None:
        """Chamado pela interface quando a tarefa de rede termina."""
        self._ocupado = False
