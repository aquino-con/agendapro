# -*- coding: utf-8 -*-
"""
svgkit.py - Kit de componentes SVG para os mockups da Agenda Inteligente.
Tema CLARO (light) apenas. Sem dependencias externas.

Uso: import svgkit as K
"""
import math

FONT = "Segoe UI, Inter, system-ui, -apple-system, Roboto, Arial, sans-serif"

# ---------------------------------------------------------------- paleta clara
C = {
    "bg":        "#F6F8FB",
    "card":      "#FFFFFF",
    "border":    "#E3E8EF",
    "border2":   "#EEF2F7",
    "text":      "#16202C",
    "sub":       "#5A6B7D",
    "muted":     "#94A2B3",
    "primary":   "#2563EB",
    "primary_d": "#1D4ED8",
    "primary_l": "#EAF1FF",
    "green":     "#0F9D58",
    "green_l":   "#E6F6EC",
    "amber":     "#C97A00",
    "amber_l":   "#FDF2E0",
    "red":       "#D93B3B",
    "red_l":     "#FDECEC",
    "purple":    "#6D4AFF",
    "purple_l":  "#EFEBFF",
    "teal":      "#0E8C99",
    "teal_l":    "#E4F4F6",
    "pink":      "#C92F72",
    "pink_l":    "#FDEBF3",
    "white":     "#FFFFFF",
}

W, H = 1440, 900
SIDEBAR_W = 240
TOPBAR_H = 76
PAD = 24
CONTENT_X = SIDEBAR_W + PAD           # 264
CONTENT_W = W - CONTENT_X - PAD       # 1152
CONTENT_Y = TOPBAR_H + 24             # 100

# ------------------------------------------------------------------ primitivas
def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def text(x, y, s, size=14, fill=None, weight=400, anchor="start", ls=0, op=1.0, family=None):
    fill = fill or C["text"]
    extra = ' letter-spacing="%s"' % ls if ls else ""
    extra += ' opacity="%s"' % op if op != 1.0 else ""
    return ('<text x="%s" y="%s" font-family="%s" font-size="%s" fill="%s" '
            'font-weight="%s" text-anchor="%s"%s>%s</text>'
            % (x, y, family or FONT, size, fill, weight, anchor, extra, esc(s)))


def rect(x, y, w, h, r=8, fill=None, stroke=None, sw=1, op=None, dash=None):
    fill = fill if fill is not None else "none"
    s = '<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s"' % (x, y, w, h, r, fill)
    if stroke:
        s += ' stroke="%s" stroke-width="%s"' % (stroke, sw)
    if dash:
        s += ' stroke-dasharray="%s"' % dash
    if op is not None:
        s += ' opacity="%s"' % op
    return s + "/>"


def circle(cx, cy, r, fill=None, stroke=None, sw=1, op=None, dash=None):
    fill = fill if fill is not None else "none"
    s = '<circle cx="%s" cy="%s" r="%s" fill="%s"' % (cx, cy, r, fill)
    if stroke:
        s += ' stroke="%s" stroke-width="%s"' % (stroke, sw)
    if dash:
        s += ' stroke-dasharray="%s"' % dash
    if op is not None:
        s += ' opacity="%s"' % op
    return s + "/>"


def line(x1, y1, x2, y2, stroke=None, sw=1, dash=None, cap="round", op=None):
    stroke = stroke or C["border"]
    s = ('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s" '
         'stroke-linecap="%s"' % (x1, y1, x2, y2, stroke, sw, cap))
    if dash:
        s += ' stroke-dasharray="%s"' % dash
    if op is not None:
        s += ' opacity="%s"' % op
    return s + "/>"


def path(d, fill=None, stroke=None, sw=1.6, cap="round", join="round", op=None, dash=None):
    fill = fill if fill is not None else "none"
    s = '<path d="%s" fill="%s"' % (d, fill)
    if stroke:
        s += ' stroke="%s" stroke-width="%s" stroke-linecap="%s" stroke-linejoin="%s"' % (
            stroke, sw, cap, join)
    if dash:
        s += ' stroke-dasharray="%s"' % dash
    if op is not None:
        s += ' opacity="%s"' % op
    return s + "/>"


