# -*- coding: utf-8 -*-
"""Ícones vetoriais (SVG) gerados em código e convertidos para QIcon/QPixmap.

Mesmo desenho usado nos mockups aprovados, agora colorido dinamicamente.
"""
from __future__ import annotations

import math
from functools import lru_cache

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer


def _rect(x, y, w, h, r=8, fill="none", stroke=None, sw=1.7):
    s = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"'
    if stroke:
        s += f' stroke="{stroke}" stroke-width="{sw}"'
    return s + "/>"


def _circle(cx, cy, r, fill="none", stroke=None, sw=1.7):
    s = f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}"'
    if stroke:
        s += f' stroke="{stroke}" stroke-width="{sw}"'
    return s + "/>"


def _line(x1, y1, x2, y2, stroke, sw=1.7):
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" '
            f'stroke-width="{sw}" stroke-linecap="round"/>')


def _path(d, fill="none", stroke=None, sw=1.7):
    s = f'<path d="{d}" fill="{fill}"'
    if stroke:
        s += f' stroke="{stroke}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"'
    return s + "/>"


def svg_icone(kind: str, cor: str = "#5A6B7D", tamanho: int = 20) -> str:
    """Desenha o ícone numa caixa 18x18 e devolve o SVG completo."""
    c = cor
    x = y = 1
    corpo = ""
    if kind == "grid":
        corpo = "".join(_rect(x + dx * 9, y + dy * 9, 7, 7, 2, stroke=c)
                        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)))
    elif kind == "calendar":
        corpo = (_rect(x + 1, y + 3, 16, 14, 3, stroke=c) + _line(x + 1, y + 8, x + 17, y + 8, c)
                 + _line(x + 5.5, y + 1, x + 5.5, y + 5, c) + _line(x + 12.5, y + 1, x + 12.5, y + 5, c)
                 + _circle(x + 6, y + 12, 1.1, fill=c) + _circle(x + 10, y + 12, 1.1, fill=c))
    elif kind == "clock":
        corpo = (_circle(x + 9, y + 9, 7.6, stroke=c)
                 + _path(f"M{x+9},{y+5} L{x+9},{y+9.5} L{x+12.5},{y+11}", stroke=c))
    elif kind == "list":
        corpo = "".join(_circle(x + 2.5, y + 4 + i * 5, 1.3, fill=c)
                        + _line(x + 6.5, y + 4 + i * 5, x + 16, y + 4 + i * 5, c)
                        for i in range(3))
    elif kind == "users":
        corpo = (_circle(x + 7, y + 6.5, 3.4, stroke=c)
                 + _path(f"M{x+1.6},{y+16.5} c0,-3.4 2.6,-5.6 5.6,-5.6 s5.6,2.2 5.6,5.6", stroke=c)
                 + _circle(x + 14.6, y + 7.6, 2.6, stroke=c)
                 + _path(f"M{x+12.4},{y+16.5} c0,-2.8 1.6,-4.6 3.8,-4.6", stroke=c))
    elif kind == "tag":
        corpo = (_path(f"M{x+2},{y+8.6} L{x+8.6},{y+2} L{x+16},{y+9.4} L{x+9.4},{y+16} Z", stroke=c)
                 + _circle(x + 8, y + 6.6, 1.4, fill=c))
    elif kind == "chart":
        corpo = (_rect(x + 1, y + 10, 4.2, 7, 1.5, fill=c) + _rect(x + 6.9, y + 6, 4.2, 11, 1.5, fill=c)
                 + _rect(x + 12.8, y + 2, 4.2, 15, 1.5, fill=c))
    elif kind == "money":
        corpo = (_rect(x + 1, y + 3.5, 16, 11.5, 3, stroke=c) + _circle(x + 9, y + 9.2, 3, stroke=c)
                 + _circle(x + 4.2, y + 6.4, 0.9, fill=c))
    elif kind == "gear":
        partes = [_circle(x + 9, y + 9, 6.6, stroke=c), _circle(x + 9, y + 9, 2.4, fill=c)]
        partes += [_line(x + 9 + 7.2 * math.cos(math.radians(i * 45)),
                         y + 9 + 7.2 * math.sin(math.radians(i * 45)),
                         x + 9 + 9.0 * math.cos(math.radians(i * 45)),
                         y + 9 + 9.0 * math.sin(math.radians(i * 45)), c)
                   for i in range(8)]
        corpo = "".join(partes)
    elif kind == "search":
        corpo = _circle(x + 7.6, y + 7.6, 5.6, stroke=c) + _line(x + 11.7, y + 11.7, x + 16, y + 16, c)
    elif kind == "bell":
        corpo = (_path(f"M{x+3.8},{y+12.6} v-3.6 a5.2,5.2 0 0 1 10.4,0 V{y+12.6}", stroke=c)
                 + _line(x + 1.8, y + 12.6, x + 16.2, y + 12.6, c)
                 + _path(f"M{x+6.4},{y+14.2} a2.6,2.6 0 0 0 5.2,0", stroke=c))
    elif kind == "plus":
        corpo = _line(x + 9, y + 3, x + 9, y + 15, c, 2.0) + _line(x + 3, y + 9, x + 15, y + 9, c, 2.0)
    elif kind == "check":
        corpo = _path(f"M{x+2.6},{y+9.4} l4,4.2 l8.4,-9.4", stroke=c, sw=2.2)
    elif kind == "x":
        corpo = _line(x + 4, y + 4, x + 14, y + 14, c) + _line(x + 14, y + 4, x + 4, y + 14, c)
    elif kind == "cloud":
        corpo = _path(f"M{x+4.4},{y+14.4} a4.4,4.4 0 0 1 0.6,-8.8 a5.6,5.6 0 0 1 10.6,1.4 "
                      f"a3.6,3.6 0 0 1 -1.2,7.4 Z", stroke=c)
    elif kind == "phone":
        corpo = _path(f"M{x+1.6},{y+2} c1.6,3.6 4.4,6.4 8,8 l2.2,-2.2 l-2.6,-2.6 l-1.6,1.6 "
                      f"c-1.2,-0.7 -2.2,-1.7 -2.9,-2.9 l1.6,-1.6 l-2.6,-2.6 Z", fill=c, stroke=c, sw=1)
    elif kind == "chat":
        corpo = (_path(f"M{x+1.4},{y+2.6} h11.4 a2.6,2.6 0 0 1 2.6,2.6 v6 a2.6,2.6 0 0 1 -2.6,2.6 "
                       f"h-6.4 l-3.4,3 v-3 h-1.6 a2.6,2.6 0 0 1 -2.6,-2.6 v-6 a2.6,2.6 0 0 1 2.6,-2.6 Z",
                       stroke=c)
                 + _path(f"M{x+6},{y+8.6} l2.4,2.6 l4.6,-5", stroke=c))
    elif kind == "pin":
        corpo = (_path(f"M{x+3.6},{y+6.2} a5.4,5.4 0 0 1 10.8,0 c0,4 -5.4,10.4 -5.4,10.4 "
                       f"s-5.4,-6.4 -5.4,-10.4 Z", stroke=c) + _circle(x + 9, y + 6.2, 2, stroke=c))
    elif kind == "edit":
        corpo = (_path(f"M{x+3},{y+12.4} l2.4,-2.4 l5.4,5.4 l-2.4,2.4 Z", stroke=c)
                 + _path(f"M{x+3},{y+12.4} l7.4,-7.4 l2.2,2.2", stroke=c))
    elif kind == "trash":
        corpo = (_rect(x + 4, y + 5, 10, 11, 2.5, stroke=c)
                 + _line(x + 2.5, y + 5, x + 15.5, y + 5, c)
                 + _line(x + 7, y + 2.5, x + 11, y + 2.5, c)
                 + _line(x + 8, y + 8, x + 8, y + 13, c) + _line(x + 11, y + 8, x + 11, y + 13, c))
    elif kind == "download":
        corpo = (_line(x + 9, y + 2.6, x + 9, y + 11.6, c)
                 + _path(f"M{x+5.6},{y+8.2} l3.4,3.4 l3.4,-3.4", stroke=c)
                 + _path(f"M{x+3},{y+15.4} h12", stroke=c))
    elif kind == "upload":
        corpo = (_line(x + 9, y + 15.4, x + 9, y + 6.4, c)
                 + _path(f"M{x+5.6},{y+9.8} l3.4,-3.4 l3.4,3.4", stroke=c)
                 + _path(f"M{x+3},{y+2.6} h12", stroke=c))
    elif kind == "chevron-down":
        corpo = _path(f"M{x+4},{y+6.5} l5,5 l5,-5", stroke=c)
    elif kind == "chevron-left":
        corpo = _path(f"M{x+11.5},{y+4} l-5,5 l5,5", stroke=c)
    elif kind == "chevron-right":
        corpo = _path(f"M{x+6.5},{y+4} l5,5 l-5,5", stroke=c)
    elif kind == "sparkle":
        corpo = _path(f"M{x+9},{y+1.4} l1.8,4.4 l4.4,1.8 l-4.4,1.8 l-1.8,4.4 l-1.8,-4.4 "
                      f"l-4.4,-1.8 l4.4,-1.8 Z", fill=c)
    elif kind == "shield":
        corpo = _path(f"M{x+9},{y+3} l6.6,-2.4 v5.2 c0,3.6 -2.6,6.2 -6.6,7.6 c-4,-1.4 -6.6,-4 "
                      f"-6.6,-7.6 v-5.2 Z", stroke=c)
    elif kind == "filter":
        corpo = _path(f"M{x+3},{y+4} h12 l-4.6,5.4 v5.6 l-2.8,-1.6 v-4 Z", stroke=c)
    elif kind == "wifi":
        corpo = (_path(f"M{x+2.8},{y+9} a10,10 0 0 1 12.4,0", stroke=c)
                 + _path(f"M{x+5.2},{y+11.6} a6,6 0 0 1 7.6,0", stroke=c)
                 + _circle(x + 9, y + 14.6, 1.2, fill=c))
    elif kind == "box":
        corpo = (_path(f"M{x+1.5},{y+5.5} L{x+9},{y+2} L{x+16.5},{y+5.5} L{x+9},{y+9} Z", stroke=c)
                 + _line(x + 1.5, y + 5.5, x + 1.5, y + 13, c)
                 + _line(x + 16.5, y + 5.5, x + 16.5, y + 13, c)
                 + _path(f"M{x+1.5},{y+13} L{x+9},{y+16.5} L{x+16.5},{y+13}", stroke=c)
                 + _line(x + 9, y + 9, x + 9, y + 16.5, c))
    elif kind == "printer":
        corpo = (_path(f"M{x+5},{y+6} v-4 h8 v4", stroke=c)
                 + _rect(x + 2, y + 6, 14, 7, 2, stroke=c)
                 + _rect(x + 5, y + 11, 8, 5, 1.5, stroke=c)
                 + _circle(x + 13.4, y + 9, 0.9, fill=c))
    elif kind == "cart":
        corpo = (_path(f"M{x+1.5},{y+3} h2.4 l1.8,7.4 h7.6 l2,-5.2 h-9.4", stroke=c)
                 + _circle(x + 6.4, y + 14.4, 1.5, stroke=c)
                 + _circle(x + 12.6, y + 14.4, 1.5, stroke=c))
    elif kind == "alert":
        corpo = (_path(f"M{x+9},{y+2} l7,12.5 h-14 Z", stroke=c)
                 + _line(x + 9, y + 7, x + 9, y + 10.6, c)
                 + _circle(x + 9, y + 12.8, 0.9, fill=c))
    elif kind == "percent":
        corpo = (_circle(x + 5.6, y + 5.6, 2.6, stroke=c)
                 + _circle(x + 12.4, y + 12.4, 2.6, stroke=c)
                 + _line(x + 13.6, y + 4.4, x + 4.4, y + 13.6, c, 1.9))
    elif kind == "logout":
        corpo = (_path(f"M{x+10},{y+2.5} h-6 v13 h6", stroke=c)
                 + _line(x + 8, y + 9, x + 16, y + 9, c)
                 + _path(f"M{x+13},{y+5.6} l3.4,3.4 l-3.4,3.4", stroke=c))
    elif kind == "user":
        corpo = (_circle(x + 9, y + 6, 3.4, stroke=c)
                 + _path(f"M{x+3},{y+16} c0,-3.4 2.7,-5.4 6,-5.4 s6,2 6,5.4", stroke=c))
    else:
        corpo = _circle(x + 9, y + 9, 7, stroke=c)

    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{tamanho}" height="{tamanho}" '
            f'viewBox="0 0 18 18">{corpo}</svg>')


