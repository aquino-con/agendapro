# -*- coding: utf-8 -*-
"""Configurações: empresa, horários, banco local, integrações e preferências."""
from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime

from PySide6.QtCore import QTime, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QGridLayout, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QSpinBox, QTimeEdit, QVBoxLayout, QWidget,
)

from app import config, utils
from app.db.repositories import ConfigRepo, HorarioRepo, SyncRepo
from app.services import backup, integracoes, pdv as regras_pdv, rotinas
from app.ui import icons, theme
from app.ui.pagina import PaginaRolavel
from app.ui.widgets import Card, CabecalhoCard, Chip, Divisor, botao, botao_primario, rotulo

DIAS = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]


class PaginaConfiguracoes(PaginaRolavel):
    titulo = "Configurações"
    subtitulo = "Preferências do sistema, integrações e banco de dados local"
    acao_principal = None
    icone_acao = "gear"

    def __init__(self, janela, pai: QWidget | None = None):
        super().__init__(janela, pai)
        self.config = ConfigRepo(self.bd)
        self.horarios = HorarioRepo(self.bd)
        self._montar()

    # ------------------------------------------------------------- montagem
    def _montar(self) -> None:
        corpo = self.corpo
        linha1 = QHBoxLayout()
        linha1.setSpacing(16)
        linha1.addWidget(self._cartao_empresa(), 3)
        linha1.addWidget(self._cartao_integracoes(), 2)
        corpo.addLayout(linha1)

        linha2 = QHBoxLayout()
        linha2.setSpacing(16)
        linha2.addWidget(self._cartao_horarios(), 3)
        linha2.addWidget(self._cartao_banco(), 2)
        corpo.addLayout(linha2)

        linha3 = QHBoxLayout()
        linha3.setSpacing(16)
        linha3.addWidget(self._cartao_pdv(), 1)
        corpo.addLayout(linha3)

    def _cartao_pdv(self) -> Card:
        """Regras de venda: desconto e política de estoque insuficiente."""
        cartao = Card()
        cartao.corpo().addWidget(CabecalhoCard(
            "Regras do PDV", "Valem para toda venda de produtos"))
        cartao.corpo().addWidget(Divisor())

        grade = QFormLayout()
        grade.setSpacing(10)

        self.campo_desconto_max = QDoubleSpinBox()
        self.campo_desconto_max.setRange(0, 100)
        self.campo_desconto_max.setDecimals(1)
        self.campo_desconto_max.setSuffix(" %")
        self.campo_desconto_max.setMinimumHeight(36)
        self.campo_desconto_max.setToolTip(
            "Descontos acima deste percentual exigem autorização do responsável")

        self.combo_politica_estoque = QComboBox()
        self.combo_politica_estoque.setMinimumHeight(36)
        for chave, texto in regras_pdv.POLITICAS:
            self.combo_politica_estoque.addItem(texto, chave)

        self.campo_favoritos = QSpinBox()
        self.campo_favoritos.setRange(4, 40)
        self.campo_favoritos.setSuffix(" produtos")
        self.campo_favoritos.setMinimumHeight(36)

        grade.addRow(rotulo("Desconto máximo sem autorização", "Rotulo"), self.campo_desconto_max)
        grade.addRow(rotulo("Estoque insuficiente", "Rotulo"), self.combo_politica_estoque)
        grade.addRow(rotulo("Atalhos no PDV", "Rotulo"), self.campo_favoritos)
        cartao.corpo().addLayout(grade)

        self.lb_pdv = QLabel("")
        self.lb_pdv.setWordWrap(True)
        self.lb_pdv.setObjectName("SubTitulo")
        cartao.corpo().addWidget(self.lb_pdv)

        salvar = botao_primario("Salvar regras do PDV", "check")
        salvar.clicked.connect(self._salvar_pdv)
        linha = QHBoxLayout()
        linha.addWidget(salvar)
        linha.addStretch(1)
        cartao.corpo().addLayout(linha)
        cartao.corpo().addStretch(1)
        return cartao

    def _cartao_empresa(self) -> Card:
        cartao = Card()
        cartao.corpo().addWidget(CabecalhoCard(
            "Dados da empresa", "Aparecem nos comprovantes e nas mensagens automáticas"))
        cartao.corpo().addWidget(Divisor())
        formulario = QFormLayout()
        formulario.setSpacing(10)
        self.campo_nome = QLineEdit()
        self.campo_documento = QLineEdit()
        self.campo_telefone = QLineEdit()
        self.campo_endereco = QLineEdit()
        self.campo_email = QLineEdit()
        self.campo_fuso = QLineEdit()
        for widget in (self.campo_nome, self.campo_documento, self.campo_telefone,
                       self.campo_endereco, self.campo_email, self.campo_fuso):
            widget.setMinimumHeight(38)
        formulario.addRow("Nome", self.campo_nome)
        formulario.addRow("CNPJ / CPF", self.campo_documento)
        formulario.addRow("Telefone / WhatsApp", self.campo_telefone)
        formulario.addRow("Endereço", self.campo_endereco)
        formulario.addRow("E-mail", self.campo_email)
        formulario.addRow("Fuso horário", self.campo_fuso)
        formulario.addRow("", QLabel(""))
        cartao.corpo().addLayout(formulario)
        salvar = botao_primario("Salvar dados", "check")
        salvar.clicked.connect(self._salvar_empresa)
        linha = QHBoxLayout()
        linha.addWidget(salvar)
        linha.addStretch(1)
        cartao.corpo().addLayout(linha)
        cartao.corpo().addStretch(1)
        return cartao

    def _cartao_horarios(self) -> Card:
        cartao = Card()
        cartao.corpo().addWidget(CabecalhoCard(
            "Horário de funcionamento", "Define os horários oferecidos no agendamento"))
        cartao.corpo().addWidget(Divisor())
        grade = QGridLayout()
        grade.setSpacing(8)
        for coluna, titulo in enumerate(["Dia", "Abre", "Fecha", "Intervalo", "Ativo"]):
            etiqueta = QLabel(titulo)
            etiqueta.setObjectName("Rotulo")
            grade.addWidget(etiqueta, 0, coluna)
        self.linhas_horario: list[dict] = []
        for indice, nome in enumerate(DIAS):
            ativo = QCheckBox()
            abre = QTimeEdit()
            fecha = QTimeEdit()
            intervalo_i = QTimeEdit()
            intervalo_f = QTimeEdit()
            for campo in (abre, fecha, intervalo_i, intervalo_f):
                campo.setDisplayFormat("HH:mm")
                campo.setMinimumHeight(34)
            grade.addWidget(QLabel(nome), indice + 1, 0)
            grade.addWidget(abre, indice + 1, 1)
            grade.addWidget(fecha, indice + 1, 2)
            faixa = QWidget()
            faixa_layout = QHBoxLayout(faixa)
            faixa_layout.setContentsMargins(0, 0, 0, 0)
            faixa_layout.setSpacing(4)
            faixa_layout.addWidget(intervalo_i)
            traco = QLabel("até")
            traco.setObjectName("SubTitulo")
            faixa_layout.addWidget(traco)
            faixa_layout.addWidget(intervalo_f)
            grade.addWidget(faixa, indice + 1, 3)
            grade.addWidget(ativo, indice + 1, 4, alignment=Qt.AlignCenter)
            self.linhas_horario.append({"ativo": ativo, "abre": abre, "fecha": fecha,
                                        "intervalo_i": intervalo_i, "intervalo_f": intervalo_f})
        cartao.corpo().addLayout(grade)
        salvar = botao_primario("Salvar horários", "check")
        salvar.clicked.connect(self._salvar_horarios)
        linha = QHBoxLayout()
        linha.addWidget(salvar)
        linha.addStretch(1)
        cartao.corpo().addLayout(linha)
        cartao.corpo().addStretch(1)
        return cartao

    def _cartao_banco(self) -> Card:
        cartao = Card()
        cartao.corpo().addWidget(CabecalhoCard(
            "Dados locais (SQLite)", "O banco fica no seu computador, com backup automático"))
        cartao.corpo().addWidget(Divisor())

        caixa = QLabel()
        caixa.setWordWrap(True)
        caixa.setStyleSheet(
            f"background: #F8FAFD; border: 1px solid {theme.cor('border2')};"
            f" border-radius: 10px; padding: 12px; color: {theme.cor('sub')};")
        cartao.corpo().addWidget(caixa)
        self.lb_caminho = caixa

        self.lb_integridade = QLabel("")
        self.lb_integridade.setObjectName("SubTitulo")
        cartao.corpo().addWidget(self.lb_integridade)

        # rotinas automáticas
        self.check_backup = QCheckBox("Backup automático diário ao abrir o sistema")
        self.check_backup.setChecked(True)
        self.check_backup.toggled.connect(self._salvar_rotinas)
        cartao.corpo().addWidget(self.check_backup)

        linha_retencao = QHBoxLayout()
        linha_retencao.setSpacing(8)
        linha_retencao.addWidget(QLabel("Manter backups por"))
        self.campo_retencao = QSpinBox()
        self.campo_retencao.setRange(1, 3650)
        self.campo_retencao.setSuffix(" dias")
        self.campo_retencao.setValue(rotinas.DIAS_RETENCAO_PADRAO)
        self.campo_retencao.setMinimumHeight(34)
        self.campo_retencao.valueChanged.connect(self._salvar_rotinas)
        linha_retencao.addWidget(self.campo_retencao)
        linha_retencao.addStretch(1)
        cartao.corpo().addLayout(linha_retencao)

        self.check_sync = QCheckBox("Sincronizar automaticamente quando houver internet")
        self.check_sync.setChecked(True)
        self.check_sync.toggled.connect(self._salvar_rotinas)
        cartao.corpo().addWidget(self.check_sync)

        self.lb_backup = QLabel("")
        self.lb_backup.setObjectName("SubTitulo")
        self.lb_backup.setWordWrap(True)
        cartao.corpo().addWidget(self.lb_backup)

        grade = QGridLayout()
        grade.setSpacing(8)
        b_backup = botao("Fazer backup agora", "download")
        b_backup.clicked.connect(self._backup_agora)
        b_restaurar = botao("Restaurar backup", "upload")
        b_restaurar.clicked.connect(self._restaurar)
        b_exportar = botao("Exportar .db", "download")
        b_exportar.clicked.connect(self._exportar_banco)
        b_pasta = botao("Abrir pasta de dados", "cloud")
        b_pasta.clicked.connect(self._abrir_pasta)
        grade.addWidget(b_backup, 0, 0)
        grade.addWidget(b_restaurar, 0, 1)
        grade.addWidget(b_exportar, 1, 0)
        grade.addWidget(b_pasta, 1, 1)
        cartao.corpo().addLayout(grade)
        cartao.corpo().addStretch(1)
        return cartao

    def _cartao_integracoes(self) -> Card:
        cartao = Card()
        cartao.corpo().addWidget(CabecalhoCard(
            "Integrações e internet", "Todas opcionais — o sistema funciona offline"))
        cartao.corpo().addWidget(Divisor())

        self.lb_conexao = QLabel("")
        self.lb_conexao.setWordWrap(True)
        cartao.corpo().addWidget(self.lb_conexao)

        formulario = QFormLayout()
        formulario.setSpacing(10)
        self.campo_chave_pix = QLineEdit()
        self.campo_chave_pix.setMinimumHeight(36)
        self.campo_nuvem = QLineEdit()
        self.campo_nuvem.setMinimumHeight(36)
        self.campo_nuvem.setPlaceholderText("Ex.: C:\\Users\\voce\\Google Drive\\AgendaPro")
        self.campo_sync = QLineEdit()
        self.campo_sync.setMinimumHeight(36)
        self.campo_sync.setPlaceholderText("https://seu-servidor/api/sync (opcional)")
        formulario.addRow("Chave Pix", self.campo_chave_pix)
        formulario.addRow("Pasta na nuvem", self.campo_nuvem)
        formulario.addRow("Servidor de sincronização", self.campo_sync)
        cartao.corpo().addLayout(formulario)

        linha = QHBoxLayout()
        b_pasta_nuvem = botao("Escolher pasta", "cloud")
        b_pasta_nuvem.clicked.connect(self._escolher_pasta_nuvem)
        b_backup_nuvem = botao("Enviar backup", "upload")
        b_backup_nuvem.clicked.connect(self._backup_nuvem)
        b_ics = botao("Exportar .ics", "calendar")
        b_ics.clicked.connect(self._exportar_ics)
        linha.addWidget(b_pasta_nuvem)
        linha.addWidget(b_backup_nuvem)
        linha.addWidget(b_ics)
        cartao.corpo().addLayout(linha)

        salvar = botao_primario("Salvar integrações", "check")
        salvar.clicked.connect(self._salvar_integracoes)
        linha2 = QHBoxLayout()
        linha2.addWidget(salvar)
        linha2.addStretch(1)
        cartao.corpo().addLayout(linha2)

        self.lb_pendentes = QLabel("")
        self.lb_pendentes.setObjectName("SubTitulo")
        cartao.corpo().addWidget(self.lb_pendentes)
        cartao.corpo().addStretch(1)
        return cartao

    # ------------------------------------------------------------- atualização
    def atualizar(self) -> None:
        self.campo_nome.setText(self.config.obter("empresa_nome", ""))
        self.campo_documento.setText(self.config.obter("empresa_documento", ""))
        self.campo_telefone.setText(self.config.obter("empresa_telefone", ""))
        self.campo_endereco.setText(self.config.obter("empresa_endereco", ""))
        self.campo_email.setText(self.config.obter("empresa_email", ""))
        self.campo_fuso.setText(self.config.obter("empresa_fuso", config.FUSO_PADRAO))

        for linha, horario in zip(self.linhas_horario, self.horarios.listar()):
            linha["ativo"].setChecked(bool(horario.ativo))
            linha["abre"].setTime(self._tempo(horario.abre))
            linha["fecha"].setTime(self._tempo(horario.fecha))
            linha["intervalo_i"].setTime(self._tempo(horario.intervalo_i))
            linha["intervalo_f"].setTime(self._tempo(horario.intervalo_f))

        online = integracoes.internet_ativa()
        self.lb_conexao.setText(
            ("●  Conexão ativa — sincronização e lembretes podem ser enviados pela internet."
             if online else
             "●  Sem internet agora — todos os recursos continuam funcionando localmente.")
            + "  Os dados só saem do computador com sua autorização.")
        self.lb_conexao.setStyleSheet(
            f"color: {theme.cor('green') if online else theme.cor('amber')}; font-size: 12px;")

        self.lb_caminho.setText(
            f"<b>{self.bd.caminho}</b><br>Tamanho: {self.bd.tamanho_mb()} MB · "
            f"versão do esquema: {self.bd.versao_schema()} · "
            f"última verificação: {datetime.now():%d/%m/%Y %H:%M}")
        self.lb_integridade.setText(
            "Integridade do banco: OK" if self.bd.integridade_ok()
            else "Atenção: falha na verificação de integridade do banco.")

        self.campo_chave_pix.setText(self.config.obter("pix_chave", ""))
        self.campo_nuvem.setText(self.config.obter("nuvem_pasta", ""))
        self.campo_sync.setText(self.config.obter("sync_url", ""))

        # rotinas automáticas (sem disparar gravação ao carregar a tela)
        for widget, valor in ((self.check_backup, rotinas.backup_habilitado(self.bd)),
                              (self.check_sync, rotinas.sincronizacao_habilitada(self.bd))):
            widget.blockSignals(True)
            widget.setChecked(bool(valor))
            widget.blockSignals(False)
        self.campo_retencao.blockSignals(True)
        self.campo_retencao.setValue(rotinas.dias_de_retencao(self.bd))
        self.campo_retencao.blockSignals(False)

        info = rotinas.ultimo_backup(self.bd)
        pendentes = SyncRepo(self.bd).contagem_pendentes()
        self.lb_backup.setText(
            f"Último backup: {utils.data_br(info['data']) if info['data'] else 'nenhum ainda'} · "
            f"{info['quantidade']} arquivo(s) em dados/backups · "
            f"{rotinas.dias_de_retencao(self.bd)} dias de retenção.")
        self.lb_pendentes.setText(
            f"Fila de sincronização: {pendentes} item(ns) aguardando envio. "
            f"Backups: {len(backup.listar_backups())} arquivo(s) em dados/backups.")

        config_pdv = regras_pdv.configuracao(self.bd)
        self.campo_desconto_max.setValue(config_pdv.desconto_maximo)
        indice = self.combo_politica_estoque.findData(config_pdv.politica_estoque)
        if indice >= 0:
            self.combo_politica_estoque.setCurrentIndex(indice)
        self.campo_favoritos.setValue(config_pdv.favoritos)
        self.lb_pdv.setText(
            f"Hoje: desconto acima de {config_pdv.desconto_maximo:.1f}% pede autorização com "
            f"motivo registrado em auditoria. Estoque insuficiente: "
            f"{config_pdv.rotulo_politica.lower()}.")

    def _salvar_pdv(self) -> None:
        regras_pdv.salvar_configuracao(
            self.bd,
            desconto_maximo=self.campo_desconto_max.value(),
            politica_estoque=self.combo_politica_estoque.currentData(),
            favoritos=self.campo_favoritos.value())
        self.atualizar()
        QMessageBox.information(self, "Regras salvas",
                                "As regras do PDV foram atualizadas.")

    def _salvar_rotinas(self) -> None:
        """Grava as preferências de backup/sincronização assim que mudam."""
        self.config.definir(rotinas.CHAVE_BACKUP_ATIVO,
                            "1" if self.check_backup.isChecked() else "0")
        self.config.definir(rotinas.CHAVE_SYNC_ATIVO,
                            "1" if self.check_sync.isChecked() else "0")
        self.config.definir(rotinas.CHAVE_BACKUP_DIAS, str(self.campo_retencao.value()))
        self.atualizar()

    @staticmethod
    def _tempo(texto) -> QTime:
        if not texto:
            return QTime(0, 0)
        try:
            horas, minutos = str(texto).split(":")[:2]
            return QTime(int(horas), int(minutos))
        except ValueError:
            return QTime(0, 0)

    # ------------------------------------------------------------- ações
    def _salvar_empresa(self) -> None:
        for chave, campo in (("empresa_nome", self.campo_nome),
                             ("empresa_documento", self.campo_documento),
                             ("empresa_telefone", self.campo_telefone),
                             ("empresa_endereco", self.campo_endereco),
                             ("empresa_email", self.campo_email),
                             ("empresa_fuso", self.campo_fuso)):
            self.config.definir(chave, campo.text().strip())
        QMessageBox.information(self, "Dados salvos", "As informações da empresa foram atualizadas.")

    def _salvar_horarios(self) -> None:
        from app.domain.models import HorarioFuncionamento

        for indice, linha in enumerate(self.linhas_horario):
            self.horarios.salvar(HorarioFuncionamento(
                dia_semana=indice,
                abre=linha["abre"].time().toString("HH:mm"),
                fecha=linha["fecha"].time().toString("HH:mm"),
                intervalo_i=linha["intervalo_i"].time().toString("HH:mm"),
                intervalo_f=linha["intervalo_f"].time().toString("HH:mm"),
                ativo=1 if linha["ativo"].isChecked() else 0))
        QMessageBox.information(self, "Horários salvos",
                                "A agenda já está usando os novos horários de funcionamento.")
        self.janela.atualizar_tudo()

    def _backup_agora(self) -> None:
        destino = backup.fazer_backup(self.bd)
        self.atualizar()
        QMessageBox.information(self, "Backup concluído", f"Arquivo criado em:\n{destino}")

    def _restaurar(self) -> None:
        itens = backup.listar_backups()
        if not itens:
            QMessageBox.information(self, "Sem backups",
                                    "Nenhum backup encontrado em dados/backups.")
            return
        caminho, _ = QFileDialog.getOpenFileName(
            self, "Escolha o backup", str(config.BACKUP_DIR), "Banco SQLite (*.db)")
        if not caminho:
            return
        if QMessageBox.question(
                self, "Restaurar backup",
                "Os dados atuais serão substituídos pelos do backup escolhido. Continuar?"
        ) != QMessageBox.Yes:
            return
        backup.restaurar(caminho, self.bd)
        self.janela.atualizar_tudo()
        QMessageBox.information(self, "Backup restaurado",
                                "Os dados foram restaurados. Faça backup antes de grandes mudanças.")

    def _exportar_banco(self) -> None:
        caminho, _ = QFileDialog.getSaveFileName(
            self, "Exportar banco", str(config.DATA_DIR / "agenda_exportada.db"),
            "Banco SQLite (*.db)")
        if not caminho:
            return
        backup.exportar_banco(caminho, self.bd)
        QMessageBox.information(self, "Banco exportado", f"Arquivo salvo em:\n{caminho}")

    def _abrir_pasta(self) -> None:
        config.garantir_pastas()
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(config.DATA_DIR)))

    def _escolher_pasta_nuvem(self) -> None:
        pasta = QFileDialog.getExistingDirectory(self, "Escolha a pasta sincronizada na nuvem",
                                                 self.campo_nuvem.text() or str(config.DATA_DIR))
        if pasta:
            self.campo_nuvem.setText(pasta)

    def _backup_nuvem(self) -> None:
        nuvem = integracoes.BackupNuvem(self.bd)
        if self.campo_nuvem.text().strip():
            nuvem.definir_pasta(self.campo_nuvem.text().strip())
        resultado = nuvem.sincronizar()
        self.atualizar()
        (QMessageBox.information if resultado.ok else QMessageBox.warning)(
            self, "Backup em nuvem", resultado.mensagem + ("\n" + resultado.detalhe if resultado.detalhe else ""))

    def _exportar_ics(self) -> None:
        google = integracoes.GoogleAgenda(self.bd)
        resultado = google.exportar_eventos()
        (QMessageBox.information if resultado.ok else QMessageBox.warning)(
            self, "Exportar agenda", resultado.mensagem + ("\n" + resultado.detalhe if resultado.detalhe else ""))

    def _salvar_integracoes(self) -> None:
        self.config.definir("pix_chave", self.campo_chave_pix.text().strip())
        self.config.definir("nuvem_pasta", self.campo_nuvem.text().strip())
        self.config.definir("sync_url", self.campo_sync.text().strip())
        self.atualizar()
        QMessageBox.information(self, "Integrações salvas",
                                "As configurações de integração foram atualizadas.")