def poly(points, fill=None, stroke=None, sw=1.6, op=None):
    pts = " ".join("%s,%s" % (round(p[0], 1), round(p[1], 1)) for p in points)
    fill = fill if fill is not None else "none"
    s = '<polygon points="%s" fill="%s"' % (pts, fill)
    if stroke:
        s += ' stroke="%s" stroke-width="%s" stroke-linejoin="round"' % (stroke, sw)
    if op is not None:
        s += ' opacity="%s"' % op
    return s + "/>"


def pline(points, stroke=None, sw=2, op=None):
    pts = " ".join("%s,%s" % (round(p[0], 1), round(p[1], 1)) for p in points)
    s = '<polyline points="%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round"' % (
        pts, stroke or C["primary"], sw)
    if op is not None:
        s += ' opacity="%s"' % op
    return s + "/>"


def card(x, y, w, h, r=14, fill=None, stroke=None, shadow=True):
    fill = fill or C["card"]
    stroke = stroke if stroke is not None else C["border"]
    f = ' filter="url(#soft)"' if shadow else ""
    return ('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" stroke="%s" '
            'stroke-width="1"%s/>' % (x, y, w, h, r, fill, stroke, f))


def defs():
    return """<defs>
  <filter id="soft" x="-20%" y="-20%" width="140%" height="140%">
    <feDropShadow dx="0" dy="2" stdDeviation="6" flood-color="#0F1B2D" flood-opacity="0.07"/>
  </filter>
  <filter id="soft2" x="-20%" y="-20%" width="140%" height="140%">
    <feDropShadow dx="0" dy="6" stdDeviation="14" flood-color="#0F1B2D" flood-opacity="0.10"/>
  </filter>
  <linearGradient id="brandPanel" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#EAF1FF"/><stop offset="0.55" stop-color="#F3F7FF"/>
    <stop offset="1" stop-color="#FFFFFF"/>
  </linearGradient>
  <linearGradient id="areaFill" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#2563EB" stop-opacity="0.22"/>
    <stop offset="1" stop-color="#2563EB" stop-opacity="0.02"/>
  </linearGradient>
  <linearGradient id="areaFill2" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#0F9D58" stop-opacity="0.20"/>
    <stop offset="1" stop-color="#0F9D58" stop-opacity="0.02"/>
  </linearGradient>
</defs>"""


def svg_open(title, w=W, h=H):
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%s" height="%s" '
            'viewBox="0 0 %s %s" role="img" aria-label="%s">\n%s\n'
            '<rect x="0" y="0" width="%s" height="%s" fill="%s"/>'
            % (w, h, w, h, esc(title), defs(), w, h, C["bg"]))


def svg_close():
    return "</svg>\n"


