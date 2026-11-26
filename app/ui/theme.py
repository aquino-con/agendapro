# -*- coding: utf-8 -*-
"""Tema claro do AgendaPro: paleta e folha de estilo global (QSS).

Nenhuma cor escura de fundo: a interface é pensada para ambientes iluminados,
balcões e tablets, conforme aprovado nos mockups.
"""
from __future__ import annotations

PALETA = {
    "bg": "#F6F8FB",
    "card": "#FFFFFF",
    "border": "#E3E8EF",
    "border2": "#EEF2F7",
    "text": "#16202C",
    "sub": "#5A6B7D",
    "muted": "#94A2B3",
    "primary": "#2563EB",
    "primary_d": "#1D4ED8",
    "primary_l": "#EAF1FF",
    "green": "#0F9D58",
    "green_l": "#E6F6EC",
    "amber": "#C97A00",
    "amber_l": "#FDF2E0",
    "red": "#D93B3B",
    "red_l": "#FDECEC",
    "purple": "#6D4AFF",
    "purple_l": "#EFEBFF",
    "teal": "#0E8C99",
    "teal_l": "#E4F4F6",
    "pink": "#C92F72",
    "pink_l": "#FDEBF3",
    "hover": "#F1F5FB",
}

STATUS_CORES = {
    "agendado": ("#5A6B7D", "#F1F4F8", "Agendado"),
    "confirmado": ("#0F9D58", "#E6F6EC", "Confirmado"),
    "em_atendimento": ("#2563EB", "#EAF1FF", "Em atendimento"),
    "concluido": ("#5A6B7D", "#EEF1F5", "Concluído"),
    "cancelado": ("#D93B3B", "#FDECEC", "Cancelado"),
    "faltou": ("#C97A00", "#FDF2E0", "Não compareceu"),
}

TOM_CORES = {
    "primary": ("#2563EB", "#EAF1FF"),
    "green": ("#0F9D58", "#E6F6EC"),
    "amber": ("#C97A00", "#FDF2E0"),
    "red": ("#D93B3B", "#FDECEC"),
    "purple": ("#6D4AFF", "#EFEBFF"),
    "teal": ("#0E8C99", "#E4F4F6"),
    "pink": ("#C92F72", "#FDEBF3"),
}

FONTES = '"Segoe UI", Inter, "Helvetica Neue", Arial, sans-serif'


def cor(nome: str, padrao: str = "#2563EB") -> str:
    return PALETA.get(nome, padrao)


def cor_status(status: str) -> tuple[str, str, str]:
    return STATUS_CORES.get(status, ("#5A6B7D", "#F1F4F8", status.title()))


def cor_tom(tom: str) -> tuple[str, str]:
    return TOM_CORES.get(tom, TOM_CORES["primary"])


