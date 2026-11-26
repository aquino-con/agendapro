# -*- coding: utf-8 -*-
"""Utilitários de formatação (pt-BR) usados em toda a interface."""
from __future__ import annotations

from datetime import date, datetime

DIAS_SEMANA = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]
DIAS_CURTO = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
         "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]


def moeda(valor: float | int | None) -> str:
    v = float(valor or 0)
    inteiro = f"{abs(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{'-' if v < 0 else ''}R$ {inteiro}"


def moeda_curta(valor: float | int | None) -> str:
    v = float(valor or 0)
    if abs(v) >= 1000:
        return f"R$ {v / 1000:.1f} mil".replace(".", ",")
    return moeda(v)


def numero(valor: float | int | None, casas: int = 0) -> str:
    return f"{float(valor or 0):,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def data_br(valor) -> str:
    d = _como_data(valor)
    return d.strftime("%d/%m/%Y") if d else ""


def data_curta(valor) -> str:
    d = _como_data(valor)
    return d.strftime("%d/%m") if d else ""


def dia_semana(valor) -> str:
    d = _como_data(valor)
    return DIAS_SEMANA[d.weekday()] if d else ""


def dia_semana_curto(valor) -> str:
    d = _como_data(valor)
    return DIAS_CURTO[d.weekday()] if d else ""


def data_extenso(valor) -> str:
    d = _como_data(valor)
    return f"{DIAS_SEMANA[d.weekday()]}, {d.day} de {MESES[d.month - 1]} de {d.year}" if d else ""


def hora_br(valor) -> str:
    d = _como_data(valor, com_hora=True)
    return d.strftime("%H:%M") if d else ""


def periodo_br(inicio, fim) -> str:
    a, b = _como_data(inicio), _como_data(fim)
    if not a or not b:
        return ""
    if a.month == b.month:
        return f"{a.day} a {b.day} de {MESES[a.month - 1]} de {a.year}"
    return f"{a.day} de {MESES[a.month - 1]} a {b.day} de {MESES[b.month - 1]} de {b.year}"


def duracao(minutos: int | float | None) -> str:
    m = int(minutos or 0)
    if m < 60:
        return f"{m} min"
    h, resto = divmod(m, 60)
    return f"{h}h{resto:02d}" if resto else f"{h}h"


def _como_data(valor, com_hora: bool = False):
    if valor in (None, ""):
        return None
    if isinstance(valor, datetime):
        return valor
    if isinstance(valor, date):
        return datetime.combine(valor, datetime.min.time())
    texto = str(valor).strip().replace("T", " ")
    formatos = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d") if com_hora or " " not in texto \
        else ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d")
    for fmt in formatos:
        try:
            return datetime.strptime(texto, fmt)
        except ValueError:
            continue
    return None


def telefone_limpo(tel: str) -> str:
    return "".join(c for c in (tel or "") if c.isdigit())


def telefone_formatado(tel: str) -> str:
    n = telefone_limpo(tel)
    if len(n) == 11:
        return f"({n[:2]}) {n[2:7]}-{n[7:]}"
    if len(n) == 10:
        return f"({n[:2]}) {n[2:6]}-{n[6:]}"
    return tel or ""


def link_whatsapp(tel: str, mensagem: str) -> str:
    from urllib.parse import quote

    n = telefone_limpo(tel)
    if n and not n.startswith("55"):
        n = "55" + n
    return f"https://wa.me/{n}?text={quote(mensagem)}"


def fundo_suave(hexadecimal: str, fator: float = 0.90) -> str:
    """Clareia uma cor para usar como fundo de avatar/etiqueta (tema claro)."""
    try:
        cor = hexadecimal.lstrip("#")
        r, g, b = (int(cor[i:i + 2], 16) for i in (0, 2, 4))
    except (ValueError, IndexError):
        return "#F1F4F8"
    misturar = lambda canal: int(canal + (255 - canal) * fator)  # noqa: E731
    return "#%02X%02X%02X" % (misturar(r), misturar(g), misturar(b))