# ---------------------------------------------------------------------- icones
def icon(kind, x, y, s=18, color=None, sw=1.7):
    """Icone linear simples desenhado numa caixa de s x s a partir de (x, y)."""
    c = color or C["primary"]
    if kind == "grid":
        r = []
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            r.append(rect(x + 1 + dx * 9, y + 1 + dy * 9, 7, 7, 2, stroke=c, sw=sw))
        return "".join(r)
    if kind == "calendar":
        return (rect(x + 1, y + 3, 16, 14, 3, stroke=c, sw=sw)
                + line(x + 1, y + 8, x + 17, y + 8, c, sw)
                + line(x + 5.5, y + 1, x + 5.5, y + 5, c, sw)
                + line(x + 12.5, y + 1, x + 12.5, y + 5, c, sw)
                + circle(x + 6, y + 12, 1.1, fill=c)
                + circle(x + 10, y + 12, 1.1, fill=c))
    if kind == "clock":
        return (circle(x + 9, y + 9, 7.6, stroke=c, sw=sw)
                + path("M%s,%s L%s,%s L%s,%s" % (x + 9, y + 5, x + 9, y + 9.5, x + 12.5, y + 11), stroke=c, sw=sw))
    if kind == "list":
        out = []
        for i in range(3):
            yy = y + 4 + i * 5
            out.append(circle(x + 2.5, yy, 1.3, fill=c))
            out.append(line(x + 6.5, yy, x + 16, yy, c, sw))
        return "".join(out)
    if kind == "users":
        return (circle(x + 7, y + 6.5, 3.4, stroke=c, sw=sw)
                + path("M%s,%s c0,-3.4 2.6,-5.6 5.6,-5.6 s5.6,2.2 5.6,5.6" % (x + 1.6, y + 16.5), stroke=c, sw=sw)
                + path("M%s,%s c0,-3.4 2.6,-5.6 5.6,-5.6 s5.6,2.2 5.6,5.6"
                       % (x + 1.6 - 1.6, y + 16.5), stroke="none", sw=0)
                + path("M%s,%s c0,-3.4 2.6,-5.6 5.6,-5.6 s5.6,2.2 5.6,5.6" % (x + 1.6, y + 16.5), stroke=c, sw=sw)
                + circle(x + 14.6, y + 7.6, 2.6, stroke=c, sw=sw)
                + path("M%s,%s c0,-2.8 1.6,-4.6 3.8,-4.6" % (x + 12.4, y + 16.5), stroke=c, sw=sw))
    if kind == "tag":
        return (path("M%s,%s L%s,%s L%s,%s L%s,%s Z"
                     % (x + 2, y + 8.6, x + 8.6, y + 2, x + 16, y + 9.4, x + 9.4, y + 16), stroke=c, sw=sw)
                + circle(x + 8, y + 6.6, 1.4, fill=c))
    if kind == "chart":
        return (rect(x + 1, y + 10, 4.2, 7, 1.5, fill=c)
                + rect(x + 6.9, y + 6, 4.2, 11, 1.5, fill=c)
                + rect(x + 12.8, y + 2, 4.2, 15, 1.5, fill=c))
    if kind == "money":
        return (rect(x + 1, y + 3.5, 16, 11.5, 3, stroke=c, sw=sw)
                + circle(x + 9, y + 9.2, 3, stroke=c, sw=sw)
                + circle(x + 4.2, y + 6.4, 0.9, fill=c))
    if kind == "gear":
        out = [circle(x + 9, y + 9, 6.6, stroke=c, sw=sw), circle(x + 9, y + 9, 2.4, fill=c)]
        for i in range(8):
            a = math.radians(i * 45)
            out.append(line(x + 9 + 7.2 * math.cos(a), y + 9 + 7.2 * math.sin(a),
                            x + 9 + 9.0 * math.cos(a), y + 9 + 9.0 * math.sin(a), c, sw))
        return "".join(out)
    if kind == "search":
        return (circle(x + 7.6, y + 7.6, 5.6, stroke=c, sw=sw)
                + line(x + 11.7, y + 11.7, x + 16, y + 16, c, sw))
    if kind == "bell":
        return (path("M%s,%s v-3.6 a5.2,5.2 0 0 1 10.4,0 V%s" % (x + 3.8, y + 12.6, y + 12.6), stroke=c, sw=sw)
                + line(x + 1.8, y + 12.6, x + 16.2, y + 12.6, c, sw)
                + path("M%s,%s a2.6,2.6 0 0 0 5.2,0" % (x + 6.4, y + 14.2), stroke=c, sw=sw))
    if kind == "plus":
        return line(x + 9, y + 3, x + 9, y + 15, c, sw + 0.2) + line(x + 3, y + 9, x + 15, y + 9, c, sw + 0.2)
    if kind == "check":
        return path("M%s,%s l4,4.2 l8.4,-9.4" % (x + 2.6, y + 9.4), stroke=c, sw=sw + 0.4)
    if kind == "x":
        return line(x + 4, y + 4, x + 14, y + 14, c, sw) + line(x + 14, y + 4, x + 4, y + 14, c, sw)
    if kind == "cloud":
        return (path("M%s,%s a4.4,4.4 0 0 1 0.6,-8.8 a5.6,5.6 0 0 1 10.6,1.4 a3.6,3.6 0 0 1 -1.2,7.4 Z"
                     % (x + 4.4, y + 14.4), stroke=c, sw=sw))
    if kind == "phone":
        return path("M%s,%s c1.6,3.6 4.4,6.4 8,8 l2.2,-2.2 l-2.6,-2.6 l-1.6,1.6 c-1.2,-0.7 -2.2,-1.7 -2.9,-2.9 "
                    "l1.6,-1.6 l-2.6,-2.6 Z" % (x + 1.6, y + 2), fill=c, stroke=c, sw=1)
    if kind == "chat":
        return (path("M%s,%s h11.4 a2.6,2.6 0 0 1 2.6,2.6 v6 a2.6,2.6 0 0 1 -2.6,2.6 h-6.4 l-3.4,3 v-3 h-1.6 "
                     "a2.6,2.6 0 0 1 -2.6,-2.6 v-6 a2.6,2.6 0 0 1 2.6,-2.6 Z" % (x + 1.4, y + 2.6), stroke=c, sw=sw)
                + path("M%s,%s l2.4,2.6 l4.6,-5" % (x + 6, y + 8.6), stroke=c, sw=sw))
    if kind == "pin":
        return (path("M%s,%s a5.4,5.4 0 0 1 10.8,0 c0,4 -5.4,10.4 -5.4,10.4 s-5.4,-6.4 -5.4,-10.4 Z"
                     % (x + 3.6, y + 6.2), stroke=c, sw=sw)
                + circle(x + 9, y + 6.2, 2, stroke=c, sw=sw))
    if kind == "edit":
        return (path("M%s,%s l2.4,-2.4 l5.4,5.4 l-2.4,2.4 Z" % (x + 3, y + 12.4), stroke=c, sw=sw)
                + path("M%s,%s l7.4,-7.4 l2.2,2.2" % (x + 3, y + 12.4), stroke=c, sw=sw))
    if kind == "download":
        return (line(x + 9, y + 2.6, x + 9, y + 12, c, sw)
                + path("M%s,%s l-3.4,-3.4 M%s,%s l3.4,-3.4" % (x + 5.6, y + 8.6, x + 12.4, y + 8.6), stroke=c, sw=sw)
                + path("M%s,%s h-6 v2.6 h12 v-2.6 h-6 Z" % (x + 15, y + 16.4, ), stroke=c, sw=sw))
    if kind == "chevron-down":
        return path("M%s,%s l5,5 l5,-5" % (x + 4, y + 6.5), stroke=c, sw=sw)
    if kind == "chevron-left":
        return path("M%s,%s l-5,5 l5,5" % (x + 11.5, y + 4), stroke=c, sw=sw)
    if kind == "chevron-right":
        return path("M%s,%s l5,5 l-5,5" % (x + 6.5, y + 4), stroke=c, sw=sw)
    if kind == "sparkle":
        return (path("M%s,%s l1.8,4.4 l4.4,1.8 l-4.4,1.8 l-1.8,4.4 l-1.8,-4.4 l-4.4,-1.8 l4.4,-1.8 Z"
                     % (x + 9, y + 1.4), fill=c))
    if kind == "shield":
        return (path("M%s,%s l6.6,-2.4 v5.2 c0,3.6 -2.6,6.2 -6.6,7.6 c-4,-1.4 -6.6,-4 -6.6,-7.6 v-5.2 Z"
                     % (x + 9, y + 3), stroke=c, sw=sw))
    if kind == "filter":
        return (path("M%s,%s h12 l-4.6,5.4 v5.6 l-2.8,-1.6 v-4 Z" % (x + 3, y + 4), stroke=c, sw=sw))
    if kind == "wifi":
        return (path("M%s,%s a10,10 0 0 1 12.4,0" % (x + 2.8, y + 9), stroke=c, sw=sw)
                + path("M%s,%s a6,6 0 0 1 7.6,0" % (x + 5.2, y + 11.6), stroke=c, sw=sw)
                + circle(x + 9, y + 14.6, 1.2, fill=c))
    return circle(x + 9, y + 9, 7, stroke=c, sw=sw)