def _icone_check_qss() -> str:
    """Marca de seleção em PNG (data URI) — o QSS não lida bem com '=' solto."""
    import base64
    import struct
    import zlib

    # PNG 12x12 com uma marca branca, gerado em código para não depender de arquivo
    largura = altura = 12
    pixels = []
    traco = {(2, 6), (3, 7), (4, 8), (5, 7), (6, 6), (7, 5), (8, 4), (9, 3)}
    for y in range(altura):
        linha = [b"\x00"]
        for x in range(largura):
            if (x, y) in traco:
                linha.append(b"\xff\xff\xff\xff")
            else:
                linha.append(b"\x00\x00\x00\x00")
        pixels.append(b"".join(linha))
    cru = b"".join(pixels)

    def bloco(tipo: bytes, dados: bytes) -> bytes:
        return (struct.pack(">I", len(dados)) + tipo + dados
                + struct.pack(">I", zlib.crc32(tipo + dados) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + bloco(b"IHDR", struct.pack(">IIBBBBB", largura, altura, 8, 6, 0, 0, 0))
           + bloco(b"IDAT", zlib.compress(cru, 9))
           + bloco(b"IEND", b""))
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


def folha_de_estilo() -> str:
    """QSS global — aplica o visual claro a todos os widgets."""
    p = PALETA
    return f"""
* {{
    font-family: {FONTES};
    font-size: 13px;
    color: {p['text']};
    outline: none;
}}
QWidget#Raiz, QMainWindow, QDialog {{ background: {p['bg']}; }}

/* ---------------------------------------------------------------- cartões */
QFrame#Card {{
    background: {p['card']};
    border: 1px solid {p['border']};
    border-radius: 14px;
}}
QLabel#TituloCard {{ font-size: 15px; font-weight: 700; }}
QLabel#SubTitulo {{ color: {p['muted']}; font-size: 11.5px; }}
QLabel#Rotulo {{ color: {p['sub']}; font-size: 11.5px; font-weight: 600; }}
QLabel#ValorKpi {{ font-size: 24px; font-weight: 700; }}
QLabel#TituloTela {{ font-size: 19px; font-weight: 700; }}
QLabel#SecaoMenu {{ color: {p['muted']}; font-size: 10px; font-weight: 700; }}

/* ---------------------------------------------------------------- botões */
QPushButton {{
    background: {p['card']};
    border: 1px solid {p['border']};
    border-radius: 10px;
    padding: 8px 14px;
    color: {p['sub']};
    font-weight: 600;
}}
QPushButton:hover {{ background: {p['hover']}; }}
QPushButton:pressed {{ background: {p['border2']}; }}
QPushButton:disabled {{ color: {p['muted']}; background: {p['border2']}; }}

QPushButton#Primario {{
    background: {p['primary']};
    border: 1px solid {p['primary']};
    color: #FFFFFF;
}}
QPushButton#Primario:hover {{ background: {p['primary_d']}; border-color: {p['primary_d']}; }}
QPushButton#Primario:disabled {{ background: #A9C2F6; border-color: #A9C2F6; color: #FFFFFF; }}

QPushButton#Perigo {{ color: {p['red']}; border-color: #F3C9C9; background: #FFFFFF; }}
QPushButton#Perigo:hover {{ background: {p['red_l']}; }}

QPushButton#Nav {{
    background: transparent;
    border: none;
    border-radius: 10px;
    padding: 10px 12px;
    text-align: left;
    color: {p['sub']};
    font-weight: 500;
}}
QPushButton#Nav:hover {{ background: {p['hover']}; }}
QPushButton#Nav:checked {{
    background: {p['primary_l']};
    color: {p['primary']};
    font-weight: 700;
}}

QPushButton#Segmento {{
    background: transparent; border: none; border-radius: 8px;
    padding: 6px 12px; color: {p['sub']}; font-weight: 600;
}}
QPushButton#Segmento:checked {{ background: {p['card']}; color: {p['text']}; }}

/* ---------------------------------------------------------------- entradas */
QLineEdit, QTextEdit, QPlainTextEdit, QDateEdit, QTimeEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: {p['card']};
    border: 1px solid {p['border']};
    border-radius: 10px;
    padding: 8px 12px;
    selection-background-color: {p['primary_l']};
    selection-color: {p['text']};
}}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QDateEdit:focus, QTimeEdit:focus,
QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border: 1px solid {p['primary']}; }}
QLineEdit#Busca {{ background: #F5F7FB; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox QAbstractItemView {{
    background: {p['card']}; border: 1px solid {p['border']};
    selection-background-color: {p['primary_l']}; selection-color: {p['text']};
    padding: 4px;
}}
QDateEdit::up-button, QDateEdit::down-button, QTimeEdit::up-button, QTimeEdit::down-button,
QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{
    width: 16px; background: transparent; border: none;
}}
QCheckBox {{ spacing: 8px; color: {p['sub']}; }}
QCheckBox::indicator {{
    width: 18px; height: 18px; border-radius: 5px;
    border: 1px solid {p['border']}; background: #FFFFFF;
}}
QCheckBox::indicator:checked {{
    background: {p['primary']}; border-color: {p['primary']};
    image: url("{_icone_check_qss()}");
}}

/* ---------------------------------------------------------------- tabelas */
QTableWidget, QTableView {{
    background: {p['card']};
    border: none;
    gridline-color: transparent;
    selection-background-color: {p['primary_l']};
    selection-color: {p['text']};
}}
QTableWidget::item {{ padding: 10px 8px; border-bottom: 1px solid {p['border2']}; }}
QTableWidget::item:selected {{ background: {p['primary_l']}; color: {p['text']}; }}
QHeaderView::section {{
    background: #F8FAFD;
    color: {p['muted']};
    font-size: 11px;
    font-weight: 700;
    border: none;
    border-bottom: 1px solid {p['border']};
    padding: 12px 8px;
    text-align: left;
}}
QTableCornerButton::section {{ background: #F8FAFD; border: none; }}

/* ---------------------------------------------------------------- listas */
QListWidget, QListView {{
    background: {p['card']}; border: none; outline: none;
}}
QListWidget::item {{ border-bottom: 1px solid {p['border2']}; }}
QListWidget::item:selected {{ background: {p['primary_l']}; color: {p['text']}; }}

/* ---------------------------------------------------------------- diversos */
QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #D6DEE9; border-radius: 5px; min-height: 32px; }}
QScrollBar::handle:vertical:hover {{ background: #BFCAD8; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #D6DEE9; border-radius: 5px; min-width: 32px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

QToolTip {{
    background: {p['card']};
    color: {p['text']};
    border: 1px solid {p['border']};
    border-radius: 8px;
    padding: 6px 10px;
}}
QMenu {{
    background: {p['card']}; border: 1px solid {p['border']};
    border-radius: 10px; padding: 6px;
}}
QMenu::item {{ padding: 8px 18px; border-radius: 8px; }}
QMenu::item:selected {{ background: {p['primary_l']}; color: {p['primary']}; }}
QSplitter::handle {{ background: {p['border2']}; }}
QTabWidget::pane {{ border: 1px solid {p['border']}; border-radius: 12px; background: {p['card']}; }}
QTabBar::tab {{
    background: transparent; padding: 9px 16px; margin-right: 6px;
    border-radius: 9px; color: {p['sub']}; font-weight: 600;
}}
QTabBar::tab:selected {{ background: {p['primary_l']}; color: {p['primary']}; }}
QStatusBar {{ background: {p['card']}; border-top: 1px solid {p['border']}; color: {p['sub']}; }}
QProgressBar {{
    background: {p['border2']}; border: none; border-radius: 5px; height: 10px; text-align: center;
}}
QProgressBar::chunk {{ background: {p['primary']}; border-radius: 5px; }}
"""
