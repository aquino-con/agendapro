# -*- coding: utf-8 -*-
"""Regras de negócio da agenda: conflitos, horários livres, status e resumos.

Toda a inteligência de encaixe vive aqui, isolada da interface gráfica,
o que permite testar as regras sem abrir janela.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

from app.db.connection import Banco, banco as banco_padrao
from app.domain.models import FMT_DT, Agendamento, dt_iso, para_dt

# ---------------------------------------------------------------- status
TRANSICOES = {
    "agendado": {"confirmado", "em_atendimento", "concluido", "cancelado", "faltou"},
    "confirmado": {"em_atendimento", "concluido", "cancelado", "faltou", "agendado"},
    "em_atendimento": {"concluido", "cancelado"},
    "concluido": {"agendado"},
    "cancelado": {"agendado"},
    "faltou": {"agendado"},
}

STATUS_OCUPAM_AGENDA = ("agendado", "confirmado", "em_atendimento", "concluido")


def pode_transicionar(atual: str, novo: str) -> bool:
    return novo == atual or novo in TRANSICOES.get(atual, set())


# ---------------------------------------------------------------- conflitos
def conflito(
    profissional_id: int,
    inicio: datetime,
    fim: datetime,
    ignorar_id: int | None = None,
    bd: Banco | None = None,
) -> Agendamento | None:
    """Devolve o agendamento que colide com o intervalo, se existir."""
    bd = bd or banco_padrao
    sql = """
        SELECT * FROM agendamentos
         WHERE profissional_id = ?
           AND status NOT IN ('cancelado')
           AND inicio < ? AND fim > ?
    """
    params: list[object] = [profissional_id, dt_iso(fim), dt_iso(inicio)]
    if ignorar_id:
        sql += " AND id <> ?"
        params.append(ignorar_id)
    sql += " ORDER BY inicio LIMIT 1"
    return Agendamento.de_row(bd.consultar_um(sql, params))


def conflito_bloqueio(
    profissional_id: int,
    inicio: datetime,
    fim: datetime,
    bd: Banco | None = None,
) -> bool:
    """Verifica bloqueios de agenda (folga, reunião, almoço estendido...)."""
    bd = bd or banco_padrao
    linha = bd.consultar_um(
        """
        SELECT 1 FROM bloqueios
         WHERE (profissional_id IS NULL OR profissional_id = ?)
           AND inicio < ? AND fim > ?
         LIMIT 1
        """,
        (profissional_id, dt_iso(fim), dt_iso(inicio)),
    )
    return linha is not None


def horario_do_dia(dia: date, bd: Banco | None = None):
    bd = bd or banco_padrao
    return bd.consultar_um(
        "SELECT * FROM horarios_funcionamento WHERE dia_semana = ?", (dia.weekday(),)
    )


def _hora(texto: str | None) -> time | None:
    if not texto:
        return None
    try:
        h, m = texto.split(":")[:2]
        return time(int(h), int(m))
    except (ValueError, AttributeError):
        return None


# ---------------------------------------------------------------- horários livres
def slots_livres(
    profissional_id: int,
    dia: date,
    duracao_min: int,
    passo_min: int = 15,
    ignorar_id: int | None = None,
    bd: Banco | None = None,
) -> list[datetime]:
    """Lista os horários de início possíveis para um serviço em um dia."""
    bd = bd or banco_padrao
    regra = horario_do_dia(dia, bd)
    if regra is None or not regra["ativo"]:
        return []

    abre = datetime.combine(dia, _hora(regra["abre"]) or time(8, 0))
    fecha = datetime.combine(dia, _hora(regra["fecha"]) or time(19, 0))
    int_i = _hora(regra["intervalo_i"])
    int_f = _hora(regra["intervalo_f"])

    ocupados = bd.consultar(
        """
        SELECT inicio, fim FROM agendamentos
         WHERE profissional_id = ? AND status <> 'cancelado'
           AND date(inicio) = ? AND (? IS NULL OR id <> ?)
        """,
        (profissional_id, dia.isoformat(), ignorar_id, ignorar_id),
    )
    bloq = bd.consultar(
        """
        SELECT inicio, fim FROM bloqueios
         WHERE (profissional_id IS NULL OR profissional_id = ?)
           AND date(inicio) <= ? AND date(fim) >= ?
        """,
        (profissional_id, dia.isoformat(), dia.isoformat()),
    )

    intervalos: list[tuple[datetime, datetime]] = []
    for linha in list(ocupados) + list(bloq):
        i, f = para_dt(linha["inicio"]), para_dt(linha["fim"])
        if i and f:
            intervalos.append((i, f))
    if int_i and int_f:
        intervalos.append((datetime.combine(dia, int_i), datetime.combine(dia, int_f)))

    livres: list[datetime] = []
    passo = timedelta(minutes=max(5, passo_min))
    duracao = timedelta(minutes=max(5, duracao_min))
    atual = abre
    agora = datetime.now()
    while atual + duracao <= fecha:
        if atual >= agora:
            colide = any(atual < f and (atual + duracao) > i for i, f in intervalos)
            if not colide:
                livres.append(atual)
        atual += passo
    return livres


def proximo_encaixe(
    profissional_id: int,
    a_partir_de: datetime,
    duracao_min: int,
    dias_a_frente: int = 30,
    bd: Banco | None = None,
) -> datetime | None:
    """Primeiro horário livre a partir de uma data — usado nas sugestões."""
    bd = bd or banco_padrao
    for deslocamento in range(dias_a_frente):
        dia = (a_partir_de + timedelta(days=deslocamento)).date()
        for slot in slots_livres(profissional_id, dia, duracao_min, bd=bd):
            if deslocamento > 0 or slot >= a_partir_de:
                return slot
    return None


# ---------------------------------------------------------------- resumos
def resumo_dia(dia: date, bd: Banco | None = None) -> dict[str, object]:
    """Dados do cartão 'Agenda de hoje' do dashboard."""
    bd = bd or banco_padrao
    iso = dia.isoformat()
    total = int(bd.escalar(
        "SELECT COUNT(*) FROM agendamentos WHERE date(inicio)=? AND status<>'cancelado'", (iso,)))
    concluidos = int(bd.escalar(
        "SELECT COUNT(*) FROM agendamentos WHERE date(inicio)=? AND status='concluido'", (iso,)))
    previsto = float(bd.escalar(
        "SELECT COALESCE(SUM(valor - desconto),0) FROM agendamentos "
        "WHERE date(inicio)=? AND status<>'cancelado'", (iso,)))
    minutos = int(bd.escalar(
        "SELECT COALESCE(SUM(duracao_min),0) FROM agendamentos "
        "WHERE date(inicio)=? AND status<>'cancelado'", (iso,)))
    regra = horario_do_dia(dia, bd)
    capacidade = 0
    if regra and regra["ativo"]:
        abre, fecha = _hora(regra["abre"]), _hora(regra["fecha"])
        if abre and fecha:
            capacidade = (fecha.hour * 60 + fecha.minute) - (abre.hour * 60 + abre.minute)
        ii, ff = _hora(regra["intervalo_i"]), _hora(regra["intervalo_f"])
        if ii and ff:
            capacidade -= (ff.hour * 60 + ff.minute) - (ii.hour * 60 + ii.minute)
    ocupacao = round((minutos / capacidade) * 100, 1) if capacidade else 0.0
    return {
        "total": total,
        "concluidos": concluidos,
        "previsto": round(previsto, 2),
        "minutos": minutos,
        "horas": round(minutos / 60, 1),
        "ocupacao": ocupacao,
    }


def ocupacao_semana(inicio_semana: date, bd: Banco | None = None) -> list[dict[str, object]]:
    """Ocupação por dia (segunda a sábado) para o gráfico do dashboard."""
    bd = bd or banco_padrao
    resultado = []
    for i in range(6):
        dia = inicio_semana + timedelta(days=i)
        r = resumo_dia(dia, bd)
        resultado.append({"dia": dia, "total": r["total"], "ocupacao": r["ocupacao"]})
    return resultado


def agendar(
    cliente_id: int,
    profissional_id: int,
    servico_id: int | None,
    inicio: datetime,
    duracao_min: int,
    valor: float,
    observacoes: str = "",
    ignorar_id: int | None = None,
    bd: Banco | None = None,
) -> tuple[bool, str, int | None]:
    """Cria um agendamento validando conflito de horário.

    Devolve (sucesso, mensagem, id).
    """
    bd = bd or banco_padrao
    fim = inicio + timedelta(minutes=duracao_min)
    if bd.consultar_um(
        "SELECT 1 FROM horarios_funcionamento WHERE dia_semana=? AND ativo=1", (inicio.weekday(),)
    ) is None:
        return False, "O dia selecionado não faz parte do horário de funcionamento.", None
    choque = conflito(profissional_id, inicio, fim, ignorar_id, bd)
    if choque is not None:
        return False, (
            f"Conflito com {choque.cliente_nome or 'outro agendamento'} "
            f"({para_dt(choque.inicio):%H:%M}–{para_dt(choque.fim):%H:%M})."
        ), None
    if conflito_bloqueio(profissional_id, inicio, fim, bd):
        return False, "Existe um bloqueio de agenda nesse período.", None

    with bd.transacao() as conn:
        cur = conn.execute(
            """
            INSERT INTO agendamentos
                (cliente_id, profissional_id, servico_id, inicio, fim, duracao_min,
                 valor, status, observacoes)
            VALUES (?,?,?,?,?,?,?, 'agendado', ?)
            """,
            (cliente_id, profissional_id, servico_id, dt_iso(inicio), dt_iso(fim),
             duracao_min, valor, observacoes),
        )
        novo_id = cur.lastrowid
        conn.execute(
            "INSERT INTO auditoria (entidade, entidade_id, acao, dados) VALUES ('agendamento',?,?,?)",
            (novo_id, "criar", f"{dt_iso(inicio)} | cliente {cliente_id}"),
        )
    return True, "Agendamento criado com sucesso.", novo_id


def mover(
    agendamento_id: int,
    novo_inicio: datetime,
    duracao_min: int | None = None,
    bd: Banco | None = None,
) -> tuple[bool, str]:
    """Reprograma um agendamento validando conflito (arrastar na agenda)."""
    bd = bd or banco_padrao
    atual = Agendamento.de_row(bd.consultar_um("SELECT * FROM agendamentos WHERE id=?", (agendamento_id,)))
    if atual is None:
        return False, "Agendamento não encontrado."
    duracao = duracao_min or atual.duracao_min
    fim = novo_inicio + timedelta(minutes=duracao)
    choque = conflito(atual.profissional_id, novo_inicio, fim, agendamento_id, bd)
    if choque is not None:
        return False, "Horário indisponível: já existe atendimento nesse período."
    if conflito_bloqueio(atual.profissional_id, novo_inicio, fim, bd):
        return False, "Existe um bloqueio de agenda nesse período."
    with bd.transacao() as conn:
        conn.execute(
            "UPDATE agendamentos SET inicio=?, fim=?, duracao_min=?, "
            "atualizado_em=datetime('now','localtime'), sync_status='pendente' WHERE id=?",
            (dt_iso(novo_inicio), dt_iso(fim), duracao, agendamento_id),
        )
    return True, "Agendamento reprogramado."


def alterar_status(agendamento_id: int, novo: str, bd: Banco | None = None) -> tuple[bool, str]:
    bd = bd or banco_padrao
    linha = bd.consultar_um("SELECT status FROM agendamentos WHERE id=?", (agendamento_id,))
    if linha is None:
        return False, "Agendamento não encontrado."
    atual = linha["status"]
    if not pode_transicionar(atual, novo):
        return False, f"Não é possível mudar de '{atual}' para '{novo}'."
    with bd.transacao() as conn:
        conn.execute(
            "UPDATE agendamentos SET status=?, atualizado_em=datetime('now','localtime'), "
            "sync_status='pendente' WHERE id=?",
            (novo, agendamento_id),
        )
    return True, "Status atualizado."


def sugestoes_inteligentes(bd: Banco | None = None, limite: int = 4) -> list[dict[str, str]]:
    """Alertas exibidos no dashboard, calculados a partir dos dados reais."""
    bd = bd or banco_padrao
    hoje = date.today()
    iso = hoje.isoformat()
    alertas: list[dict[str, str]] = []

    pendentes = int(bd.escalar(
        "SELECT COUNT(*) FROM agendamentos WHERE date(inicio)=? AND status='agendado'", (iso,)))
    if pendentes:
        alertas.append({
            "icone": "bell", "tom": "amber",
            "titulo": f"{pendentes} agendamento(s) sem confirmação",
            "texto": "Envie o lembrete para reduzir faltas",
        })

    confirmados = int(bd.escalar(
        "SELECT COUNT(*) FROM agendamentos WHERE date(inicio)=? AND status='confirmado'", (iso,)))
    if confirmados:
        alertas.append({
            "icone": "check", "tom": "green",
            "titulo": f"{confirmados} confirmação(ões) recebidas",
            "texto": "Clientes confirmaram presença hoje",
        })

    a_receber = float(bd.escalar(
        "SELECT COALESCE(SUM(valor - desconto),0) FROM agendamentos "
        "WHERE date(inicio)<=? AND status='concluido' AND id NOT IN "
        "(SELECT COALESCE(agendamento_id,0) FROM pagamentos WHERE status='recebido')", (iso,)))
    if a_receber > 0:
        alertas.append({
            "icone": "money", "tom": "red",
            "titulo": f"R$ {a_receber:,.2f} a receber".replace(",", "X").replace(".", ",").replace("X", "."),
            "texto": "Atendimentos concluídos sem pagamento lançado",
        })

    gaps = horarios_livres_hoje(bd)
    if gaps:
        alertas.append({
            "icone": "sparkle", "tom": "primary",
            "titulo": f"{len(gaps)} horário(s) livre(s) hoje",
            "texto": "Bom momento para encaixar clientes da lista de espera",
        })
    return alertas[:limite]


def horarios_livres_hoje(bd: Banco | None = None) -> list[datetime]:
    """Horários livres considerando toda a equipe ativa."""
    bd = bd or banco_padrao
    hoje = date.today()
    livres: list[datetime] = []
    for prof in bd.consultar("SELECT id FROM profissionais WHERE ativo=1"):
        livres.extend(slots_livres(int(prof["id"]), hoje, 30, 60, bd=bd))
    return sorted(set(livres))