# ------------------------------------------------------------- blocos de layout
NAV = [
    ("grid",      "Dashboard"),
    ("calendar",  "Agenda"),
    ("list",      "Agendamentos"),
    ("users",     "Clientes"),
    ("tag",       "Serviços"),
    ("shield",    "Profissionais"),
    ("money",     "Financeiro"),
    ("chart",     "Relatórios"),
    ("gear",      "Configurações"),
]


def logo(x, y):
    out = [rect(x, y, 38, 38, 11, fill=C["primary"]),
           rect(x + 9.5, y + 12, 19, 15, 4, fill="none", stroke="#FFFFFF", sw=1.7),
           line(x + 9.5, y + 17, x + 28.5, y + 17, "#FFFFFF", 1.7),
           line(x + 14, y + 9.5, x + 14, y + 14, "#FFFFFF", 1.7),
           line(x + 24, y + 9.5, x + 24, y + 14, "#FFFFFF", 1.7),
           circle(x + 21.6, y + 22.4, 1.6, fill="#FFFFFF"),
           ]
    out.append(text(x + 50, y + 17, "AgendaPro", 17, C["text"], 700, ls=-0.2))
    out.append(text(x + 50, y + 32, "Gestão inteligente", 10.5, C["muted"], 500))
    return "".join(out)