@lru_cache(maxsize=512)
def pixmap(kind: str, cor: str = "#5A6B7D", tamanho: int = 20) -> QPixmap:
    renderer = QSvgRenderer(QByteArray(svg_icone(kind, cor).encode("utf-8")))
    escala = 2
    pm = QPixmap(tamanho * escala, tamanho * escala)
    pm.fill(Qt.transparent)
    pintor = QPainter(pm)
    renderer.render(pintor)
    pintor.end()
    pm.setDevicePixelRatio(escala)
    return pm


@lru_cache(maxsize=512)
def icone(kind: str, cor: str = "#5A6B7D", tamanho: int = 20) -> QIcon:
    return QIcon(pixmap(kind, cor, tamanho))


def avatar_pixmap(iniciais: str, cor_fundo: str, cor_texto: str, tamanho: int = 36) -> QPixmap:
    """Círculo com iniciais — usado no lugar de fotos."""
    escala = 2
    pm = QPixmap(tamanho * escala, tamanho * escala)
    pm.fill(Qt.transparent)
    pintor = QPainter(pm)
    pintor.setRenderHint(QPainter.Antialiasing)
    from PySide6.QtGui import QBrush, QColor, QFont

    pintor.setBrush(QBrush(QColor(cor_fundo)))
    pintor.setPen(Qt.NoPen)
    pintor.drawEllipse(0, 0, tamanho * escala, tamanho * escala)
    fonte = QFont("Segoe UI", int(tamanho * 0.38 * escala))
    fonte.setBold(True)
    pintor.setFont(fonte)
    pintor.setPen(QColor(cor_texto))
    pintor.drawText(pm.rect(), Qt.AlignCenter, (iniciais or "?")[:2].upper())
    pintor.end()
    pm.setDevicePixelRatio(escala)
    return pm


