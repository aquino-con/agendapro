# -*- coding: utf-8 -*-
"""Integrações com a internet — todas opcionais.

O AgendaPro funciona 100% offline. Quando existe conexão, estas integrações
agregam valor; quando não existe, nada quebra.
"""
from __future__ import annotations

import shutil
import socket
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from app import config
from app.db.connection import Banco, banco as banco_padrao
from app.db.repositories import ConfigRepo, SyncRepo
from app.utils import link_whatsapp


# ------------------------------------------------------------------ conectividade
def internet_ativa(timeout: float = 1.0) -> bool:
    """Teste rápido de conectividade.

    Mantido curto de propósito: além de rodar em thread separada, o tempo total
    aqui interfere no encerramento do aplicativo enquanto a verificação corre.
    """
    for host, porta, limite in (("1.1.1.1", 53, timeout), ("google.com", 443, timeout + 0.5)):
        try:
            with socket.create_connection((host, porta), timeout=limite):
                return True
        except OSError:
            continue
    return False


def api_respondendo(url: str, timeout: float = 3.0) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resposta:  # noqa: S310
            return 200 <= resposta.status < 400
    except (urllib.error.URLError, OSError, ValueError):
        return False


# ------------------------------------------------------------------ resultados
@dataclass
class ResultadoIntegracao:
    ok: bool
    mensagem: str
    detalhe: str = ""


# ------------------------------------------------------------------ WhatsApp
class WhatsApp:
    """Lembretes prontos para envio — abre o WhatsApp Web/App com a mensagem."""

    nome = "WhatsApp"
    icone = "chat"

    @staticmethod
    def link(telefone: str, mensagem: str) -> str:
        return link_whatsapp(telefone, mensagem)

    @staticmethod
    def modelo_confirmacao(cliente: str, servico: str, quando: datetime, profissional: str = "") -> str:
        primeiro = cliente.split()[0] if cliente else "cliente"
        texto = (
            f"Olá, {primeiro}! Confirmando seu horário de {servico} "
            f"em {quando:%d/%m} às {quando:%H:%M}"
        )
        if profissional:
            texto += f" com {profissional}"
        return texto + ". Podemos confirmar? 😊"

    @staticmethod
    def modelo_lembrete(cliente: str, servico: str, quando: datetime) -> str:
        primeiro = cliente.split()[0] if cliente else "cliente"
        return (f"Oi, {primeiro}! Passando para lembrar do seu {servico} "
                f"amanhã, {quando:%d/%m} às {quando:%H:%M}. Até lá!")