def sidebar(active="Dashboard"):
    out = [rect(0, 0, SIDEBAR_W, H, 0, fill=C["card"]),
           line(SIDEBAR_W - 0.5, 0, SIDEBAR_W - 0.5, H, C["border"]),
           logo(22, 22)]
    out.append(text(22, 92, "MENU", 10, C["muted"], 700, ls=1.2))
    y = 104
    for kind, label in NAV:
        h = 42
        if label == active:
            out.append(rect(12, y, SIDEBAR_W - 24, h, 10, fill=C["primary_l"]))
            out.append(icon(kind, 26, y + 12, 18, C["primary"]))
            out.append(text(56, y + 26, label, 13.5, C["primary"], 700))
        else:
            out.append(icon(kind, 26, y + 12, 18, C["sub"]))
            out.append(text(56, y + 26, label, 13.5, C["sub"], 500))
        y += h + 4

    # bloco de sincronizacao (rodape)
    by = 700
    out.append(rect(16, by, SIDEBAR_W - 32, 88, 12, fill="#F8FAFD", stroke=C["border2"]))
    out.append(circle(34, by + 24, 4, fill=C["green"]))
    out.append(text(46, by + 28, "Sincronizado", 12, C["text"], 600))
    out.append(text(34, by + 48, "Última atualização 12:41", 10.5, C["muted"], 400))
    out.append(line(28, by + 60, SIDEBAR_W - 28, by + 60, C["border2"]))
    out.append(icon("cloud", 28, by + 65, 15, C["sub"]))
    out.append(text(52, by + 78, "Backup local ativo", 10.5, C["sub"], 500))

    # usuario
    out.append(line(16, 812, SIDEBAR_W - 16, 812, C["border2"]))
    out.append(circle(38, 848, 18, fill=C["purple_l"]))
    out.append(text(38, 853, "MR", 12.5, C["purple"], 700, anchor="middle"))
    out.append(text(66, 844, "Marina Ribeiro", 12.5, C["text"], 600))
    out.append(text(66, 860, "Administradora", 10.5, C["muted"], 400))
    out.append(icon("chevron-right", 208, 840, 14, C["muted"]))
    return "".join(out)


