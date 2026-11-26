# -*- coding: utf-8 -*-
"""Relatórios: evolução, mix de serviços e desempenho da equipe."""
from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QMessageBox, QVBoxLayout, QWidget

from app import config, utils
from app.db.repositories import AgendamentoRepo, FinanceiroRepo, ProfissionalRepo, ServicoRepo
from app.services import backup
from app.ui import theme
from app.ui.charts import BarraProgresso, GraficoArea, GraficoBarrasHorizontais, GraficoRosca, Legenda
from app.ui.pagina import Pagina
from app.ui.widgets import Card, CabecalhoCard, Chip, Divisor, KpiCard, Segmentado, botao, item, tabela

PERIODOS = {"7 dias": 7, "30 dias": 30, "90 dias": 90}


class PaginaRelatorios(Pagina):
    titulo = "Relatórios"
    subtitulo = ""
    acao_principal = "Exportar relatório"
    icone_acao = "download"

    def __init__(self, janela, pai: QWidget | None = None):
        super().__init__(janela, pai)
        self.agendamentos = AgendamentoRepo(self.bd)
        self.servicos = ServicoRepo(self.bd)
        self.profissionais = ProfissionalRepo(self.bd)
        self.financeiro = FinanceiroRepo(self.bd)
        self.dias = 30

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(24, 20, 24, 20)
        raiz.setSpacing(14)

        barra = QHBoxLayout()
        self.segmentado = Segmentado(list(PERIODOS), "30 dias")
        self.segmentado.mudou.connect(self._mudar_periodo)
        barra.addWidget(self.segmentado)
        barra.addStretch(1)
        self.btn_pdf = botao("Exportar CSV", "download")
        self.btn_pdf.clicked.connect(self._exportar)
        barra.addWidget(self.btn_pdf)
        raiz.addLayout(barra)

        self.linha_kpis = QHBoxLayout()
        self.linha_kpis.setSpacing(16)
        self.kpi_atend = KpiCard("Atendimentos", "0", "calendar", "", "primary")
        self.kpi_receita = KpiCard("Receita", "R$ 0,00", "money", "", "green")
        self.kpi_ticket = KpiCard("Ticket médio", "R$ 0,00", "chart", "", "purple")
        self.kpi_ocupacao = KpiCard("Ocupação média", "0%", "clock", "", "amber")
        for kpi in (self.kpi_atend, self.kpi_receita, self.kpi_ticket, self.kpi_ocupacao):
            self.linha_kpis.addWidget(kpi, 1)
        raiz.addLayout(self.linha_kpis)

        corpo = QHBoxLayout()
        corpo.setSpacing(16)

        esquerda = QVBoxLayout()
        esquerda.setSpacing(16)
        cartao_area = Card()
        cabecalho_area = CabecalhoCard("Atendimentos por dia", "")
        cabecalho_area.adicionar(Legenda([("Atendimentos (esquerda)", theme.cor("primary")),
                                          ("Receita (direita)", theme.cor("green"))]))
        cartao_area.corpo().addWidget(cabecalho_area)
        self.grafico_area = GraficoArea(altura=200)
        self.grafico_area.formato_esq = lambda v: f"{v:.0f}"
        self.grafico_area.formato_dir = lambda v: utils.moeda_curta(v).replace("R$ ", "")
        cartao_area.corpo().addWidget(self.grafico_area)
        esquerda.addWidget(cartao_area, 1)

        cartao_top = Card()
        cartao_top.corpo().addWidget(
            CabecalhoCard("Serviços mais procurados", "Quantidade no período"))
        self.grafico_top = GraficoBarrasHorizontais(altura=200)
        cartao_top.corpo().addWidget(self.grafico_top)
        esquerda.addWidget(cartao_top, 1)
        corpo.addLayout(esquerda, 3)

        direita = QVBoxLayout()
        direita.setSpacing(16)
        cartao_mix = Card()
        cartao_mix.corpo().addWidget(CabecalhoCard("Mix de serviços", "Participação na receita"))
        self.rosca = GraficoRosca(altura=190)
        cartao_mix.corpo().addWidget(self.rosca)
        self.layout_mix = QVBoxLayout()
        self.layout_mix.setSpacing(4)
        cartao_mix.corpo().addLayout(self.layout_mix)
        direita.addWidget(cartao_mix)

        cartao_equipe = Card()
        cartao_equipe.corpo().addWidget(
            CabecalhoCard("Desempenho da equipe", "Atendimentos por profissional"))
        self.layout_equipe = QVBoxLayout()
        self.layout_equipe.setSpacing(8)
        cartao_equipe.corpo().addLayout(self.layout_equipe)
        direita.addWidget(cartao_equipe, 1)
        corpo.addLayout(direita, 2)
        raiz.addLayout(corpo, 1)

    def _mudar_periodo(self, escolha: str) -> None:
        self.dias = PERIODOS.get(escolha, 30)
        self.atualizar()

    def _periodo(self) -> tuple[date, date]:
        return date.today() - timedelta(days=self.dias - 1), date.today()

    def atualizar(self) -> None:
        inicio, fim = self._periodo()
        resumo = self.financeiro.resumo(inicio, fim)
        self.subtitulo = f"{utils.data_br(inicio)} a {utils.data_br(fim)}"
        self.janela.superior.definir(self.titulo, self.subtitulo, self.acao_principal, self.icone_acao)

        # série diária
        serie = {linha["dia"]: linha for linha in self.agendamentos.serie_diaria(inicio, fim)}
        rotulos, valores, receitas = [], [], []
        dia = inicio
        while dia <= fim:
            registro = serie.get(dia.isoformat())
            rotulos.append(f"{dia.day:02d}/{dia.month:02d}")
            valores.append(float(registro["total"]) if registro else 0.0)
            receitas.append(float(registro["receita"]) if registro else 0.0)
            dia += timedelta(days=1)
        self.grafico_area.definir(rotulos, [("Atendimentos", valores, theme.cor("primary"), "esq"),
                                            ("Receita", receitas, theme.cor("green"), "dir")])

        # KPIs
        self.kpi_atend.atualizar(str(resumo.atendimentos), f"em {self.dias} dias", "flat")
        self.kpi_receita.atualizar(utils.moeda(resumo.receita), "receita prevista", "flat")
        self.kpi_ticket.atualizar(utils.moeda(resumo.ticket_medio), "por atendimento", "flat")
        ocupacoes = []
        for deslocamento in range(min(self.dias, 14)):
            from app.domain import agenda as regras

            ocupacoes.append(regras.resumo_dia(fim - timedelta(days=deslocamento), self.bd)["ocupacao"])
        media = sum(ocupacoes) / max(1, len(ocupacoes))
        self.kpi_ocupacao.atualizar(f"{media:.0f}%", "média dos últimos dias", "flat")

        # top serviços
        top = self.servicos.mais_procurados(inicio, fim, limite=6)
        self.grafico_top.definir([(linha["nome"], linha["quantidade"]) for linha in top],
                                 theme.cor("primary"), lambda v: f"{v:.0f} at.")

        # mix
        total_receita = sum(linha["receita"] for linha in top) or 1
        paleta = [theme.cor("primary"), theme.cor("purple"), theme.cor("teal"),
                  theme.cor("amber"), theme.cor("pink"), theme.cor("green")]
        self.rosca.definir(
            [(linha["nome"], linha["receita"], paleta[i % len(paleta)]) for i, linha in enumerate(top)],
            utils.moeda_curta(total_receita), "no período")

        while self.layout_mix.count():
            item_layout = self.layout_mix.takeAt(0)
            widget = item_layout.widget()
            if widget:
                widget.setParent(None)
                widget.deleteLater()
        for i, linha in enumerate(top):
            widget = QWidget()
            coluna = QHBoxLayout(widget)
            coluna.setContentsMargins(0, 0, 0, 0)
            marcador = QLabel()
            marcador.setFixedSize(10, 10)
            marcador.setStyleSheet(f"background: {paleta[i % len(paleta)]}; border-radius: 5px;")
            coluna.addWidget(marcador)
            nome = QLabel(linha["nome"])
            nome.setStyleSheet(f"color: {theme.cor('sub')};")
            coluna.addWidget(nome)
            coluna.addStretch(1)
            percentual = QLabel(f"{linha['receita'] / total_receita * 100:.0f}%")
            percentual.setStyleSheet("font-weight: 700;")
            coluna.addWidget(percentual)
            self.layout_mix.addWidget(widget)

        # equipe
        while self.layout_equipe.count():
            item_layout = self.layout_equipe.takeAt(0)
            widget = item_layout.widget()
            if widget:
                widget.setParent(None)
                widget.deleteLater()
        equipe = self.profissionais.desempenho(inicio, fim)
        maximo = max([linha["atendimentos"] for linha in equipe] or [1]) or 1
        for linha in equipe[:5]:
            self.layout_equipe.addWidget(BarraProgresso(
                linha["nome"], float(linha["atendimentos"]), float(maximo),
                linha["cor"] or theme.cor("primary"),
                f"{linha['atendimentos']} atendimento(s) · {utils.moeda(linha['receita'])}"))

    def executar_acao_principal(self) -> None:
        self._exportar()

    def _exportar(self) -> None:
        inicio, fim = self._periodo()
        caminho, _ = QFileDialog.getSaveFileName(
            self, "Exportar relatório", str(config.DATA_DIR / "relatorio_agendamentos.csv"),
            "CSV (*.csv)")
        if not caminho:
            return
        registros = self.agendamentos.listar_periodo(inicio, fim, limite=5000)
        linhas = [{
            "Data": utils.data_br(r.inicio),
            "Hora": utils.hora_br(r.inicio),
            "Cliente": r.cliente_nome,
            "Serviço": r.servico_nome or "",
            "Profissional": r.profissional_nome,
            "Duração (min)": r.duracao_min,
            "Valor": f"{r.valor_liquido:.2f}".replace(".", ","),
            "Status": r.status,
        } for r in registros]
        backup.exportar_csv(linhas, caminho)
        QMessageBox.information(self, "Relatório exportado",
                                f"{len(linhas)} linha(s) salvas em:\n{caminho}")