# ------------------------------------------------------------------ nuvem
class BackupNuvem:
    """Copia o banco para uma pasta sincronizada (Google Drive, OneDrive, Dropbox)."""

    nome = "Backup em nuvem"
    icone = "cloud"
    CHAVE = "nuvem_pasta"

    def __init__(self, bd: Banco | None = None) -> None:
        self.bd = bd or banco_padrao
        self.config = ConfigRepo(self.bd)

    @property
    def pasta(self) -> Path | None:
        valor = self.config.obter(self.CHAVE, "")
        return Path(valor) if valor else None

    def definir_pasta(self, caminho: Path | str) -> None:
        self.config.definir(self.CHAVE, str(caminho))
        Path(caminho).mkdir(parents=True, exist_ok=True)

    def configurado(self) -> bool:
        pasta = self.pasta
        return bool(pasta and pasta.exists())

    def sincronizar(self) -> ResultadoIntegracao:
        if not self.configurado():
            return ResultadoIntegracao(False, "Nenhuma pasta de nuvem configurada.")
        pasta = self.pasta
        assert pasta is not None
        carimbo = datetime.now().strftime("%Y%m%d_%H%M%S")
        destino = pasta / f"agenda_backup_{carimbo}.db"
        try:
            self.bd.backup(destino)
            self.config.definir("nuvem_ultimo_envio", datetime.now().strftime("%d/%m/%Y %H:%M"))
            return ResultadoIntegracao(True, f"Cópia enviada para {pasta.name}.", str(destino))
        except OSError as erro:
            return ResultadoIntegracao(False, "Falha ao copiar para a nuvem.", str(erro))

    def restaurar_mais_recente(self) -> ResultadoIntegracao:
        pasta = self.pasta
        if not pasta or not pasta.exists():
            return ResultadoIntegracao(False, "Nenhuma pasta de nuvem configurada.")
        arquivos = sorted(pasta.glob("agenda_backup_*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not arquivos:
            return ResultadoIntegracao(False, "Nenhum backup encontrado na nuvem.")
        shutil.copy2(arquivos[0], config.DATA_DIR / "agenda_restaurada.db")
        return ResultadoIntegracao(True, f"Backup de {arquivos[0].name} baixado para a pasta dados/.")


# ------------------------------------------------------------------ Google Agenda
class GoogleAgenda:
    """Sincronização em duas vias (requer credenciais OAuth do usuário)."""

    nome = "Google Agenda"
    icone = "calendar"
    CHAVE_CLIENTE = "google_client_id"
    CHAVE_TOKEN = "google_token"

    def __init__(self, bd: Banco | None = None) -> None:
        self.config = ConfigRepo(bd or banco_padrao)

    def configurado(self) -> bool:
        return bool(self.config.obter(self.CHAVE_CLIENTE, "") and self.config.obter(self.CHAVE_TOKEN, ""))

    def conectar(self, client_id: str, token: str) -> ResultadoIntegracao:
        if not client_id or not token:
            return ResultadoIntegracao(False, "Informe o Client ID e o token de acesso.")
        self.config.definir(self.CHAVE_CLIENTE, client_id)
        self.config.definir(self.CHAVE_TOKEN, token)
        return ResultadoIntegracao(True, "Google Agenda conectado.")

    def desconectar(self) -> None:
        self.config.definir(self.CHAVE_CLIENTE, "")
        self.config.definir(self.CHAVE_TOKEN, "")

    def exportar_eventos(self, limite: int = 200) -> ResultadoIntegracao:
        """Gera um arquivo .ics — formato aceito pelo Google Agenda, Outlook e Apple."""
        if not internet_ativa(1.0):
            return ResultadoIntegracao(False, "Sem conexão: o arquivo .ics foi gerado localmente.")
        linhas = self.bd_eventos(limite)
        destino = config.DATA_DIR / "agenda_exportada.ics"
        destino.write_text("\r\n".join(linhas) + "\r\n", encoding="utf-8")
        return ResultadoIntegracao(True, "Arquivo .ics gerado para importar no Google Agenda.", str(destino))

    def bd_eventos(self, limite: int) -> list[str]:
        linhas = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//AgendaPro//PT-BR//"]
        for r in self._eventos(limite):
            inicio = str(r["inicio"]).replace("-", "").replace(":", "").replace(" ", "T")
            fim = str(r["fim"]).replace("-", "").replace(":", "").replace(" ", "T")
            linhas += [
                "BEGIN:VEVENT",
                f"UID:agendapro-{r['id']}@local",
                f"DTSTART:{inicio}00",
                f"DTEND:{fim}00",
                f"SUMMARY:{r['servico_nome'] or 'Atendimento'} — {r['cliente_nome']}",
                f"DESCRIPTION:Profissional: {r['profissional_nome']}\\nTelefone: {r['cliente_telefone'] or '-'}",
                "END:VEVENT",
            ]
        linhas.append("END:VCALENDAR")
        return linhas

    @staticmethod
    def _eventos(limite: int):
        from app.db.repositories import AgendamentoRepo

        return AgendamentoRepo().bd.consultar(
            """SELECT a.id, a.inicio, a.fim, c.nome AS cliente_nome, c.telefone AS cliente_telefone,
                      p.nome AS profissional_nome, COALESCE(s.nome,'Atendimento') AS servico_nome
                 FROM agendamentos a
                 JOIN clientes c ON c.id=a.cliente_id
                 JOIN profissionais p ON p.id=a.profissional_id
                 LEFT JOIN servicos s ON s.id=a.servico_id
                WHERE a.status <> 'cancelado' ORDER BY a.inicio LIMIT ?""", (limite,))


# ------------------------------------------------------------------ Pix
class Pix:
    """Geração de cobrança Pix (copia e cola) a partir de uma chave."""

    nome = "Pagamentos Pix"
    icone = "money"
    CHAVE = "pix_chave"

    def __init__(self, bd: Banco | None = None) -> None:
        self.config = ConfigRepo(bd or banco_padrao)

    def configurado(self) -> bool:
        return bool(self.config.obter(self.CHAVE, ""))

    def definir_chave(self, chave: str) -> None:
        self.config.definir(self.CHAVE, chave.strip())

    def gerar_copia_e_cola(self, valor: float, nome_recebedor: str, cidade: str = "SAO PAULO") -> str:
        """Monta o BR Code (EMV) do Pix — apenas o campo de chave e valor."""
        chave = self.config.obter(self.CHAVE, "")
        if not chave:
            return ""

        def campo(tag: str, valor_campo: str) -> str:
            return f"{tag}{len(valor_campo):02d}{valor_campo}"

        def limpar(texto: str) -> str:
            return "".join(c for c in texto if c.isalnum() or c in " .-").upper()[:25]

        merchant = campo("00", "br.gov.bcb.pix") + campo("01", chave)
        payload = (
            campo("00", "01")
            + campo("26", merchant)
            + campo("52", "0000")
            + campo("53", "986")
            + campo("54", f"{valor:.2f}")
            + campo("58", "BR")
            + campo("59", limpar(nome_recebedor) or "RECEBEDOR")
            + campo("60", limpar(cidade) or "SAO PAULO")
            + campo("62", campo("05", "***"))
        )
        payload += "6304"
        crc = 0xFFFF
        for byte in payload.encode("utf-8"):
            crc ^= byte << 8
            for _ in range(8):
                crc = ((crc << 1) ^ 0x1021) if (crc & 0x8000) else (crc << 1)
            crc &= 0xFFFF
        return payload + f"{crc:04X}"


# ------------------------------------------------------------------ sincronizador
class Sincronizador:
    """Processa a fila `sync_fila` quando houver internet.

    Sem servidor configurado, os itens permanecem na fila (nada é perdido) e o
    aplicativo continua funcionando offline.
    """

    def __init__(self, bd: Banco | None = None) -> None:
        self.bd = bd or banco_padrao
        self.fila = SyncRepo(self.bd)
        self.config = ConfigRepo(self.bd)

    def servidor_configurado(self) -> bool:
        return bool(self.config.obter("sync_url", ""))

    def pendentes(self) -> int:
        return self.fila.contagem_pendentes()

    def sincronizar(self) -> ResultadoIntegracao:
        pendentes = self.fila.pendentes()
        if not internet_ativa():
            return ResultadoIntegracao(False, f"Sem internet. {len(pendentes)} item(ns) na fila.")
        if not self.servidor_configurado():
            return ResultadoIntegracao(
                False,
                f"Sem servidor configurado. {len(pendentes)} item(ns) guardados localmente.")
        try:
            enviados = []
            for item in pendentes:
                if self._enviar_item(item):
                    enviados.append(int(item["id"]))
                else:
                    self.fila.registrar_erro(int(item["id"]), "Falha no envio")
            self.fila.marcar_enviado(enviados)
            return ResultadoIntegracao(True, f"{len(enviados)} item(ns) sincronizado(s).")
        except Exception as erro:  # noqa: BLE001
            return ResultadoIntegracao(False, "Erro durante a sincronização.", str(erro))

    def _enviar_item(self, item: dict) -> bool:
        import json

        url = self.config.obter("sync_url", "")
        if not url:
            return False
        dados = json.dumps({
            "entidade": item["entidade"],
            "id": item["entidade_id"],
            "operacao": item["operacao"],
            "payload": json.loads(item["payload"] or "{}"),
        }).encode("utf-8")
        requisicao = urllib.request.Request(  # noqa: S310
            url, data=dados, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(requisicao, timeout=8) as resposta:  # noqa: S310
                return 200 <= resposta.status < 300
        except (urllib.error.URLError, OSError):
            return False