def topbar(title, subtitle="", primary="Novo agendamento"):
    out = [rect(SIDEBAR_W, 0, W - SIDEBAR_W, TOPBAR_H, 0, fill=C["card"]),
           line(SIDEBAR_W, TOPBAR_H - 0.5, W, TOPBAR_H - 0.5, C["border"]),
           text(CONTENT_X, 36, title, 19, C["text"], 700, ls=-0.2)]
    if subtitle:
        out.append(text(CONTENT_X, 57, subtitle, 12, C["muted"], 400))
    # busca
    out.append(rect(690, 20, 320, 36, 10, fill="#F5F7FB", stroke=C["border"]))
    out.append(icon("search", 704, 29, 18, C["muted"]))
    out.append(text(732, 43, "Buscar cliente, serviço ou telefone...", 12.5, C["muted"], 400))
    # notificacao
    out.append(rect(1030, 20, 36, 36, 10, fill="#F5F7FB", stroke=C["border"]))
    out.append(icon("bell", 1039, 29, 18, C["sub"]))
    out.append(circle(1058, 27, 5.5, fill=C["red"], stroke="#FFFFFF", sw=2))
    out.append(text(1058, 30, "3", 7.5, "#FFFFFF", 700, anchor="middle"))
    # botao primario
    bx, bw = 1082, 200
    out.append(rect(bx, 18, bw, 40, 10, fill=C["primary"]))
    out.append(icon("plus", bx + 16, 29, 18, "#FFFFFF"))
    out.append(text(bx + 42, 43, primary, 13, "#FFFFFF", 600))
    # avatar
    out.append(circle(1352, 38, 19, fill=C["primary_l"]))
    out.append(text(1352, 43, "MR", 12.5, C["primary"], 700, anchor="middle"))
    return "".join(out)


# ------------------------------------------------------------------- pedacinhos
def chip(x, y, label, fg, bg, w=None, h=22, dot=True, size=11):
    w = w or (len(label) * 6.3 + (30 if dot else 20))
    out = [rect(x, y, w, h, h / 2.0, fill=bg)]
    if dot:
        out.append(circle(x + 12, y + h / 2.0, 3.2, fill=fg))
    out.append(text(x + (22 if dot else w / 2.0), y + h / 2.0 + 4, label, size, fg, 600,
                    anchor="start" if dot else "middle"))
    return "".join(out), w


def avatar(x, y, name, color=None, r=18, size=12.5, fill=None):
    color = color or C["primary"]
    fill = fill or C["primary_l"]
    ini = "".join(p[0] for p in name.split()[:2]).upper()
    return (circle(x + r, y + r, r, fill=fill)
            + text(x + r, y + r + size * 0.36, ini, size, color, 700, anchor="middle"))


def progress(x, y, w, h, pct, color=None, bg=None):
    color = color or C["primary"]
    bg = bg or C["border2"]
    return (rect(x, y, w, h, h / 2.0, fill=bg)
            + rect(x, y, max(h, w * pct), h, h / 2.0, fill=color))


def kpi(x, y, w, label, value, delta=None, delta_kind="up", icon_kind="calendar", accent=None):
    accent = accent or C["primary"]
    out = [card(x, y, w, 104, 14)]
    out.append(rect(x + 20, y + 22, 36, 36, 10, fill=C["primary_l"] if accent == C["primary"] else "#F4F6FA"))
    out.append(icon(icon_kind, x + 29, y + 31, 18, accent))
    out.append(text(x + 68, y + 34, label, 11.5, C["muted"], 600, ls=0.2))
    out.append(text(x + 20, y + 82, value, 25, C["text"], 700, ls=-0.5))
    if delta:
        col = C["green"] if delta_kind == "up" else (C["red"] if delta_kind == "down" else C["sub"])
        bg = C["green_l"] if delta_kind == "up" else (C["red_l"] if delta_kind == "down" else "#F1F4F8")
        cw = len(delta) * 6.4 + 18
        out.append(rect(x + w - cw - 20, y + 64, cw, 22, 11, fill=bg))
        out.append(text(x + w - cw / 2.0 - 20, y + 79, delta, 11, col, 700, anchor="middle"))
    return "".join(out)


def hbar_chart(x, y, w, h, data, maxv=None, color=None, label_w=112, value_fmt=None):
    """data: [(label, value)] barras horizontais."""
    color = color or C["primary"]
    maxv = maxv or max(v for _, v in data)
    out = []
    track = w - label_w - 64
    step = h / float(len(data))
    bh = min(14, step * 0.5)
    for i, (lab, val) in enumerate(data):
        cy = y + i * step + (step - bh) / 2.0
        out.append(text(x, cy + bh - 2, lab, 12, C["sub"], 500))
        out.append(rect(x + label_w, cy, track, bh, bh / 2.0, fill="#F1F4F8"))
        pw = max(6, track * (val / float(maxv)))
        out.append(rect(x + label_w, cy, pw, bh, bh / 2.0, fill=color))
        out.append(text(x + label_w + track + 12, cy + bh - 2,
                        (value_fmt or (lambda v: str(v)))(val), 12, C["text"], 700))
    return "".join(out)


