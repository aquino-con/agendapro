# -*- coding: utf-8 -*-
"""
build_svgs.py - Gera os mockups SVG (tema claro) da Agenda Inteligente.
Execucao:  python mockups/build_svgs.py
Saida:     mockups/svg/*.svg  +  mockups/preview.html
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import svgkit as K  # noqa: E402
from svgkit import C, W, H, text, rect, circle, line, path, poly, pline, card, icon  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "svg")
os.makedirs(OUT, exist_ok=True)

CX, CW, CY = K.CONTENT_X, K.CONTENT_W, K.CONTENT_Y
BOTTOM = H - 40  # 860

SCREENS = []


def save(name, title, body, w=W, h=H):
    if isinstance(body, (list, tuple)):
        body = "\n".join(body)
    svg = K.svg_open(title, w, h) + body + K.svg_close()
    with open(os.path.join(OUT, name + ".svg"), "w", encoding="utf-8") as f:
        f.write(svg)
    SCREENS.append((name, title))
    print("gerado:", name + ".svg")


def field(x, y, w, label, value, hint=None, h=46, muted=False):
    out = [text(x, y - 10, label, 11.5, C["sub"], 600, ls=0.2),
           rect(x, y, w, h, 10, fill="#FCFDFE", stroke=C["border"])]
    out.append(text(x + 16, y + h / 2.0 + 4.5, value, 13, C["muted"] if muted else C["text"], 400 if muted else 500))
    if hint:
        out.append(text(x + w - 16, y + h / 2.0 + 4.5, hint, 12, C["muted"], 500, anchor="end"))
    return "".join(out)


def toggle(x, y, on=True, w=44, h=24):
    if on:
        return (rect(x, y, w, h, h / 2.0, fill=C["primary"])
                + circle(x + w - h / 2.0, y + h / 2.0, h / 2.0 - 3, fill="#FFFFFF"))
    return (rect(x, y, w, h, h / 2.0, fill="#DDE4EC")
            + circle(x + h / 2.0, y + h / 2.0, h / 2.0 - 3, fill="#FFFFFF"))


def checkbox(x, y, checked=True, label="", size=18):
    out = []
    if checked:
        out.append(rect(x, y, size, size, 5, fill=C["primary"]))
        out.append(path("M%.1f,%.1f l%.1f,%.1f l%.1f,-%.1f" % (x + 4.2, y + 9.2, 3.4, 3.7, 6.6, -7.8),
                        stroke="#FFFFFF", sw=2))
    else:
        out.append(rect(x, y, size, size, 5, fill="#FFFFFF", stroke=C["border"]))
    if label:
        out.append(text(x + size + 9, y + size / 2.0 + 4.5, label, 12.5, C["sub"], 500))
    return "".join(out)


def table_head(x, y, w, cols, h=46, bg="#F8FAFD"):
    """cols: [(label, largura, align)]"""
    out = [rect(x, y, w, h, 12, fill=bg)]
    cx = x + 20
    for label, cwid, align in cols:
        if align == "right":
            out.append(text(cx + cwid - 8, y + h / 2.0 + 4.5, label, 11.5, C["muted"], 700,
                            anchor="end", ls=0.4))
        else:
            out.append(text(cx, y + h / 2.0 + 4.5, label, 11.5, C["muted"], 700, ls=0.4))
        cx += cwid
    return "".join(out)


# =============================================================== 1. LOGIN
def screen_login():
    b = [rect(0, 0, 720, H, 0, fill="url(#brandPanel)")]
    # marca
    b.append(K.logo(72, 64))
    # destaque
    b.append(rect(72, 196, 176, 30, 15, fill=C["primary_l"]))
    b.append(text(88, 216, "Versão 1.0 · Local-first", 11.5, C["primary"], 700))
    b.append(text(72, 300, "Sua agenda inteira,", 42, C["text"], 700, ls=-1.2))
    b.append(text(72, 348, "no seu computador.", 42, C["primary"], 700, ls=-1.2))
    b.append(text(72, 396, "Agendamentos, clientes, serviços, financeiro e lembretes", 14.5, C["sub"], 400))
    b.append(text(72, 420, "automáticos — funcionando offline e sincronizando quando quiser.", 14.5, C["sub"], 400))
    feats = [
        ("check", "Funciona 100% offline com banco SQLite local"),
        ("wifi", "Sincroniza com a internet quando estiver disponível"),
        ("chat", "Lembretes automáticos por WhatsApp para reduzir faltas"),
        ("chart", "Relatórios de ocupação, receita e desempenho da equipe"),
    ]
    y = 480
    for ic, label in feats:
        b.append(circle(84, y - 5, 15, fill="#FFFFFF", stroke=C["border"]))
        b.append(icon(ic, 75, y - 14, 18, C["primary"]))
        b.append(text(112, y, label, 13.5, C["sub"], 500))
        y += 44
    b.append(line(72, 792, 648, 792, C["border"]))
    b.append(icon("shield", 74, 812, 18, C["sub"]))
    b.append(text(102, 826, "Seus dados são seus: ficam no seu disco, com backup local e em nuvem opcional.",
                  11.5, C["muted"], 400))

    # painel direito
    b.append(rect(720, 0, W - 720, H, 0, fill=C["card"]))
    bx, bw = 840, 480
    # cartao de login
    b.append(card(bx, 150, bw, 600, 18, shadow=True))
    b.append(text(bx + 40, 208, "Bem-vindo de volta", 24, C["text"], 700, ls=-0.4))
    b.append(text(bx + 40, 234, "Acesse sua agenda para continuar.", 13, C["sub"], 400))

    b.append(field(bx + 40, 288, bw - 80, "E-mail", "marina@estudiobella.com.br"))
    b.append(field(bx + 40, 372, bw - 80, "Senha", "••••••••••", hint="Mostrar"))

    b.append(checkbox(bx + 40, 440, True, "Manter conectada neste computador"))
    b.append(text(bx + bw - 40, 454, "Esqueci minha senha", 12.5, C["primary"], 600, anchor="end"))

    b.append(rect(bx + 40, 484, bw - 80, 48, 11, fill=C["primary"]))
    b.append(text(bx + bw / 2.0, 514, "Entrar", 14.5, "#FFFFFF", 700, anchor="middle"))

    b.append(line(bx + 40, 562, bx + bw / 2.0 - 24, 562, C["border"]))
    b.append(text(bx + bw / 2.0, 566, "ou", 12, C["muted"], 600, anchor="middle"))
    b.append(line(bx + bw / 2.0 + 24, 562, bx + bw - 40, 562, C["border"]))

    b.append(rect(bx + 40, 590, bw - 80, 46, 11, fill="#FFFFFF", stroke=C["border"]))
    b.append(circle(bx + 66, 613, 10, fill=C["primary_l"]))
    b.append(text(bx + 66, 617, "G", 12, C["primary"], 700, anchor="middle"))
    b.append(text(bx + bw / 2.0 + 14, 618, "Continuar com Google Agenda", 13, C["sub"], 600, anchor="middle"))

    b.append(rect(bx + 40, 654, bw - 80, 46, 11, fill="#FFFFFF", stroke=C["border"]))
    b.append(icon("cloud", bx + 58, 668, 18, C["sub"]))
    b.append(text(bx + bw / 2.0 + 14, 682, "Entrar no modo somente local", 13, C["sub"], 600, anchor="middle"))

    b.append(text(bx + bw / 2.0, 726, "Não tem conta?  Criar conta gratuita", 12.5, C["sub"], 500, anchor="middle"))

    b.append(circle(952, 806, 16, fill=C["green_l"]))
    b.append(icon("wifi", 943, 797, 18, C["green"]))
    b.append(text(980, 812, "Conexão ativa · sincronização em tempo real", 12, C["muted"], 500))
    return b


# =============================================================== 2. DASHBOARD
def screen_dashboard():
    b = [K.sidebar("Dashboard"), K.topbar("Dashboard", "Quarta-feira, 12 de junho de 2024 · Estúdio Bella")]
    kw = (CW - 3 * 16) / 4.0
    kpis = [
        ("calendar", "Agendamentos hoje", "18", "+12% vs. ontem", "up", C["primary"]),
        ("chart", "Taxa de ocupação", "82%", "+5 p.p.", "up", C["green"]),
        ("money", "Receita prevista", "R$ 1.480", "68% recebido", "flat", C["purple"]),
        ("users", "Novos clientes", "6", "-2 vs. semana", "down", C["amber"]),
    ]
    for i, (ic, lab, val, d, kind, acc) in enumerate(kpis):
        b.append(K.kpi(CX + i * (kw + 16), CY, kw, lab, val, d, kind, ic, acc))

    # --- agenda de hoje
    x, y, w, h = CX, 224, 736, 636
    b.append(card(x, y, w, h, 16))
    b.append(text(x + 24, y + 36, "Agenda de hoje", 16, C["text"], 700))
    b.append(text(x + 24, y + 56, "6 atendimentos · 8h de trabalho", 12, C["muted"], 400))
    chip_svg, _ = K.chip(0, 0, "Qua, 12 de junho", C["primary"], C["primary_l"])
    b.append('<g transform="translate(%s,%s)">%s</g>' % (x + w - 160, y + 20, chip_svg))
    b.append(text(x + w - 24, y + 68, "Ver agenda completa →", 12, C["primary"], 600, anchor="end"))
    b.append(line(x + 24, y + 78, x + w - 24, y + 78, C["border2"]))

    rows = [
        ("09:00", "60 min", "João Pedro Alves", "Corte + Barba", "Carlos M.", "Confirmado", C["green"], C["green_l"], C["primary"]),
        ("10:00", "45 min", "Ana Paula Souza", "Escova + Tratamento", "Bianca R.", "Confirmado", C["green"], C["green_l"], C["teal"]),
        ("11:00", "90 min", "Marina Alves Costa", "Coloração", "Juliana R.", "Aguardando", C["amber"], C["amber_l"], C["purple"]),
        ("13:00", "30 min", "Carlos Eduardo Souza", "Barba", "Carlos M.", "Confirmado", C["green"], C["green_l"], C["primary"]),
        ("14:30", "60 min", "Rafael Lima Prado", "Corte masculino", "Diego M.", "Em atendimento", C["primary"], C["primary_l"], C["primary"]),
        ("16:00", "75 min", "Juliana Reis Melo", "Mechas + Corte", "Juliana R.", "A confirmar", C["muted"], "#F1F4F8", C["pink"]),
    ]
    ry = y + 92
    rh = 80
    for i, (hr, dur, nome, svc, prof, st, fg, bg, accent) in enumerate(rows):
        b.append(text(x + 24, ry + 30, hr, 13.5, C["text"], 700))
        b.append(text(x + 24, ry + 48, dur, 11, C["muted"], 500))
        b.append(rect(x + 76, ry + 14, 4, 56, 2, fill=accent))
        b.append(K.avatar(x + 90, ry + 16, nome, accent, 17, 12, K.C["primary_l"] if accent == C["primary"] else "#F1F4F8"))
        b.append(text(x + 136, ry + 32, nome, 13.5, C["text"], 600))
        b.append(text(x + 136, ry + 52, svc, 11.5, C["sub"], 400))
        b.append(text(x + 470, ry + 42, "com " + prof, 11.5, C["muted"], 500))
        cs, _ = K.chip(x + w - 148, ry + 30, st, fg, bg)
        b.append(cs)
        if i < len(rows) - 1:
            b.append(line(x + 24, ry + rh, x + w - 24, ry + rh, C["border2"]))
        ry += rh
    b.append(rect(x + 24, ry + 6, w - 48, 48, 12, fill="#F8FAFD", stroke=C["border2"]))
    b.append(icon("plus", x + 42, ry + 21, 18, C["primary"]))
    b.append(text(x + 70, ry + 36, "3 horários livres hoje: 12:00, 15:30 e 17:15", 12.5, C["sub"], 500))
    b.append(text(x + w - 40, ry + 36, "Encaixar cliente", 12.5, C["primary"], 700, anchor="end"))

    # --- ocupacao da semana
    x2, y2, w2 = 1016, 224, 400
    b.append(card(x2, y2, w2, 276, 16))
    b.append(text(x2 + 24, y2 + 36, "Ocupação da semana", 15, C["text"], 700))
    b.append(text(x2 + 24, y2 + 56, "Horários preenchidos por dia", 11.5, C["muted"], 400))
    cs, cw_ = K.chip(x2 + w2 - 108, y2 + 22, "Média 78%", C["green"], C["green_l"])
    b.append(cs)
    data = [("Seg", 86), ("Ter", 92), ("Qua", 74), ("Qui", 68), ("Sex", 95), ("Sáb", 81)]
    b.append(K.vbars(x2 + 24, y2 + 78, w2 - 48, 168, data, "#BFD3F8", 1, C["primary"], show_values=True))

    # --- alertas inteligentes
    y3, h3 = 516, 344
    b.append(card(x2, y3, w2, h3, 16))
    b.append(text(x2 + 24, y3 + 36, "Alertas inteligentes", 15, C["text"], 700))
    b.append(text(x2 + 24, y3 + 56, "Gerados automaticamente pelo sistema", 11.5, C["muted"], 400))
    b.append(line(x2 + 24, y3 + 74, x2 + w2 - 24, y3 + 74, C["border2"]))
    alerts = [
        ("check", C["green"], C["green_l"], "8 confirmações recebidas", "Clientes responderam via WhatsApp hoje"),
        ("bell", C["amber"], C["amber_l"], "2 clientes sem confirmação", "Atendimentos em menos de 3 horas"),
        ("sparkle", C["primary"], C["primary_l"], "Sugestão de encaixe", "12:00 livre com alta procura histórica"),
        ("money", C["red"], C["red_l"], "R$ 320 a receber", "2 pagamentos pendentes do dia"),
    ]
    ay = y3 + 92
    for ic, fg, bg, tit, sub in alerts:
        b.append(circle(x2 + 42, ay + 18, 17, fill=bg))
        b.append(icon(ic, x2 + 33, ay + 9, 18, fg))
        b.append(text(x2 + 70, ay + 14, tit, 13, C["text"], 600))
        b.append(text(x2 + 70, ay + 32, sub, 11, C["muted"], 400))
        ay += 60
    return b


# =============================================================== 3. AGENDA SEMANAL
DAYS = [("Seg", "10"), ("Ter", "11"), ("Qua", "12"), ("Qui", "13"), ("Sex", "14"), ("Sáb", "15")]
PAL = {
    "primary": (C["primary"], C["primary_l"]),
    "purple": (C["purple"], C["purple_l"]),
    "teal": (C["teal"], C["teal_l"]),
    "amber": (C["amber"], C["amber_l"]),
    "pink": (C["pink"], C["pink_l"]),
    "green": (C["green"], C["green_l"]),
}
AGENDA = {
    0: [(9.0, 1.0, "Corte + Barba", "João Pedro", "primary"),
        (11.0, 1.5, "Coloração", "Marina Alves", "purple"),
        (14.0, 1.0, "Corte masculino", "Rafael Lima", "primary"),
        (16.0, 0.75, "Barba", "Carlos Souza", "teal")],
    1: [(8.5, 1.0, "Escova + Tratamento", "Ana Paula", "amber"),
        (10.5, 1.0, "Corte feminino", "Bianca Rocha", "pink"),
        (13.5, 2.0, "Mechas", "Juliana Reis", "purple"),
        (17.0, 1.0, "Corte masculino", "Diego Matos", "primary")],
    2: [(9.0, 1.0, "Corte + Barba", "Bruno Dias", "primary"),
        (11.0, 1.0, "Hidratação", "Larissa Melo", "teal"),
        (14.5, 1.5, "Coloração", "Sofia Nunes", "purple"),
        (16.5, 0.75, "Barba", "Marcos Vieira", "primary")],
    3: [(8.0, 1.0, "Corte masculino", "Pedro Henrique", "primary"),
        (10.0, 1.0, "Escova", "Camila Prado", "amber"),
        (13.5, 1.0, "Corte infantil", "Théo Araújo", "green"),
        (15.0, 2.0, "Mechas + Corte", "Renata Lima", "purple")],
    4: [(9.0, 1.5, "Coloração", "Aline Costa", "purple"),
        (11.0, 1.0, "Corte feminino", "Paula Freitas", "pink"),
        (13.0, 1.0, "Barba", "Otávio Reis", "primary"),
        (15.0, 1.0, "Escova", "Helena Braga", "amber"),
        (16.5, 1.0, "Corte masculino", "Igor Salles", "primary")],
    5: [(8.5, 1.0, "Corte + Barba", "Lucas Alves", "primary"),
        (10.0, 1.0, "Corte infantil", "Nina Duarte", "green"),
        (11.5, 1.0, "Escova", "Fernanda Lopes", "amber"),
        (13.0, 1.5, "Coloração", "Tati Moraes", "purple"),
        (15.0, 1.0, "Corte masculino", "Vitor Hugo", "primary")],
}


def screen_agenda():
    b = [K.sidebar("Agenda"), K.topbar("Agenda", "Semana de 10 a 15 de junho de 2024", "Novo agendamento")]
    # barra de ferramentas
    y = CY
    b.append(rect(CX, y, 36, 36, 10, fill=C["card"], stroke=C["border"]))
    b.append(icon("chevron-left", CX + 9, y + 9, 18, C["sub"]))
    b.append(rect(CX + 42, y, 36, 36, 10, fill=C["card"], stroke=C["border"]))
    b.append(icon("chevron-right", CX + 51, y + 9, 18, C["sub"]))
    tb, tw = K.toolbar_button(CX + 86, y, "Hoje", w=76)
    b.append(tb)
    tb, tw = K.toolbar_button(CX + 172, y, "Semana · 10–15 jun", "calendar", w=210)
    b.append(tb)
    tb, tw = K.toolbar_button(CX + 394, y, "Todos os profissionais", "users", w=218)
    b.append(tb)
    # segmentado de visao
    sx = CX + CW - 268
    b.append(rect(sx, y, 268, 36, 10, fill="#F1F4F8"))
    for i, lab in enumerate(["Dia", "Semana", "Mês"]):
        seg = 84
        if lab == "Semana":
            b.append(rect(sx + 4 + i * seg, y + 4, seg, 28, 8, fill=C["card"]))
            b.append(text(sx + 4 + i * seg + seg / 2.0, y + 23, lab, 12.5, C["text"], 700, anchor="middle"))
        else:
            b.append(text(sx + 4 + i * seg + seg / 2.0, y + 23, lab, 12.5, C["sub"], 500, anchor="middle"))

    # grade
    gx, gy, gw, gh = CX, 164, CW, 696
    b.append(card(gx, gy, gw, gh, 16))
    time_w = 68
    days_x = gx + time_w
    days_w = gw - time_w
    col_w = days_w / 6.0
    head_h = 48
    b.append(rect(gx, gy, gw, head_h, 16, fill="#FBFCFE"))
    b.append(rect(gx, gy + head_h - 16, gw, 16, 0, fill="#FBFCFE"))
    b.append(line(gx, gy + head_h, gx + gw, gy + head_h, C["border"]))
    for i, (dn, dd) in enumerate(DAYS):
        cx = days_x + col_w * i + col_w / 2.0
        if i == 2:
            b.append(rect(cx - 44, gy + 9, 88, 32, 9, fill=C["primary_l"]))
            b.append(text(cx, gy + 24, dn, 11, C["primary"], 700, anchor="middle"))
            b.append(text(cx, gy + 40, dd, 13.5, C["primary"], 700, anchor="middle"))
        else:
            b.append(text(cx, gy + 24, dn, 11, C["muted"], 600, anchor="middle"))
            b.append(text(cx, gy + 40, dd, 13.5, C["sub"], 700, anchor="middle"))
        if i:
            b.append(line(days_x + col_w * i, gy + 4, days_x + col_w * i, gy + gh - 4, C["border2"]))

    top = gy + head_h
    hour_h = 58.0
    # linhas de hora
    for hh in range(8, 20):
        yy = top + (hh - 8) * hour_h
        b.append(line(gx + 8, yy, gx + gw - 8, yy, C["border2"]))
        if hh < 19:
            b.append(text(gx + 22, yy + 16, "%02d:00" % hh, 11, C["muted"], 600))
            b.append(text(gx + 22, yy + 32, "%02d:30" % hh, 10, "#BFCAD8", 500))
    # almoco
    for i in range(6):
        ly = top + (12 - 8) * hour_h
        b.append(rect(days_x + col_w * i + 3, ly, col_w - 6, hour_h - 4, 6, fill="#F4F6FA"))
    b.append(text(days_x + col_w * 3 + col_w / 2.0, top + 3.6 * hour_h + 24, "Almoço", 11, "#B3BFCE", 600, anchor="middle"))

    # agendamentos
    for d, items in AGENDA.items():
        for start, dur, title, client, key in items:
            fg, bg = PAL[key]
            bx = days_x + col_w * d + 5
            by = top + (start - 8) * hour_h + 2
            bh = dur * hour_h - 5
            b.append(rect(bx, by, col_w - 10, bh, 8, fill=bg))
            b.append(rect(bx, by, 4, bh, 2, fill=fg))
            b.append(text(bx + 14, by + 19, title, 11.5, C["text"], 700))
            if bh > 40:
                b.append(text(bx + 14, by + 35, client, 10.5, C["sub"], 500))
            if bh > 62:
                b.append(text(bx + 14, by + 52, "%02d:%02d · %d min" % (int(start), (start % 1) * 60, int(dur * 60)),
                              10, fg, 600))
    # linha do agora
    now = 11.3
    ny = top + (now - 8) * hour_h
    nx0 = days_x + col_w * 2
    b.append(line(nx0, ny, nx0 + col_w, ny, C["red"], 2))
    b.append(circle(nx0 + 2, ny, 4.5, fill=C["red"]))

    # rodape / legenda
    b.append(line(gx + 8, gy + gh - 34, gx + gw - 8, gy + gh - 34, C["border2"]))
    lg = [("Confirmado", C["primary"]), ("Pendente", C["amber"]), ("Concluído", C["green"]),
          ("Bloqueio", "#DDE4EC"), ("Agora", C["red"])]
    lx = gx + 22
    for lab, col in lg:
        b.append(circle(lx + 5, gy + gh - 20, 5, fill=col))
        b.append(text(lx + 16, gy + gh - 16, lab, 11, C["muted"], 500))
        lx += 16 + len(lab) * 6.0 + 22
    b.append(text(gx + gw - 22, gy + gh - 16, "6 atendimentos hoje · 82% de ocupação", 11.5, C["sub"], 600, anchor="end"))
    return b


# =============================================================== 4. LISTA DE AGENDAMENTOS
def screen_agendamentos():
    b = [K.sidebar("Agendamentos"), K.topbar("Agendamentos", "48 registros no período selecionado")]
    y = CY
    b.append(rect(CX, y, 300, 36, 10, fill="#F5F7FB", stroke=C["border"]))
    b.append(icon("search", CX + 12, y + 9, 18, C["muted"]))
    b.append(text(CX + 40, y + 23, "Buscar por cliente ou serviço...", 12.5, C["muted"], 400))
    for i, (lab, on) in enumerate([("Todos", True), ("Confirmados", False), ("Pendentes", False),
                                   ("Concluídos", False), ("Cancelados", False)]):
        cw = len(lab) * 6.6 + 28
        cx = CX + 316 + i * 0
    chips = [("Todos", True), ("Confirmados", False), ("Pendentes", False), ("Concluídos", False), ("Cancelados", False)]
    cxp = CX + 316
    for lab, on in chips:
        cw = len(lab) * 6.4 + 26
        if on:
            b.append(rect(cxp, y, cw, 36, 18, fill=C["primary_l"]))
            b.append(text(cxp + cw / 2.0, y + 23, lab, 12, C["primary"], 700, anchor="middle"))
        else:
            b.append(rect(cxp, y, cw, 36, 18, fill=C["card"], stroke=C["border"]))
            b.append(text(cxp + cw / 2.0, y + 23, lab, 12, C["sub"], 500, anchor="middle"))
        cxp += cw + 8
    tb, _ = K.toolbar_button(CX + CW - 224, y, "Exportar CSV", "download", w=112)
    b.append(tb)

    tx, ty, tw2, th = CX, 156, CW, 704
    b.append(card(tx, ty, tw2, th, 16))
    b.append(text(tx + 24, ty + 34, "Agendamentos de junho", 15, C["text"], 700))
    b.append(text(tx + 24, ty + 54, "Ordenado por data de atendimento", 11.5, C["muted"], 400))
    tb, _ = K.toolbar_button(tx + tw2 - 176, ty + 20, "Filtros avançados", "filter", w=152)
    b.append(tb)

    cols = [("DATA / HORA", 150, "left"), ("CLIENTE", 250, "left"), ("SERVIÇO", 220, "left"),
            ("PROFISSIONAL", 170, "left"), ("VALOR", 110, "right"), ("STATUS", 150, "left")]
    hy = ty + 76
    b.append(table_head(tx + 16, hy, tw2 - 32, cols))
    rows = [
        ("12/06 · 09:00", "João Pedro Alves", "Corte + Barba", "Carlos Mendes", "R$ 75,00", "Confirmado", C["green"], C["green_l"]),
        ("12/06 · 11:00", "Marina Alves Costa", "Coloração", "Juliana Reis", "R$ 210,00", "Pendente", C["amber"], C["amber_l"]),
        ("12/06 · 14:30", "Rafael Lima Prado", "Corte masculino", "Diego Matos", "R$ 55,00", "Em atendimento", C["primary"], C["primary_l"]),
        ("12/06 · 16:00", "Juliana Reis Melo", "Mechas + Corte", "Juliana Reis", "R$ 280,00", "Confirmado", C["green"], C["green_l"]),
        ("13/06 · 08:00", "Pedro Henrique Dias", "Corte masculino", "Carlos Mendes", "R$ 55,00", "Confirmado", C["green"], C["green_l"]),
        ("13/06 · 10:00", "Camila Prado", "Escova", "Bianca Rocha", "R$ 90,00", "Pendente", C["amber"], C["amber_l"]),
        ("13/06 · 13:30", "Théo Araújo", "Corte infantil", "Diego Matos", "R$ 45,00", "Cancelado", C["red"], C["red_l"]),
        ("13/06 · 15:00", "Renata Lima", "Mechas + Corte", "Juliana Reis", "R$ 320,00", "Concluído", C["sub"], "#EEF1F5"),
    ]
    ry = hy + 46
    rh = 68
    for i, (dt, nm, svc, prof, val, st, fg, bg) in enumerate(rows):
        b.append(text(tx + 36, ry + 30, dt, 12.5, C["text"], 600))
        b.append(text(tx + 36, ry + 48, "60 min", 10.5, C["muted"], 400))
        b.append(K.avatar(tx + 186, ry + 17, nm, C["primary"], 17, 12, "#F1F4F8"))
        b.append(text(tx + 232, ry + 34, nm, 13, C["text"], 600))
        b.append(text(tx + 436, ry + 34, svc, 12.5, C["sub"], 500))
        b.append(text(tx + 656, ry + 34, prof, 12.5, C["sub"], 500))
        b.append(text(tx + 1066, ry + 34, val, 13, C["text"], 700, anchor="end"))
        cs, _ = K.chip(tx + 1106, ry + 22, st, fg, bg)
        b.append(cs)
        b.append(icon("edit", tx + 1276, ry + 26, 16, C["muted"]))
        b.append(icon("chevron-right", tx + 1300, ry + 26, 16, C["muted"]))
        if i < len(rows) - 1:
            b.append(line(tx + 32, ry + rh - 4, tx + tw2 - 32, ry + rh - 4, C["border2"]))
        ry += rh
    # paginacao
    b.append(line(tx + 32, ty + th - 62, tx + tw2 - 32, ty + th - 62, C["border2"]))
    b.append(text(tx + 36, ty + th - 34, "Mostrando 8 de 48 agendamentos", 12, C["muted"], 500))
    for i in range(4):
        px = tx + tw2 - 220 + i * 40
        on = i == 0
        b.append(rect(px, ty + th - 48, 32, 32, 9, fill=C["primary"] if on else C["card"],
                      stroke=None if on else C["border"]))
        b.append(text(px + 16, ty + th - 27, str(i + 1), 12, "#FFFFFF" if on else C["sub"], 600, anchor="middle"))
    return b


# =============================================================== 5. NOVO AGENDAMENTO
def screen_novo():
    b = [K.sidebar("Agendamentos"), K.topbar("Novo agendamento", "Passo 3 de 4 · Data e horário")]
    x, y, w, h = CX, CY, 736, 760
    b.append(card(x, y, w, h, 16))
    b.append(text(x + 24, y + 36, "Novo agendamento", 16, C["text"], 700))
    b.append(text(x + 24, y + 56, "Preencha os dados do atendimento", 12, C["muted"], 400))
    # stepper
    sx = x + w - 300
    steps = [("1", "Cliente", True), ("2", "Serviço", True), ("3", "Data", True), ("4", "Confirmar", False)]
    for i, (n, lab, done) in enumerate(steps):
        cxx = sx + i * 74
        if done:
            b.append(circle(cxx + 10, y + 34, 11, fill=C["primary"]))
            b.append(icon("check", cxx + 3, y + 27, 14, "#FFFFFF"))
        else:
            b.append(circle(cxx + 10, y + 34, 11, fill="#FFFFFF", stroke=C["border"], sw=2))
            b.append(text(cxx + 10, y + 38, n, 11, C["muted"], 700, anchor="middle"))
        b.append(text(cxx + 10, y + 60, lab, 10, C["muted"], 600, anchor="middle"))
        if i < 3:
            b.append(line(cxx + 24, y + 34, cxx + 62, y + 34, C["border"], 2))
    b.append(line(x + 24, y + 78, x + w - 24, y + 78, C["border2"]))

    # cliente
    b.append(text(x + 24, y + 108, "Cliente", 11.5, C["sub"], 600, ls=0.2))
    b.append(rect(x + 24, y + 118, w - 48, 52, 10, fill="#FCFDFE", stroke=C["border"]))
    b.append(K.avatar(x + 38, y + 127, "Marina Alves", C["purple"], 17, 12, C["purple_l"]))
    b.append(text(x + 82, y + 141, "Marina Alves Costa", 13.5, C["text"], 600))
    b.append(text(x + 82, y + 158, "(11) 98812-4477 · 14 atendimentos", 11, C["muted"], 400))
    b.append(text(x + w - 40, y + 150, "Alterar", 12, C["primary"], 600, anchor="end"))

    # servico
    b.append(text(x + 24, y + 196, "Serviço", 11.5, C["sub"], 600, ls=0.2))
    b.append(rect(x + 24, y + 206, w - 48, 52, 10, fill="#FCFDFE", stroke=C["border"]))
    b.append(rect(x + 36, y + 218, 28, 28, 8, fill=C["primary_l"]))
    b.append(icon("tag", x + 42, y + 223, 16, C["primary"]))
    b.append(text(x + 76, y + 229, "Coloração", 13.5, C["text"], 600))
    b.append(text(x + 76, y + 246, "90 min · R$ 210,00", 11, C["muted"], 400))
    b.append(icon("chevron-down", x + w - 52, y + 225, 18, C["muted"]))

    # profissional
    b.append(text(x + 24, y + 284, "Profissional", 11.5, C["sub"], 600, ls=0.2))
    profs = [("Juliana Reis", "Cabeleireira", C["purple"], True), ("Carlos Mendes", "Barbeiro", C["primary"], False),
             ("Bianca Rocha", "Esteticista", C["teal"], False)]
    pw = (w - 48 - 24) / 3.0
    for i, (nm, role, col, on) in enumerate(profs):
        px = x + 24 + i * (pw + 12)
        b.append(rect(px, y + 294, pw, 68, 12, fill=C["primary_l"] if on else "#FCFDFE",
                      stroke=C["primary"] if on else C["border"], sw=1.5 if on else 1))
        b.append(K.avatar(px + 14, y + 310, nm, col, 18, 12, col + "22" if False else "#FFFFFF"))
        b.append(text(px + 60, y + 324, nm, 12.5, C["text"], 600))
        b.append(text(px + 60, y + 341, role, 10.5, C["muted"], 400))
        if on:
            b.append(circle(px + pw - 16, y + 308, 8, fill=C["primary"]))
            b.append(icon("check", px + pw - 21, y + 303, 10, "#FFFFFF"))

    # data
    b.append(text(x + 24, y + 388, "Data", 11.5, C["sub"], 600, ls=0.2))
    dias = [("Seg", "10"), ("Ter", "11"), ("Qua", "12"), ("Qui", "13"), ("Sex", "14"), ("Sáb", "15"), ("Dom", "16")]
    dw = (w - 48 - 6 * 8) / 7.0
    for i, (dn, dd) in enumerate(dias):
        px = x + 24 + i * (dw + 8)
        on = i == 2
        blk = i == 6
        fill = C["primary"] if on else ("#F4F6FA" if blk else "#FCFDFE")
        b.append(rect(px, y + 398, dw, 62, 11, fill=fill, stroke="none" if (on or blk) else C["border"]))
        b.append(text(px + dw / 2.0, y + 421, dn, 10.5, "#FFFFFF" if on else C["muted"], 600, anchor="middle"))
        b.append(text(px + dw / 2.0, y + 441, dd, 15, "#FFFFFF" if on else (C["muted"] if blk else C["text"]),
                      700, anchor="middle"))

    # horarios
    b.append(text(x + 24, y + 496, "Horários disponíveis", 11.5, C["sub"], 600, ls=0.2))
    b.append(text(x + w - 24, y + 496, "Fuso: America/Sao_Paulo", 10.5, C["muted"], 400, anchor="end"))
    slots = [("09:00", "livre"), ("09:45", "livre"), ("10:30", "ocupado"), ("11:15", "livre"),
             ("13:00", "livre"), ("13:45", "ocupado"), ("14:30", "livre"), ("15:15", "livre"),
             ("16:00", "selecionado"), ("16:45", "livre"), ("17:30", "livre"), ("18:15", "livre")]
    sw_ = (w - 48 - 5 * 10) / 6.0
    for i, (hh, st) in enumerate(slots):
        col = i % 6
        row = i // 6
        px = x + 24 + col * (sw_ + 10)
        py = y + 508 + row * 48
        if st == "selecionado":
            b.append(rect(px, py, sw_, 38, 10, fill=C["primary"]))
            b.append(text(px + sw_ / 2.0, py + 24, hh, 12.5, "#FFFFFF", 700, anchor="middle"))
        elif st == "ocupado":
            b.append(rect(px, py, sw_, 38, 10, fill="#F1F4F8"))
            b.append(text(px + sw_ / 2.0, py + 24, hh, 12.5, "#B8C3D1", 600, anchor="middle"))
        else:
            b.append(rect(px, py, sw_, 38, 10, fill="#FCFDFE", stroke=C["border"]))
            b.append(text(px + sw_ / 2.0, py + 24, hh, 12.5, C["text"], 600, anchor="middle"))

    # observacoes
    b.append(text(x + 24, y + 626, "Observações", 11.5, C["sub"], 600, ls=0.2))
    b.append(rect(x + 24, y + 636, w - 48, 56, 10, fill="#FCFDFE", stroke=C["border"]))
    b.append(text(x + 40, y + 660, "Cliente pediu tom acobreado e já tem histórico de química no cabelo.", 12, C["sub"], 400))
    # botoes
    b.append(rect(x + 24, y + 708, 140, 44, 11, fill="#FFFFFF", stroke=C["border"]))
    b.append(text(x + 94, y + 735, "Cancelar", 13, C["sub"], 600, anchor="middle"))
    b.append(rect(x + w - 244, y + 708, 220, 44, 11, fill=C["primary"]))
    b.append(icon("check", x + w - 224, y + 719, 18, "#FFFFFF"))
    b.append(text(x + w - 194, y + 735, "Confirmar agendamento", 13, "#FFFFFF", 700))

    # ---------------- resumo (coluna direita)
    x2, w2 = 1016, 400
    b.append(card(x2, y, w2, 552, 16))
    b.append(text(x2 + 24, y + 36, "Resumo do agendamento", 15, C["text"], 700))
    b.append(line(x2 + 24, y + 56, x2 + w2 - 24, y + 56, C["border2"]))
    items = [("Cliente", "Marina Alves Costa"), ("Telefone", "(11) 98812-4477"),
             ("Serviço", "Coloração"), ("Profissional", "Juliana Reis"),
             ("Data", "Quarta, 12 de junho"), ("Horário", "16:00 — 17:30"),
             ("Duração", "90 minutos")]
    iy = y + 88
    for k, v in items:
        b.append(text(x2 + 24, iy, k, 11.5, C["muted"], 500))
        b.append(text(x2 + w2 - 24, iy, v, 12.5, C["text"], 600, anchor="end"))
        iy += 32
    b.append(line(x2 + 24, iy - 6, x2 + w2 - 24, iy - 6, C["border2"]))
    b.append(text(x2 + 24, iy + 26, "Valor total", 13, C["sub"], 600))
    b.append(text(x2 + w2 - 24, iy + 28, "R$ 210,00", 20, C["text"], 700, anchor="end"))
    b.append(rect(x2 + 24, iy + 48, w2 - 48, 62, 12, fill="#F8FAFD", stroke=C["border2"]))
    b.append(toggle(x2 + 40, iy + 68, True))
    b.append(text(x2 + 96, iy + 74, "Enviar confirmação", 12.5, C["text"], 600))
    b.append(text(x2 + 96, iy + 92, "Mensagem automática por WhatsApp", 10.5, C["muted"], 400))
    b.append(text(x2 + 24, iy + 138, "Sinal de 30%: R$ 63,00 · Pagamento na finalização", 11, C["muted"], 400))

    # sugestao inteligente
    y4, h4 = 676, 184
    b.append(card(x2, y4, w2, h4, 16, fill="#F7FAFF", stroke="#D9E6FF"))
    b.append(circle(x2 + 42, y4 + 40, 17, fill=C["primary_l"]))
    b.append(icon("sparkle", x2 + 33, y4 + 31, 18, C["primary"]))
    b.append(text(x2 + 70, y4 + 38, "Sugestão inteligente", 13.5, C["primary"], 700))
    b.append(text(x2 + 24, y4 + 78, "Este cliente costuma remarcar. Sugerimos", 12, C["sub"], 400))
    b.append(text(x2 + 24, y4 + 96, "enviar o lembrete 24h antes, às 16:00.", 12, C["sub"], 400))
    b.append(rect(x2 + 24, y4 + 118, w2 - 48, 44, 11, fill=C["card"], stroke=C["border"]))
    b.append(icon("bell", x2 + 40, y4 + 131, 18, C["primary"]))
    b.append(text(x2 + 68, y4 + 146, "Programar lembrete automático", 12.5, C["text"], 600))
    return b


# =============================================================== 6. CLIENTES
def screen_clientes():
    b = [K.sidebar("Clientes"), K.topbar("Clientes", "284 clientes cadastrados · 12 novos este mês")]
    y = CY
    b.append(rect(CX, y, 360, 36, 10, fill="#F5F7FB", stroke=C["border"]))
    b.append(icon("search", CX + 12, y + 9, 18, C["muted"]))
    b.append(text(CX + 40, y + 23, "Buscar por nome, telefone ou e-mail...", 12.5, C["muted"], 400))
    tb, _ = K.toolbar_button(CX + 372, y, "Todos os clientes", "filter", w=176)
    b.append(tb)
    tb, _ = K.toolbar_button(CX + 558, y, "Aniversariantes", "calendar", w=166)
    b.append(tb)
    tb, _ = K.toolbar_button(CX + CW - 172, y, "Novo cliente", "plus", w=172, primary=True)
    b.append(tb)

    tx, ty, tw2, th = CX, 156, 736, 704
    b.append(card(tx, ty, tw2, th, 16))
    b.append(text(tx + 24, ty + 36, "Lista de clientes", 15, C["text"], 700))
    b.append(text(tx + 24, ty + 56, "Ordenado por último atendimento", 11.5, C["muted"], 400))
    cols = [("CLIENTE", 230, "left"), ("CONTATO", 150, "left"), ("ÚLTIMO ATEND.", 110, "left"),
            ("TOTAL GASTO", 100, "right"), ("STATUS", 114, "left")]
    hy = ty + 78
    b.append(table_head(tx + 16, hy, tw2 - 32, cols))
    rows = [
        ("Marina Alves Costa", "marina@email.com", "(11) 98812-4477", "12/06/2024", "R$ 2.480", "VIP", C["purple"], C["purple_l"]),
        ("João Pedro Alves", "joao.pedro@email.com", "(11) 97744-1122", "12/06/2024", "R$ 980", "Ativo", C["green"], C["green_l"]),
        ("Ana Paula Souza", "ana.souza@email.com", "(11) 96633-8890", "10/06/2024", "R$ 1.260", "Ativo", C["green"], C["green_l"]),
        ("Rafael Lima Prado", "rafael.lima@email.com", "(11) 95522-3341", "08/06/2024", "R$ 640", "Ativo", C["green"], C["green_l"]),
        ("Bianca Rocha", "bianca.rocha@email.com", "(11) 94411-7766", "04/06/2024", "R$ 430", "Inativo", C["amber"], C["amber_l"]),
        ("Carlos Eduardo", "carlos.edu@email.com", "(11) 93300-5512", "22/05/2024", "R$ 315", "Inativo", C["amber"], C["amber_l"]),
        ("Juliana Reis Melo", "juliana.reis@email.com", "(11) 92288-9901", "18/05/2024", "R$ 1.890", "VIP", C["purple"], C["purple_l"]),
    ]
    ry = hy + 46
    rh = 76
    for i, (nm, mail, tel, ult, tot, st, fg, bg) in enumerate(rows):
        b.append(K.avatar(tx + 32, ry + 20, nm, C["primary"], 18, 12, "#F1F4F8"))
        b.append(text(tx + 78, ry + 34, nm, 13, C["text"], 600))
        b.append(text(tx + 78, ry + 52, mail, 11, C["muted"], 400))
        b.append(text(tx + 266, ry + 43, tel, 12.5, C["sub"], 500))
        b.append(text(tx + 416, ry + 43, ult, 12.5, C["sub"], 500))
        b.append(text(tx + 618, ry + 43, tot, 13, C["text"], 700, anchor="end"))
        cs, _ = K.chip(tx + 626, ry + 32, st, fg, bg)
        b.append(cs)
        if i < len(rows) - 1:
            b.append(line(tx + 32, ry + rh - 6, tx + tw2 - 32, ry + rh - 6, C["border2"]))
        ry += rh
    b.append(text(tx + 36, ty + th - 30, "Mostrando 7 de 284 clientes", 12, C["muted"], 500))

    # ficha do cliente
    x2, w2 = 1016, 400
    b.append(card(x2, ty, w2, 704, 16))
    b.append(text(x2 + 24, ty + 36, "Ficha do cliente", 15, C["text"], 700))
    b.append(icon("x", x2 + w2 - 44, ty + 26, 18, C["muted"]))
    b.append(line(x2 + 24, ty + 56, x2 + w2 - 24, ty + 56, C["border2"]))
    b.append(circle(x2 + w2 / 2.0, ty + 118, 34, fill=C["purple_l"]))
    b.append(text(x2 + w2 / 2.0, ty + 128, "MA", 22, C["purple"], 700, anchor="middle"))
    b.append(text(x2 + w2 / 2.0, ty + 180, "Marina Alves Costa", 16, C["text"], 700, anchor="middle"))
    _cwid = len("Cliente VIP") * 6.3 + 30
    cs, cw_ = K.chip(x2 + w2 / 2.0 - _cwid / 2.0, ty + 194, "Cliente VIP", C["purple"], C["purple_l"])
    b.append(cs)
    b.append(text(x2 + w2 / 2.0, ty + 244, "(11) 98812-4477", 12.5, C["sub"], 500, anchor="middle"))
    b.append(text(x2 + w2 / 2.0, ty + 264, "marina@email.com", 12.5, C["sub"], 500, anchor="middle"))
    # mini estatisticas
    stats = [("14", "Atendimentos"), ("R$ 2.480", "Total gasto"), ("R$ 177", "Ticket médio")]
    sw3 = (w2 - 48 - 16) / 3.0
    for i, (v, l) in enumerate(stats):
        px = x2 + 24 + i * (sw3 + 8)
        b.append(rect(px, ty + 286, sw3, 66, 11, fill="#F8FAFD", stroke=C["border2"]))
        b.append(text(px + sw3 / 2.0, ty + 314, v, 15, C["text"], 700, anchor="middle"))
        b.append(text(px + sw3 / 2.0, ty + 334, l, 10, C["muted"], 500, anchor="middle"))
    b.append(text(x2 + 24, ty + 384, "Histórico de atendimentos", 13, C["text"], 700))
    hist = [("12/06/2024", "Coloração", "R$ 210,00", C["purple"]),
            ("22/05/2024", "Corte + Escova", "R$ 145,00", C["primary"]),
            ("30/04/2024", "Hidratação", "R$ 120,00", C["teal"]),
            ("15/04/2024", "Coloração", "R$ 210,00", C["purple"])]
    hy2 = ty + 400
    for dt, svc, val, col in hist:
        b.append(rect(x2 + 24, hy2, 4, 40, 2, fill=col))
        b.append(text(x2 + 40, hy2 + 17, svc, 12.5, C["text"], 600))
        b.append(text(x2 + 40, hy2 + 33, dt, 10.5, C["muted"], 400))
        b.append(text(x2 + w2 - 24, hy2 + 24, val, 12.5, C["sub"], 600, anchor="end"))
        hy2 += 52
    b.append(rect(x2 + 24, ty + 626, (w2 - 56) / 2.0, 44, 11, fill=C["primary"]))
    b.append(text(x2 + 24 + (w2 - 56) / 4.0, ty + 653, "Agendar", 13, "#FFFFFF", 700, anchor="middle"))
    b.append(rect(x2 + 32 + (w2 - 56) / 2.0, ty + 626, (w2 - 56) / 2.0, 44, 11, fill="#FFFFFF", stroke=C["border"]))
    b.append(text(x2 + 32 + (w2 - 56) * 0.75, ty + 653, "Editar dados", 13, C["sub"], 600, anchor="middle"))
    return b


# =============================================================== 7. FINANCEIRO
def screen_financeiro():
    b = [K.sidebar("Financeiro"), K.topbar("Financeiro", "Junho de 2024 · Fechamento em 30/06")]
    kw = (CW - 3 * 16) / 4.0
    kpis = [
        ("money", "Receita do mês", "R$ 18.420", "+18% vs. maio", "up", C["green"]),
        ("chart", "Despesas", "R$ 6.180", "+4% vs. maio", "down", C["red"]),
        ("money", "Lucro líquido", "R$ 12.240", "66% de margem", "up", C["primary"]),
        ("clock", "Ticket médio", "R$ 132", "+R$ 9 no mês", "up", C["purple"]),
    ]
    for i, (ic, lab, val, d, kind, acc) in enumerate(kpis):
        b.append(K.kpi(CX + i * (kw + 16), CY, kw, lab, val, d, kind, ic, acc))

    # receitas x despesas
    x, y, w, h = CX, 224, 736, 376
    b.append(card(x, y, w, h, 16))
    b.append(text(x + 24, y + 36, "Receitas x Despesas", 15, C["text"], 700))
    b.append(text(x + 24, y + 56, "Últimos 6 meses", 11.5, C["muted"], 400))
    b.append(K.legend(x + w - 250, y + 44, [("Receitas", C["primary"], None), ("Despesas", "#BFD3F8", None)]))
    months = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun"]
    rec = [11800, 13200, 14100, 15600, 16200, 18420]
    desp = [5200, 5600, 6100, 5900, 5980, 6180]
    maxv = max(rec)
    gx, gy, gw, gh = x + 40, y + 90, w - 80, h - 150
    for i in range(5):
        yy = gy + gh - i * (gh / 4.0)
        b.append(line(gx, yy, gx + gw, yy, C["border2"]))
        b.append(text(gx - 12, yy + 4, "R$ %d mil" % (i * 5), 10, C["muted"], 500, anchor="end"))
    step = gw / 6.0
    bw = 26
    for i in range(6):
        cx = gx + step * i + step / 2.0
        r_h = gh * (rec[i] / float(maxv))
        d_h = gh * (desp[i] / float(maxv))
        b.append(rect(cx - bw - 3, gy + gh - r_h, bw, r_h, 7, fill=C["primary"] if i == 5 else "#9DBBF7"))
        b.append(rect(cx + 3, gy + gh - d_h, bw, d_h, 7, fill="#DDE7F7"))
        b.append(text(cx, gy + gh + 20, months[i], 11.5, C["muted"], 600, anchor="middle"))
    b.append(rect(x + w - 190, y + 90, 170, 76, 12, fill="#F8FAFD", stroke=C["border2"]))
    b.append(text(x + w - 174, y + 114, "Saldo do mês", 11, C["muted"], 500))
    b.append(text(x + w - 174, y + 144, "R$ 12.240", 19, C["green"], 700))

    # ultimos lancamentos
    y2, h2 = 620, 240
    b.append(card(x, y2, w, h2, 16))
    b.append(text(x + 24, y2 + 34, "Últimos lançamentos", 15, C["text"], 700))
    b.append(text(x + w - 24, y2 + 34, "Ver todos →", 12, C["primary"], 600, anchor="end"))
    cols = [("DESCRIÇÃO", 380, "left"), ("CATEGORIA", 160, "left"), ("DATA", 120, "left"), ("VALOR", 130, "right")]
    b.append(table_head(x + 16, y2 + 52, w - 32, cols, h=40))
    lanc = [("Coloração — Marina Alves", "Serviço", "12/06", "+ R$ 210,00", C["green"]),
            ("Compra de produtos", "Insumos", "11/06", "- R$ 380,00", C["red"]),
            ("Corte + Barba — João Pedro", "Serviço", "12/06", "+ R$ 75,00", C["green"]),
            ("Conta de energia", "Fixa", "10/06", "- R$ 420,00", C["red"])]
    ly = y2 + 98
    for desc, cat, dt, val, col in lanc:
        b.append(circle(x + 30, ly + 12, 5, fill=col))
        b.append(text(x + 48, ly + 17, desc, 12.5, C["text"], 600))
        b.append(text(x + 420, ly + 17, cat, 12, C["sub"], 500))
        b.append(text(x + 580, ly + 17, dt, 12, C["sub"], 500))
        b.append(text(x + w - 32, ly + 17, val, 12.5, col, 700, anchor="end"))
        ly += 34
        if desc != lanc[-1][0]:
            b.append(line(x + 32, ly - 8, x + w - 32, ly - 8, C["border2"]))

    # formas de pagamento
    x2, w2 = 1016, 400
    b.append(card(x2, 224, w2, 300, 16))
    b.append(text(x2 + 24, 260, "Formas de pagamento", 15, C["text"], 700))
    b.append(text(x2 + 24, 280, "Distribuição do mês", 11.5, C["muted"], 400))
    b.append(K.donut(x2 + 112, 380, 62, 22,
                     [(46, C["primary"]), (28, C["purple"]), (16, C["teal"]), (10, C["amber"])],
                     "R$ 18,4", "mil no mês"))
    itens = [("Pix", C["primary"], "46%"), ("Cartão de crédito", C["purple"], "28%"),
             ("Dinheiro", C["teal"], "16%"), ("Cartão de débito", C["amber"], "10%")]
    ly = 316
    for lab, col, pct in itens:
        b.append(circle(x2 + 216, ly + 2, 5, fill=col))
        b.append(text(x2 + 230, ly + 6, lab, 12, C["sub"], 500))
        b.append(text(x2 + w2 - 24, ly + 6, pct, 12, C["text"], 700, anchor="end"))
        ly += 30

    # metas
    y3, h3 = 540, 320
    b.append(card(x2, y3, w2, h3, 16))
    b.append(text(x2 + 24, y3 + 36, "Metas do mês", 15, C["text"], 700))
    b.append(text(x2 + 24, y3 + 56, "Acompanhamento automático", 11.5, C["muted"], 400))
    metas = [("Receita", "R$ 18.420 de R$ 22.000", 0.84, C["primary"]),
             ("Novos clientes", "12 de 20", 0.60, C["green"]),
             ("Ocupação da agenda", "82% de 90%", 0.91, C["purple"]),
             ("Ticket médio", "R$ 132 de R$ 150", 0.88, C["teal"])]
    my = y3 + 92
    for lab, sub, pct, col in metas:
        b.append(text(x2 + 24, my, lab, 12.5, C["text"], 600))
        b.append(text(x2 + w2 - 24, my, "%d%%" % round(pct * 100), 12.5, col, 700, anchor="end"))
        b.append(K.progress(x2 + 24, my + 10, w2 - 48, 8, pct, col))
        b.append(text(x2 + 24, my + 34, sub, 10.5, C["muted"], 400))
        my += 58
    return b


# =============================================================== 8. RELATORIOS
def screen_relatorios():
    b = [K.sidebar("Relatórios"), K.topbar("Relatórios", "Análises de desempenho do estúdio", "Exportar relatório")]
    y = CY
    b.append(rect(CX, y, 260, 36, 10, fill="#F1F4F8"))
    for i, lab in enumerate(["7 dias", "30 dias", "12 meses"]):
        seg = 84
        if i == 1:
            b.append(rect(CX + 4 + i * seg, y + 4, seg, 28, 8, fill=C["card"]))
            b.append(text(CX + 4 + i * seg + seg / 2.0, y + 23, lab, 12, C["text"], 700, anchor="middle"))
        else:
            b.append(text(CX + 4 + i * seg + seg / 2.0, y + 23, lab, 12, C["sub"], 500, anchor="middle"))
    tb, _ = K.toolbar_button(CX + 272, y, "Serviços: todos", "filter", w=160)
    b.append(tb)
    tb, _ = K.toolbar_button(CX + 442, y, "Profissionais: todos", "users", w=196)
    b.append(tb)
    tb, _ = K.toolbar_button(CX + CW - 176, y, "Exportar PDF", "download", w=176)
    b.append(tb)

    # grafico de area
    x, y1, w, h = CX, 156, 736, 380
    b.append(card(x, y1, w, h, 16))
    b.append(text(x + 24, y1 + 36, "Atendimentos por dia", 15, C["text"], 700))
    b.append(text(x + 24, y1 + 56, "Últimos 30 dias · média de 14 por dia", 11.5, C["muted"], 400))
    b.append(K.legend(x + w - 300, y1 + 44, [("Atendimentos", C["primary"], None), ("Novos clientes", C["green"], None)]))
    gx, gy, gw, gh = x + 56, y1 + 96, w - 96, h - 170
    for i in range(5):
        yy = gy + gh - i * (gh / 4.0)
        b.append(line(gx, yy, gx + gw, yy, C["border2"]))
        b.append(text(gx - 14, yy + 4, str(i * 5), 10, C["muted"], 500, anchor="end"))
    vals = [8, 11, 9, 14, 12, 16, 13, 18, 15, 19, 17, 21, 16, 14]
    vals2 = [2, 3, 1, 4, 2, 5, 3, 6, 4, 5, 3, 7, 4, 3]
    n = len(vals)
    mx = 24.0
    step = gw / (n - 1)
    pts = [(gx + i * step, gy + gh - gh * (vals[i] / mx)) for i in range(n)]
    pts2 = [(gx + i * step, gy + gh - gh * (vals2[i] / mx)) for i in range(n)]
    area = "M%s,%s " % (round(pts[0][0], 1), round(gy + gh, 1)) + " ".join(
        "L%s,%s" % (round(px, 1), round(py, 1)) for px, py in pts) + " L%s,%s Z" % (
        round(pts[-1][0], 1), round(gy + gh, 1))
    b.append(path(area, fill="url(#areaFill)"))
    b.append(pline(pts, C["primary"], 2.4))
    b.append(pline(pts2, C["green"], 2.0))
    for px, py in pts[::3]:
        b.append(circle(px, py, 3.6, fill="#FFFFFF", stroke=C["primary"], sw=2))
    for i in range(0, n, 2):
        b.append(text(gx + i * step, gy + gh + 22, "%d/06" % (i + 1), 10, C["muted"], 500, anchor="middle"))
    b.append(circle(gx + 12 * step, gy + gh - gh * (vals[12] / mx), 6, fill=C["primary"], stroke="#FFFFFF", sw=2.5))
    b.append(rect(gx + 12 * step - 62, gy + gh - gh * (vals[12] / mx) - 58, 124, 44, 10,
                  fill="#FFFFFF", stroke=C["border"]))
    b.append(text(gx + 12 * step, gy + gh - gh * (vals[12] / mx) - 38, "16 atendimentos", 11, C["primary"], 700, anchor="middle"))
    b.append(text(gx + 12 * step, gy + gh - gh * (vals[12] / mx) - 23, "13/06 · 4 novos", 9.5, C["muted"], 500, anchor="middle"))

    # top servicos
    y2, h2 = 560, 300
    b.append(card(x, y2, w, h2, 16))
    b.append(text(x + 24, y2 + 36, "Serviços mais procurados", 15, C["text"], 700))
    b.append(text(x + 24, y2 + 56, "Quantidade de atendimentos no período", 11.5, C["muted"], 400))
    data = [("Coloração", 48), ("Corte masculino", 42), ("Escova", 34), ("Corte + Barba", 29), ("Hidratação", 22)]
    b.append(K.hbar_chart(x + 24, y2 + 84, w - 48, 180, data, 48, C["primary"], 132,
                          lambda v: "%d at." % v))

    x2, w2 = 1016, 400
    b.append(card(x2, 156, w2, 380, 16))
    b.append(text(x2 + 24, 192, "Mix de serviços", 15, C["text"], 700))
    b.append(text(x2 + 24, 212, "Participação na receita", 11.5, C["muted"], 400))
    b.append(K.donut(x2 + w2 / 2.0, 320, 78, 26,
                     [(34, C["primary"]), (26, C["purple"]), (18, C["teal"]), (13, C["amber"]), (9, C["pink"])],
                     "R$ 18,4", "mil no mês"))
    leg = [("Coloração", C["primary"], "34%"), ("Corte masculino", C["purple"], "26%"),
           ("Escova", C["teal"], "18%"), ("Barba", C["amber"], "13%"), ("Outros", C["pink"], "9%")]
    ly = 424
    for lab, col, pct in leg:
        b.append(circle(x2 + 30, ly + 2, 5, fill=col))
        b.append(text(x2 + 44, ly + 6, lab, 12, C["sub"], 500))
        b.append(text(x2 + w2 - 24, ly + 6, pct, 12, C["text"], 700, anchor="end"))
        ly += 24

    y3, h3 = 560, 300
    b.append(card(x2, y3, w2, h3, 16))
    b.append(text(x2 + 24, y3 + 36, "Desempenho da equipe", 15, C["text"], 700))
    b.append(text(x2 + 24, y3 + 56, "Atendimentos e ocupação", 11.5, C["muted"], 400))
    team = [("Juliana Reis", "Cabeleireira", 68, 0.94, C["purple"], C["purple_l"]),
            ("Carlos Mendes", "Barbeiro", 54, 0.88, C["primary"], C["primary_l"]),
            ("Bianca Rocha", "Esteticista", 41, 0.71, C["teal"], C["teal_l"]),
            ("Diego Matos", "Barbeiro", 36, 0.64, C["amber"], C["amber_l"])]
    ty2 = y3 + 78
    for nm, role, qtd, pct, fg, bg in team:
        b.append(K.avatar(x2 + 24, ty2, nm, fg, 18, 12, bg))
        b.append(text(x2 + 68, ty2 + 14, nm, 12.5, C["text"], 600))
        b.append(text(x2 + 68, ty2 + 31, role, 10.5, C["muted"], 400))
        b.append(text(x2 + w2 - 24, ty2 + 14, "%d atend." % qtd, 12, C["text"], 700, anchor="end"))
        b.append(text(x2 + w2 - 24, ty2 + 31, "%d%% ocupação" % round(pct * 100), 10.5, fg, 600, anchor="end"))
        b.append(K.progress(x2 + 24, ty2 + 42, w2 - 48, 6, pct, fg))
        ty2 += 52
    return b


# =============================================================== 9. CONFIGURACOES
def screen_config():
    b = [K.sidebar("Configurações"), K.topbar("Configurações", "Preferências do sistema e integrações")]
    x, w = CX, 736
    # dados da empresa
    y, h = CY, 320
    b.append(card(x, y, w, h, 16))
    b.append(text(x + 24, y + 36, "Dados da empresa", 15, C["text"], 700))
    b.append(text(x + 24, y + 56, "Aparecem nos comprovantes e mensagens automáticas", 11.5, C["muted"], 400))
    b.append(line(x + 24, y + 74, x + w - 24, y + 74, C["border2"]))
    b.append(field(x + 24, y + 104, (w - 60) / 2.0, "Nome do estabelecimento", "Estúdio Bella"))
    b.append(field(x + 24 + (w - 60) / 2.0 + 12, y + 104, (w - 60) / 2.0, "CNPJ / CPF", "12.345.678/0001-90"))
    b.append(field(x + 24, y + 186, (w - 60) / 2.0, "Telefone / WhatsApp", "(11) 3555-7788"))
    b.append(field(x + 24 + (w - 60) / 2.0 + 12, y + 186, (w - 60) / 2.0, "Endereço", "Rua das Flores, 210 — São Paulo"))
    b.append(text(x + 24, y + 268, "Fuso horário", 11.5, C["sub"], 600, ls=0.2))
    b.append(rect(x + 24, y + 278, 250, 34, 10, fill="#FCFDFE", stroke=C["border"]))
    b.append(text(x + 40, y + 300, "(GMT-3) America/Sao_Paulo", 12, C["text"], 500))
    b.append(icon("chevron-down", x + 242, y + 286, 18, C["muted"]))

    # dados locais
    y2, h2 = 420, 440
    b.append(card(x, y2, w, h2, 16))
    b.append(text(x + 24, y2 + 36, "Dados locais (SQLite)", 15, C["text"], 700))
    b.append(text(x + 24, y2 + 56, "Banco de dados no seu computador, com backup automático", 11.5, C["muted"], 400))
    b.append(line(x + 24, y2 + 74, x + w - 24, y2 + 74, C["border2"]))
    b.append(rect(x + 24, y2 + 92, w - 48, 74, 12, fill="#F8FAFD", stroke=C["border2"]))
    b.append(icon("cloud", x + 44, y2 + 110, 20, C["primary"]))
    b.append(text(x + 78, y2 + 120, "C:\\AgendaPro\\dados\\agenda.db", 12.5, C["text"], 600))
    b.append(text(x + 78, y2 + 140, "Tamanho: 14,2 MB · Última gravação hoje às 12:41", 11, C["muted"], 400))
    b.append(rect(x + 24, y2 + 184, w - 48, 60, 12, fill="#FCFDFE", stroke=C["border"]))
    b.append(text(x + 44, y2 + 210, "Backup automático diário", 12.5, C["text"], 600))
    b.append(text(x + 44, y2 + 228, "Cópias mantidas por 30 dias na pasta de backups", 10.5, C["muted"], 400))
    b.append(toggle(x + w - 68, y2 + 202, True))
    b.append(rect(x + 24, y2 + 260, w - 48, 60, 12, fill="#FCFDFE", stroke=C["border"]))
    b.append(text(x + 44, y2 + 286, "Sincronização em nuvem", 12.5, C["text"], 600))
    b.append(text(x + 44, y2 + 304, "Envia os dados quando houver internet disponível", 10.5, C["muted"], 400))
    b.append(toggle(x + w - 68, y2 + 278, True))
    tb, _ = K.toolbar_button(x + 24, y2 + 340, "Exportar backup (.db)", "download", w=208)
    b.append(tb)
    tb, _ = K.toolbar_button(x + 244, y2 + 340, "Importar backup", "cloud", w=176)
    b.append(tb)
    tb, _ = K.toolbar_button(x + 432, y2 + 340, "Limpar histórico", "x", w=176)
    b.append(tb)
    b.append(text(x + 24, y2 + 412, "Os dados nunca saem do seu computador sem a sua autorização.", 11, C["muted"], 400))

    # integracoes
    x2, w2 = 1016, 400
    b.append(card(x2, CY, w2, 440, 16))
    b.append(text(x2 + 24, CY + 36, "Integrações e internet", 15, C["text"], 700))
    b.append(text(x2 + 24, CY + 56, "Conexões opcionais", 11.5, C["muted"], 400))
    b.append(line(x2 + 24, CY + 74, x2 + w2 - 24, CY + 74, C["border2"]))
    integ = [("calendar", C["primary"], C["primary_l"], "Google Agenda", "Sincronização em 2 vias", "Conectado", C["green"], C["green_l"]),
             ("chat", C["green"], C["green_l"], "WhatsApp Business", "Lembretes automáticos", "Conectado", C["green"], C["green_l"]),
             ("cloud", C["purple"], C["purple_l"], "Backup em nuvem", "Google Drive · 14,2 MB", "Ativo", C["green"], C["green_l"]),
             ("money", C["amber"], C["amber_l"], "Pagamentos Pix", "Chave: 12.345.678/0001-90", "Pendente", C["amber"], C["amber_l"])]
    iy = CY + 96
    for ic, fg, bg, name, sub, st, sfg, sbg in integ:
        b.append(rect(x2 + 24, iy, w2 - 48, 76, 12, fill="#FCFDFE", stroke=C["border"]))
        b.append(rect(x2 + 38, iy + 18, 40, 40, 11, fill=bg))
        b.append(icon(ic, x2 + 49, iy + 29, 18, fg))
        b.append(text(x2 + 90, iy + 32, name, 12.5, C["text"], 600))
        b.append(text(x2 + 90, iy + 50, sub, 10.5, C["muted"], 400))
        cs, cw_ = K.chip(x2 + w2 - 100, iy + 27, st, sfg, sbg)
        b.append(cs)
        iy += 86

    # aparencia e preferencias
    y3, h3 = 540, 320
    b.append(card(x2, y3, w2, h3, 16))
    b.append(text(x2 + 24, y3 + 36, "Aparência e preferências", 15, C["text"], 700))
    b.append(text(x2 + 24, y3 + 56, "Tema claro, pensado para ambientes iluminados", 11.5, C["muted"], 400))
    b.append(line(x2 + 24, y3 + 74, x2 + w2 - 24, y3 + 74, C["border2"]))
    b.append(text(x2 + 24, y3 + 104, "Paleta de destaque", 11.5, C["sub"], 600, ls=0.2))
    cols = [("Azul", C["primary"], True), ("Verde", C["green"], False), ("Roxo", C["purple"], False), ("Teal", C["teal"], False)]
    for i, (lab, col, on) in enumerate(cols):
        px = x2 + 24 + i * 90
        b.append(rect(px, y3 + 116, 80, 56, 11, fill=col + "1A" if False else "#F8FAFD",
                      stroke=col if on else C["border"], sw=2 if on else 1))
        b.append(circle(px + 22, y3 + 144, 11, fill=col))
        b.append(text(px + 42, y3 + 149, lab, 12, C["text"] if on else C["sub"], 600 if on else 500))
    b.append(text(x2 + 24, y3 + 198, "Preferências rápidas", 11.5, C["sub"], 600, ls=0.2))
    prefs = [("Iniciar no dashboard ao abrir", True), ("Confirmar exclusão de agendamentos", True),
             ("Mostrar valores no resumo do dia", False)]
    py = y3 + 212
    for lab, on in prefs:
        b.append(toggle(x2 + 24, py, on))
        b.append(text(x2 + 84, py + 16, lab, 12.5, C["sub"], 500))
        py += 34
    return b


# =============================================================== preview html
def build_preview():
    cards = []
    for i, (name, title) in enumerate(SCREENS, 1):
        cards.append(
            '<article class="card">'
            '<header><span class="num">%02d</span><h2>%s</h2>'
            '<a href="svg/%s.svg" target="_blank">abrir SVG</a></header>'
            '<div class="shot"><img src="svg/%s.svg" alt="%s" loading="lazy"></div>'
            '</article>' % (i, title, name, name, title))
    html = """<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AgendaPro · Telas para aprovação</title>
