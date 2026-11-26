# -*- coding: utf-8 -*-
"""Rotinas automáticas: backup diário, retenção e sincronização em segundo plano.

As funções daqui são puras (não dependem da interface), para poderem ser
testadas e também chamadas por linha de comando ou por um agendador do Windows.
"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from app.db.connection import Banco, banco as banco_padrao
from app.db.repositories import ConfigRepo, LembreteRepo, SyncRepo
from app.services import backup as servico_backup
from app.services.integracoes import ResultadoIntegracao, Sincronizador, internet_ativa

# chaves de configuração usadas por estas rotinas
CHAVE_BACKUP_ATIVO = "backup_automatico"
CHAVE_BACKUP_DIAS = "backup_reter_dias"
CHAVE_BACKUP_ULTIMO = "backup_ultimo"
CHAVE_SYNC_ATIVO = "sync_automatico"

DIAS_RETENCAO_PADRAO = 30


def backup_habilitado(bd: Banco | None = None) -> bool:
    return ConfigRepo(bd or banco_padrao).obter(CHAVE_BACKUP_ATIVO, "1") != "0"


def dias_de_retencao(bd: Banco | None = None) -> int:
    config = ConfigRepo(bd or banco_padrao)
    try:
        return max(1, int(float(config.obter(CHAVE_BACKUP_DIAS, str(DIAS_RETENCAO_PADRAO)))))
    except ValueError:
        return DIAS_RETENCAO_PADRAO


def backup_automatico(bd: Banco | None = None, forcar: bool = False,
                      hoje: date | None = None) -> Path | None:
    """Faz o backup do dia (uma vez por dia) e aplica a retenção configurada.

    Devolve o caminho do arquivo criado ou None quando não havia nada a fazer.
    """
    bd = bd or banco_padrao
    config = ConfigRepo(bd)
    hoje = hoje or date.today()

    if not forcar:
        if not backup_habilitado(bd):
            return None
        if config.obter(CHAVE_BACKUP_ULTIMO, "") == hoje.isoformat():
            return None

    destino = servico_backup.fazer_backup(bd)
    removidos = servico_backup.limpar_antigos(dias_de_retencao(bd), bd)
    config.definir(CHAVE_BACKUP_ULTIMO, hoje.isoformat())
    config.definir("backup_ultimo_arquivo", str(destino))
    config.definir("backup_ultimo_removidos", str(removidos))
    return destino


def ultimo_backup(bd: Banco | None = None) -> dict[str, str]:
    config = ConfigRepo(bd or banco_padrao)
    return {
        "data": config.obter(CHAVE_BACKUP_ULTIMO, ""),
        "arquivo": config.obter("backup_ultimo_arquivo", ""),
        "quantidade": str(len(servico_backup.listar_backups())),
    }


def sincronizacao_habilitada(bd: Banco | None = None) -> bool:
    return ConfigRepo(bd or banco_padrao).obter(CHAVE_SYNC_ATIVO, "1") != "0"


def sincronizar_agora(bd: Banco | None = None, forcar: bool = False,
                      online: bool | None = None) -> ResultadoIntegracao:
    """Tenta enviar a fila. Sem internet ou sem servidor, apenas informa a situação.

    `online` permite reaproveitar um teste de conexão já feito, evitando duas
    esperas de rede na mesma verificação.
    """
    bd = bd or banco_padrao
    if not forcar and not sincronizacao_habilitada(bd):
        return ResultadoIntegracao(False, "Sincronização automática desativada nas configurações.")
    if online is None:
        online = internet_ativa()
    if not online:
        pendentes = SyncRepo(bd).contagem_pendentes()
        return ResultadoIntegracao(
            False, f"Sem internet agora — {pendentes} alteração(ões) guardadas localmente.")
    if not Sincronizador(bd).servidor_configurado():
        pendentes = SyncRepo(bd).contagem_pendentes()
        return ResultadoIntegracao(
            False, f"Sem servidor configurado. {pendentes} item(ns) guardados localmente.")
    return Sincronizador(bd).sincronizar()


def lembretes_vencidos(bd: Banco | None = None) -> list[dict]:
    """Lembretes que já passaram da hora de envio e continuam pendentes."""
    return LembreteRepo(bd or banco_padrao).pendentes()


def marcar_lembrete_enviado(lembrete_id: int, bd: Banco | None = None) -> None:
    LembreteRepo(bd or banco_padrao).marcar(lembrete_id, "enviado")


def situacao(bd: Banco | None = None, online: bool | None = None) -> dict[str, object]:
    """Resumo usado pela barra lateral e pela barra de status."""
    bd = bd or banco_padrao
    info = ultimo_backup(bd)
    return {
        "online": internet_ativa() if online is None else online,
        "fila": SyncRepo(bd).contagem_pendentes(),
        "lembretes": len(lembretes_vencidos(bd)),
        "backup_data": info["data"],
        "backup_arquivo": info["arquivo"],
        "backup_quantidade": info["quantidade"],
        "backup_ativo": backup_habilitado(bd),
        "retencao_dias": dias_de_retencao(bd),
        "backup_hoje": info["data"] == date.today().isoformat(),
        "agora": datetime.now().strftime("%d/%m/%Y %H:%M"),
    }


def verificar_tudo(bd: Banco | None = None, forcar: bool = False) -> dict[str, object]:
    """Uma passada completa: testa a conexão uma única vez e sincroniza se possível."""
    bd = bd or banco_padrao
    online = internet_ativa()
    resultado = sincronizar_agora(bd, forcar=forcar, online=online)
    info = situacao(bd, online=online)
    info["sincronizacao"] = resultado.mensagem
    return info