def vbars(x, y, w, h, data, color=None, hi_index=None, hi_color=None, show_values=False):
    """data: [(label, value)] barras verticais."""
    color = color or "#BBD0FA"
    hi_color = hi_color or C["primary"]
    out = []
    maxv = max(v for _, v in data)
    step = w / float(len(data))
    bw = min(38, step * 0.52)
    for i, (lab, val) in enumerate(data):
        bh = (h - 26) * (val / float(maxv))
        bx = x + i * step + (step - bw) / 2.0
        by = y + h - 26 - bh
        col = hi_color if i == hi_index else color
        out.append(rect(bx, by, bw, bh, 7, fill=col))
        if show_values:
            out.append(text(bx + bw / 2.0, by - 7, str(val), 10.5, C["sub"], 600, anchor="middle"))
        out.append(text(bx + bw / 2.0, y + h - 8, lab, 11, C["muted"], 500, anchor="middle"))
    return "".join(out)


def donut(cx, cy, r, thickness, slices, center_top="", center_bottom=""):
    """slices: [(valor, cor)] - desenhado com stroke-dasharray."""
    total = float(sum(v for v, _ in slices))
    circ = 2 * math.pi * r
    out = [circle(cx, cy, r, fill="none", stroke="#F1F4F8", sw=thickness)]
    acc = 0.0
    for val, col in slices:
        ln = circ * (val / total)
        out.append('<circle cx="%s" cy="%s" r="%s" fill="none" stroke="%s" stroke-width="%s" '
                   'stroke-dasharray="%s %s" stroke-dashoffset="%s" '
                   'transform="rotate(-90 %s %s)"/>'
                   % (cx, cy, r, col, thickness, round(ln, 2), round(circ - ln, 2),
                      round(-circ * (acc / total), 2), cx, cy))
        acc += val
    if center_top:
        out.append(text(cx, cy + 2, center_top, 20, C["text"], 700, anchor="middle", ls=-0.4))
    if center_bottom:
        out.append(text(cx, cy + 22, center_bottom, 11, C["muted"], 500, anchor="middle"))
    return "".join(out)


def legend(x, y, items, gap=18, size=12):
    """items: [(label, cor, valor)] em linha."""
    out = []
    cx = x
    for lab, col, val in items:
        out.append(circle(cx + 5, y - 4, 5, fill=col))
        out.append(text(cx + 16, y, lab, size, C["sub"], 500))
        if val:
            out.append(text(cx + 16 + len(lab) * 6.2 + 8, y, val, size, C["text"], 700))
        cx += 16 + len(lab) * 6.2 + (46 if val else 26) + gap
    return "".join(out)


def toolbar_button(x, y, label, icon_kind=None, w=None, h=36, primary=False, size=12.5):
    w = w or (len(label) * 6.6 + (44 if icon_kind else 28))
    if primary:
        out = [rect(x, y, w, h, 10, fill=C["primary"])]
        fg = "#FFFFFF"
        tx = x + (34 if icon_kind else 14)
    else:
        out = [rect(x, y, w, h, 10, fill=C["card"], stroke=C["border"])]
        fg = C["sub"]
        tx = x + (34 if icon_kind else 14)
    if icon_kind:
        out.append(icon(icon_kind, x + 12, y + 9, 18, fg))
    out.append(text(tx, y + h / 2.0 + 4.5, label, size, fg, 600))
    return "".join(out), w


def avatar_group(x, y, names, colors, r=13, overlap=9):
    out = []
    for i, (n, col) in enumerate(zip(names, colors)):
        cx = x + i * (2 * r - overlap) + r
        out.append(circle(cx, y + r, r, fill="#FFFFFF"))
        out.append(circle(cx, y + r, r - 1.5, fill=col[1]))
        out.append(text(cx, y + r + 4.5, n[:2].upper(), 10, col[0], 700, anchor="middle"))
    return "".join(out)