<style>
  :root{--bg:#F6F8FB;--card:#fff;--border:#E3E8EF;--text:#16202C;--sub:#5A6B7D;--muted:#94A2B3;--primary:#2563EB}
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--text);
       font-family:"Segoe UI",Inter,system-ui,-apple-system,Roboto,Arial,sans-serif}
  header.top{padding:40px 48px 8px}
  header.top h1{margin:0 0 6px;font-size:30px;letter-spacing:-.6px}
  header.top p{margin:0;color:var(--sub);font-size:14px}
  .badge{display:inline-block;margin-top:14px;background:#EAF1FF;color:var(--primary);
         font-weight:700;font-size:12px;padding:6px 14px;border-radius:999px}
  main{padding:24px 48px 64px;display:flex;flex-direction:column;gap:28px}
  .card{background:var(--card);border:1px solid var(--border);border-radius:18px;overflow:hidden;
        box-shadow:0 2px 10px rgba(15,27,45,.06)}
  .card header{display:flex;align-items:center;gap:12px;padding:16px 22px;border-bottom:1px solid var(--border)}
  .card header h2{margin:0;font-size:16px}
  .card header a{margin-left:auto;color:var(--primary);text-decoration:none;font-size:13px;font-weight:600}
  .num{width:30px;height:30px;border-radius:9px;background:#EAF1FF;color:var(--primary);
       display:grid;place-items:center;font-size:12.5px;font-weight:700}
  .shot{background:#EEF2F8;padding:18px}
  .shot img{display:block;width:100%;height:auto;border-radius:10px;background:#fff;
            box-shadow:0 6px 18px rgba(15,27,45,.10)}
</style></head><body>
<header class="top">
  <h1>AgendaPro · Agenda inteligente para profissionais</h1>
  <p>Mockups das primeiras telas para aprovação — tema claro (sem cores escuras), interface 100% em português.</p>
  <span class="badge">9 telas · 1440 × 900 · SVG vetorial</span>
</header>
<main>
<!--CARDS-->
</main></body></html>"""
    html = html.replace("<!--CARDS-->", "\n".join(cards))
    with open(os.path.join(os.path.dirname(OUT), "preview.html"), "w", encoding="utf-8") as f:
        f.write(html)
    print("gerado: preview.html")


if __name__ == "__main__":
    save("01-login", "Tela de login", screen_login())
    save("02-dashboard", "Dashboard do dia", screen_dashboard())
    save("03-agenda-semanal", "Agenda semanal", screen_agenda())
    save("04-agendamentos", "Lista de agendamentos", screen_agendamentos())
    save("05-novo-agendamento", "Novo agendamento", screen_novo())
    save("06-clientes", "Clientes", screen_clientes())
    save("07-financeiro", "Financeiro", screen_financeiro())
    save("08-relatorios", "Relatórios", screen_relatorios())
    save("09-configuracoes", "Configurações e integrações", screen_config())
    build_preview()
    print("\nTotal de telas:", len(SCREENS))
