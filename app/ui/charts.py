# -*- coding: utf-8 -*-
"""Gráficos desenhados com QPainter no tema claro (sem bibliotecas externas)."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from app.ui import theme
from app.utils import moeda


class _GraficoBase(QWidget):
    def __init__(self, pai: QWidget | None = None, altura: int = 200):
        super().__init__(pai)
        self.setMinimumHeight(altura)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    @staticmethod
    def _fonte(tamanho: int = 9, negrito: bool = False) -> QFont:
        f = QFont("Segoe UI", tamanho)
        f.setBold(negrito)
        return f


class GraficoBarras(_GraficoBase):
    """Barras verticais — ocupação por dia, receita por mês, etc."""

    def __init__(self, pai: QWidget | None = None, altura: int = 190, mostrar_valores: bool = True):
        super().__init__(pai, altura)
        self._dados: list[tuple[str, float]] = []
        self._destaque = -1
        self._cor = theme.cor("primary")
        self._cor_base = "#BFD3F8"
        self._mostrar_valores = mostrar_valores
        self._formato = lambda v: f"{v:.0f}"

    def definir(self, dados: list[tuple[str, float]], destaque: int = -1,
                cor: str | None = None, cor_base: str | None = None,
                formato=None) -> None:
        self._dados = list(dados)
        self._destaque = destaque
        self._cor = cor or theme.cor("primary")
        self._cor_base = cor_base or "#BFD3F8"
        if formato:
            self._formato = formato
        self.update()

    def paintEvent(self, evento) -> None:  # noqa: N802
        if not self._dados:
            return
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        margem_base, topo = 26, 26
        largura = self.width()
        altura = self.height() - margem_base - topo
        maximo = max(v for _, v in self._dados) or 1
        passo = largura / len(self._dados)
        largura_barra = min(38.0, passo * 0.52)
        pintor.setFont(self._fonte(9))

        for i, (rotulo, valor) in enumerate(self._dados):
            h = max(4.0, altura * (valor / maximo))
            x = i * passo + (passo - largura_barra) / 2
            y = topo + (altura - h)
            cor = QColor(self._cor if i == self._destaque else self._cor_base)
            caminho = QPainterPath()
            caminho.addRoundedRect(QRectF(x, y, largura_barra, h), 7, 7)
            pintor.fillPath(caminho, QBrush(cor))
            if self._mostrar_valores:
                pintor.setPen(QColor(theme.cor("sub")))
                pintor.drawText(QRectF(x - 12, y - 20, largura_barra + 24, 16),
                                Qt.AlignCenter, self._formato(valor))
            pintor.setPen(QColor(theme.cor("muted")))
            pintor.drawText(QRectF(i * passo, topo + altura + 6, passo, 20), Qt.AlignCenter, rotulo)
        pintor.end()


class GraficoBarrasDuplas(_GraficoBase):
    """Receitas x Despesas por mês."""

    def __init__(self, pai: QWidget | None = None, altura: int = 230):
        super().__init__(pai, altura)
        self._dados: list[tuple[str, float, float]] = []
        self._cor_a = theme.cor("primary")
        self._cor_b = "#DDE7F7"

    def definir(self, dados: list[tuple[str, float, float]]) -> None:
        self._dados = list(dados)
        self.update()

    def paintEvent(self, evento) -> None:  # noqa: N802
        if not self._dados:
            return
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        esq, base_topo, base_baixo = 52, 16, 34
        largura = self.width() - esq - 12
        altura = self.height() - base_topo - base_baixo
        maximo = max(max(a, b) for _, a, b in self._dados) or 1
        maximo = maximo * 1.12

        pintor.setFont(self._fonte(9))
        for i in range(5):
            y = base_topo + altura - (altura * i / 4)
            pintor.setPen(QPen(QColor(theme.cor("border2")), 1))
            pintor.drawLine(QPointF(esq, y), QPointF(esq + largura, y))
            pintor.setPen(QColor(theme.cor("muted")))
            pintor.drawText(QRectF(0, y - 8, esq - 8, 16), Qt.AlignRight | Qt.AlignVCenter,
                            moeda(maximo * i / 4).replace("R$ ", ""))

        passo = largura / len(self._dados)
        largura_barra = min(28.0, passo * 0.30)
        for i, (rotulo, valor_a, valor_b) in enumerate(self._dados):
            centro = esq + passo * i + passo / 2
            for valor, cor, desloc in ((valor_a, self._cor_a, -largura_barra - 2),
                                       (valor_b, self._cor_b, 2)):
                h = max(3.0, altura * (valor / maximo))
                x = centro + desloc
                y = base_topo + altura - h
                caminho = QPainterPath()
                caminho.addRoundedRect(QRectF(x, y, largura_barra, h), 6, 6)
                pintor.fillPath(caminho, QBrush(QColor(cor)))
            pintor.setPen(QColor(theme.cor("muted")))
            pintor.drawText(QRectF(esq + passo * i, base_topo + altura + 8, passo, 20),
                            Qt.AlignCenter, rotulo)
        pintor.end()


class GraficoBarrasHorizontais(_GraficoBase):
    """Ranking — serviços mais procurados."""

    def __init__(self, pai: QWidget | None = None, altura: int = 200):
        super().__init__(pai, altura)
        self._dados: list[tuple[str, float]] = []
        self._cor = theme.cor("primary")
        self._formato = lambda v: f"{v:.0f}"
        self.largura_rotulo = 132

    def definir(self, dados: list[tuple[str, float]], cor: str | None = None, formato=None,
                largura_rotulo: int | None = None) -> None:
        self._dados = list(dados)
        self._cor = cor or theme.cor("primary")
        if formato:
            self._formato = formato
        if largura_rotulo:
            self.largura_rotulo = largura_rotulo
        self.update()

    def paintEvent(self, evento) -> None:  # noqa: N802
        if not self._dados:
            return
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        pintor.setFont(self._fonte(9))
        rotulo_largura = self.largura_rotulo
        valor_largura = 62
        trilha = max(40.0, self.width() - rotulo_largura - valor_largura - 8)
        maximo = max(v for _, v in self._dados) or 1
        passo = self.height() / len(self._dados)
        altura_barra = min(14.0, passo * 0.46)

        for i, (rotulo, valor) in enumerate(self._dados):
            y = i * passo + (passo - altura_barra) / 2
            pintor.setPen(QColor(theme.cor("sub")))
            pintor.drawText(QRectF(0, y - 3, rotulo_largura - 10, altura_barra + 6),
                            Qt.AlignLeft | Qt.AlignVCenter, rotulo)
            caminho = QPainterPath()
            caminho.addRoundedRect(QRectF(rotulo_largura, y, trilha, altura_barra),
                                   altura_barra / 2, altura_barra / 2)
            pintor.fillPath(caminho, QBrush(QColor("#F1F4F8")))
            largura_valor = max(6.0, trilha * (valor / maximo))
            caminho2 = QPainterPath()
            caminho2.addRoundedRect(QRectF(rotulo_largura, y, largura_valor, altura_barra),
                                    altura_barra / 2, altura_barra / 2)
            pintor.fillPath(caminho2, QBrush(QColor(self._cor)))
            pintor.setPen(QColor(theme.cor("text")))
            pintor.setFont(self._fonte(9, True))
            pintor.drawText(QRectF(rotulo_largura + trilha + 8, y - 3, valor_largura, altura_barra + 6),
                            Qt.AlignLeft | Qt.AlignVCenter, self._formato(valor))
            pintor.setFont(self._fonte(9))
        pintor.end()


class GraficoRosca(_GraficoBase):
    """Distribuição (formas de pagamento, mix de serviços)."""

    def __init__(self, pai: QWidget | None = None, altura: int = 210):
        super().__init__(pai, altura)
        self._fatias: list[tuple[str, float, str]] = []
        self._centro_topo = ""
        self._centro_base = ""

    def definir(self, fatias: list[tuple[str, float, str]], centro_topo: str = "",
                centro_base: str = "") -> None:
        self._fatias = list(fatias)
        self._centro_topo = centro_topo
        self._centro_base = centro_base
        self.update()

    def paintEvent(self, evento) -> None:  # noqa: N802
        if not self._fatias:
            return
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        lado = min(self.width(), self.height()) - 16
        raio = lado / 2
        cx, cy = self.width() / 2, self.height() / 2
        espessura = max(16.0, raio * 0.32)
        total = sum(v for _, v, _ in self._fatias) or 1

        caneta = QPen(QColor("#F1F4F8"), espessura)
        caneta.setCapStyle(Qt.FlatCap)
        pintor.setPen(caneta)
        pintor.drawEllipse(QPointF(cx, cy), raio - espessura / 2, raio - espessura / 2)

        inicio = 90 * 16
        for _, valor, cor in self._fatias:
            extensao = int(-360 * 16 * (valor / total))
            caneta = QPen(QColor(cor), espessura)
            caneta.setCapStyle(Qt.FlatCap)
            pintor.setPen(caneta)
            pintor.drawArc(QRectF(cx - raio + espessura / 2, cy - raio + espessura / 2,
                                  (raio - espessura / 2) * 2, (raio - espessura / 2) * 2),
                           inicio, extensao)
            inicio += extensao

        pintor.setPen(QColor(theme.cor("text")))
        tamanho = min(raio * 0.30, (raio * 1.35) / max(4, len(self._centro_topo) * 0.55))
        pintor.setFont(self._fonte(max(8.0, tamanho), True))
        pintor.drawText(QRectF(cx - raio, cy - 22, raio * 2, 26), Qt.AlignCenter, self._centro_topo)
        pintor.setPen(QColor(theme.cor("muted")))
        pintor.setFont(self._fonte(9))
        pintor.drawText(QRectF(cx - raio, cy + 2, raio * 2, 20), Qt.AlignCenter, self._centro_base)
        pintor.end()


class GraficoArea(_GraficoBase):
    """Evolução diária com dois eixos.

    Séries marcadas com 'dir' usam a escala da direita (ex.: receita em reais),
    as demais usam a escala da esquerda (ex.: quantidade de atendimentos).
    """

    def __init__(self, pai: QWidget | None = None, altura: int = 220):
        super().__init__(pai, altura)
        self._series: list[tuple[str, list[float], str, str]] = []
        self._rotulos: list[str] = []
        self.formato_esq = lambda v: f"{v:.0f}"
        self.formato_dir = lambda v: f"{v:,.0f}"

    def definir(self, rotulos: list[str], series: list[tuple]) -> None:
        """series: [(nome, valores, cor, eixo)] — eixo 'esq' ou 'dir'."""
        self._rotulos = list(rotulos)
        self._series = []
        for serie in series:
            nome, valores, cor = serie[0], serie[1], serie[2]
            eixo = serie[3] if len(serie) > 3 else "esq"
            self._series.append((nome, valores, cor, eixo))
        self.update()

    def paintEvent(self, evento) -> None:  # noqa: N802
        if not self._series or not self._rotulos:
            return
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        esq, direita, topo, base = 44, 62, 16, 30
        largura = self.width() - esq - direita
        altura = self.height() - topo - base

        da_esquerda = [s for s in self._series if s[3] == "esq"] or self._series
        da_direita = [s for s in self._series if s[3] == "dir"]
        max_esq = max([max(s[1]) for s in da_esquerda if s[1]] or [1]) * 1.15 or 1
        max_dir = max([max(s[1]) for s in da_direita if s[1]] or [1]) * 1.15 or 1

        pintor.setFont(self._fonte(9))
        for i in range(5):
            y = topo + altura - (altura * i / 4)
            pintor.setPen(QPen(QColor(theme.cor("border2")), 1))
            pintor.drawLine(QPointF(esq, y), QPointF(esq + largura, y))
            pintor.setPen(QColor(theme.cor("muted")))
            pintor.drawText(QRectF(0, y - 8, esq - 8, 16), Qt.AlignRight | Qt.AlignVCenter,
                            self.formato_esq(max_esq * i / 4))
            if da_direita:
                pintor.drawText(QRectF(esq + largura + 8, y - 8, direita - 12, 16),
                                Qt.AlignLeft | Qt.AlignVCenter, self.formato_dir(max_dir * i / 4))

        n = len(self._rotulos)
        passo = largura / max(1, n - 1)
        for nome, valores, cor, eixo in self._series:
            referencia = max_dir if eixo == "dir" else max_esq
            pontos = [QPointF(esq + i * passo, topo + altura - altura * (v / referencia))
                      for i, v in enumerate(valores)]
            if len(pontos) < 2:
                continue
            area = QPainterPath(QPointF(pontos[0].x(), topo + altura))
            for ponto in pontos:
                area.lineTo(ponto)
            area.lineTo(pontos[-1].x(), topo + altura)
            area.closeSubpath()
            gradiente = QLinearGradient(0, topo, 0, topo + altura)
            c = QColor(cor)
            c.setAlpha(40)
            gradiente.setColorAt(0, c)
            c2 = QColor(cor)
            c2.setAlpha(3)
            gradiente.setColorAt(1, c2)
            pintor.fillPath(area, QBrush(gradiente))
            caneta = QPen(QColor(cor), 2.2)
            caneta.setJoinStyle(Qt.RoundJoin)
            pintor.setPen(caneta)
            caminho = QPainterPath(pontos[0])
            for ponto in pontos[1:]:
                caminho.lineTo(ponto)
            pintor.drawPath(caminho)

        pintor.setPen(QColor(theme.cor("muted")))
        for i, rotulo_txt in enumerate(self._rotulos):
            if n > 8 and i % 2:
                continue
            pintor.drawText(QRectF(esq + i * passo - 24, topo + altura + 6, 48, 20),
                            Qt.AlignCenter, rotulo_txt)
        pintor.end()


class BarraProgresso(_GraficoBase):
    """Barra de meta com rótulo, valor e percentual."""

    def __init__(self, rotulo: str, valor: float, maximo: float, cor: str,
                 texto_valor: str = "", pai: QWidget | None = None):
        super().__init__(pai, 46)
        self.rotulo = rotulo
        self.valor = valor
        self.maximo = maximo or 1
        self.cor = cor
        self.texto_valor = texto_valor
        self.setMinimumHeight(46)

    def paintEvent(self, evento) -> None:  # noqa: N802
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        pintor.setFont(self._fonte(9, True))
        pintor.setPen(QColor(theme.cor("text")))
        pct = min(100.0, (self.valor / self.maximo) * 100)
        pintor.drawText(QRectF(0, 0, self.width() * 0.7, 18), Qt.AlignLeft | Qt.AlignVCenter, self.rotulo)
        pintor.setPen(QColor(self.cor))
        pintor.drawText(QRectF(self.width() * 0.6, 0, self.width() * 0.4, 18),
                        Qt.AlignRight | Qt.AlignVCenter, f"{pct:.0f}%")
        trilha = QRectF(0, 24, self.width(), 9)
        caminho = QPainterPath()
        caminho.addRoundedRect(trilha, 4.5, 4.5)
        pintor.fillPath(caminho, QBrush(QColor("#F1F4F8")))
        preenchido = QRectF(0, 24, max(5.0, self.width() * pct / 100), 9)
        caminho2 = QPainterPath()
        caminho2.addRoundedRect(preenchido, 4.5, 4.5)
        pintor.fillPath(caminho2, QBrush(QColor(self.cor)))
        if self.texto_valor:
            pintor.setFont(self._fonte(9))
            pintor.setPen(QColor(theme.cor("muted")))
            pintor.drawText(QRectF(0, 34, self.width(), 16), Qt.AlignLeft | Qt.AlignVCenter,
                            self.texto_valor)
        pintor.end()


class Legenda(_GraficoBase):
    """Legenda horizontal com bolinhas coloridas."""

    def __init__(self, itens: list[tuple[str, str]], pai: QWidget | None = None):
        super().__init__(pai, 22)
        self.itens = itens
        self.setMinimumHeight(22)
        self.setMinimumWidth(60 + sum(len(t) * 7 for t, _ in itens))

    def paintEvent(self, evento) -> None:  # noqa: N802
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.Antialiasing)
        pintor.setFont(self._fonte(9))
        metricas = QFontMetrics(pintor.font())
        x = 2
        for texto, cor in self.itens:
            pintor.setPen(Qt.NoPen)
            pintor.setBrush(QBrush(QColor(cor)))
            pintor.drawEllipse(QPointF(x + 5, self.height() / 2), 5, 5)
            pintor.setPen(QColor(theme.cor("sub")))
            pintor.drawText(QRectF(x + 16, 0, metricas.horizontalAdvance(texto) + 6, self.height()),
                            Qt.AlignLeft | Qt.AlignVCenter, texto)
            x += 16 + metricas.horizontalAdvance(texto) + 22
        pintor.end()