def logo_pixmap(tamanho: int = 40) -> QPixmap:
    from PySide6.QtGui import QColor, QLinearGradient, QPainterPath, QBrush

    escala = 2
    lado = tamanho * escala
    pm = QPixmap(lado, lado)
    pm.fill(Qt.transparent)
    pintor = QPainter(pm)
    pintor.setRenderHint(QPainter.Antialiasing)
    gradiente = QLinearGradient(0, 0, lado, lado)
    gradiente.setColorAt(0, QColor("#3B7BF6"))
    gradiente.setColorAt(1, QColor("#1D4ED8"))
    caminho = QPainterPath()
    caminho.addRoundedRect(0, 0, lado, lado, lado * 0.28, lado * 0.28)
    pintor.fillPath(caminho, QBrush(gradiente))
    caneta = pintor.pen()
    caneta.setColor(QColor("#FFFFFF"))
    caneta.setWidthF(lado * 0.075)
    pintor.setPen(caneta)
    pintor.setBrush(Qt.NoBrush)
    pintor.drawRoundedRect(lado * 0.24, lado * 0.30, lado * 0.52, lado * 0.42, lado * 0.10, lado * 0.10)
    pintor.drawLine(lado * 0.24, lado * 0.44, lado * 0.76, lado * 0.44)
    pintor.drawLine(lado * 0.38, lado * 0.22, lado * 0.38, lado * 0.34)
    pintor.drawLine(lado * 0.62, lado * 0.22, lado * 0.62, lado * 0.34)
    pintor.setBrush(QBrush(QColor("#FFFFFF")))
    pintor.setPen(Qt.NoPen)
    pintor.drawEllipse(lado * 0.60, lado * 0.55, lado * 0.10, lado * 0.10)
    pintor.end()
    pm.setDevicePixelRatio(escala)
    return pm


def icone_do_app() -> QIcon:
    """Ícone da janela e do .exe, montado a partir dos tamanhos usuais."""
    ic = QIcon()
    for lado in (16, 24, 32, 48, 64, 128, 256):
        ic.addPixmap(logo_pixmap(lado))
    return ic


def tamanho_icone(lado: int = 18) -> QSize:
    return QSize(lado, lado)
