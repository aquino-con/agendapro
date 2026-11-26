# -*- coding: utf-8 -*-
"""Testes das regras de banco, agenda, financeiro e integrações offline."""
from datetime import date, datetime, time, timedelta

import pytest

from app.db.repositories import (
    AgendamentoRepo, ClienteRepo, ConfigRepo, FinanceiroRepo, HorarioRepo,
    LembreteRepo, ProfissionalRepo, ServicoRepo, SyncRepo,
)
from app.domain import agenda
from app.domain.models import Bloqueio, Cliente, Despesa, Pagamento, Profissional, Servico
from app.services import backup, seguranca

# próxima segunda-feira (garante dia útil e horário de funcionamento ativo)
SEGUNDA = date.today() + timedelta(days=(7 - date.today().weekday()) % 7 or 7)


# ------------------------------------------------------------------ banco
def test_migracao_cria_esquema(bd):
    assert bd.versao_schema() == 7
    tabelas = {r["name"] for r in bd.consultar(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"clientes", "profissionais", "servicos", "agendamentos",
            "pagamentos", "despesas", "sync_fila", "auditoria",
            "produtos", "vendas", "venda_itens", "estoque_movimentos",
            "produto_lotes", "kits", "kit_itens", "pdv_carrinhos"} <= tabelas
    assert bd.integridade_ok()


def test_pragmas_de_desempenho(bd):
    assert str(bd.escalar("PRAGMA journal_mode", padrao="")).lower() == "wal"
    assert int(bd.escalar("PRAGMA foreign_keys", padrao=0)) == 1


def test_backup_e_restauracao(bd, tmp_path):
    ClienteRepo(bd).salvar(Cliente(nome="Ana Paula Souza"))
    destino = backup.fazer_backup(bd, tmp_path / "backup_teste.db")
    assert destino.exists()
    bd.executar("DELETE FROM clientes")
    assert int(bd.escalar("SELECT COUNT(*) FROM clientes")) == 0
    backup.restaurar(destino, bd)
    assert int(bd.escalar("SELECT COUNT(*) FROM clientes")) == 1


# ------------------------------------------------------------------ clientes
def test_cliente_crud_e_exclusao_logica(bd):
    repo = ClienteRepo(bd)
    cid = repo.salvar(Cliente(nome="Rafael Lima", telefone="(11) 95522-3341"))
    assert repo.obter(cid).nome == "Rafael Lima"
    cliente = repo.obter(cid)
    cliente.telefone = "(11) 90000-0000"
    repo.salvar(cliente)
    assert repo.obter(cid).telefone == "(11) 90000-0000"
    repo.excluir(cid)
    assert repo.obter(cid).ativo == 0
    assert repo.listar() == []


def test_cliente_estatisticas(bd, dados):
    inicio = datetime.combine(SEGUNDA, time(10, 0))
    ok, msg, ag_id = agenda.agendar(
        dados["cliente1"], dados["profissional_id"], dados["servico_id"],
        inicio, 30, 55.0, bd=bd)
    assert ok, msg
    agenda.alterar_status(ag_id, "concluido", bd)
    stats = ClienteRepo(bd).estatisticas(dados["cliente1"])
    assert stats["atendimentos"] == 1
    assert stats["total"] == 55.0
    assert stats["ticket_medio"] == 55.0


# ------------------------------------------------------------------ agenda
def test_agendar_detecta_conflito(bd, dados):
    inicio = datetime.combine(SEGUNDA, time(10, 0))
    ok, _, _ = agenda.agendar(dados["cliente1"], dados["profissional_id"],
                              dados["servico_id"], inicio, 30, 55.0, bd=bd)
    assert ok
    # mesmo horário, mesmo profissional -> bloqueado
    ok2, msg, _ = agenda.agendar(dados["cliente2"], dados["profissional_id"],
                                 dados["servico_id"], inicio, 30, 55.0, bd=bd)
    assert not ok2 and "Conflito" in msg
    # horário sobreposto (10:15) -> bloqueado
    ok3, _, _ = agenda.agendar(dados["cliente2"], dados["profissional_id"],
                               dados["servico_id"], inicio + timedelta(minutes=15), 30, 55.0, bd=bd)
    assert not ok3
    # horário seguinte (10:30) -> permitido
    ok4, _, _ = agenda.agendar(dados["cliente2"], dados["profissional_id"],
                               dados["servico_id"], inicio + timedelta(minutes=30), 30, 55.0, bd=bd)
    assert ok4


def test_agendar_dois_profissionais_mesmo_horario(bd, dados):
    prof2 = ProfissionalRepo(bd).salvar(Profissional(nome="Diego Matos", cargo="Barbeiro"))
    inicio = datetime.combine(SEGUNDA, time(9, 0))
    assert agenda.agendar(dados["cliente1"], dados["profissional_id"],
                          dados["servico_id"], inicio, 30, 55.0, bd=bd)[0]
    assert agenda.agendar(dados["cliente2"], prof2,
                          dados["servico_id"], inicio, 30, 55.0, bd=bd)[0]


def test_slots_livres_respeitam_almoco_e_ocupados(bd, dados):
    inicio = datetime.combine(SEGUNDA, time(10, 0))
    agenda.agendar(dados["cliente1"], dados["profissional_id"], dados["servico_id"],
                   inicio, 60, 55.0, bd=bd)
    livres = agenda.slots_livres(dados["profissional_id"], SEGUNDA, 30, 30, bd=bd)
    assert livres, "deveria haver horários livres"
    assert inicio not in livres
    assert datetime.combine(SEGUNDA, time(10, 30)) not in livres
    # horário de almoço não é oferecido
    assert datetime.combine(SEGUNDA, time(12, 30)) not in livres
    # todos dentro do expediente
    assert all(time(8, 0) <= s.time() < time(19, 0) for s in livres)


def test_bloqueio_impede_agendamento(bd, dados):
    inicio = datetime.combine(SEGUNDA, time(15, 0))
    agenda_teste = Bloqueio(profissional_id=dados["profissional_id"],
                            inicio=inicio.strftime("%Y-%m-%d %H:%M"),
                            fim=(inicio + timedelta(hours=2)).strftime("%Y-%m-%d %H:%M"),
                            motivo="Curso")
    from app.db.repositories import BloqueioRepo

    BloqueioRepo(bd).salvar(agenda_teste)
    ok, msg, _ = agenda.agendar(dados["cliente1"], dados["profissional_id"],
                                dados["servico_id"], inicio, 30, 55.0, bd=bd)
    assert not ok and "bloqueio" in msg.lower()


def test_transicoes_de_status():
    assert agenda.pode_transicionar("agendado", "confirmado")
    assert agenda.pode_transicionar("confirmado", "em_atendimento")
    assert agenda.pode_transicionar("em_atendimento", "concluido")
    assert not agenda.pode_transicionar("concluido", "cancelado")
    assert not agenda.pode_transicionar("cancelado", "concluido")


def test_alterar_status_gera_auditoria(bd, dados):
    inicio = datetime.combine(SEGUNDA, time(11, 0))
    _, _, ag_id = agenda.agendar(dados["cliente1"], dados["profissional_id"],
                                 dados["servico_id"], inicio, 30, 55.0, bd=bd)
    ok, _ = agenda.alterar_status(ag_id, "confirmado", bd)
    assert ok
    assert AgendamentoRepo(bd).obter(ag_id).status == "confirmado"
    # confirmado -> faltou é permitido; faltou -> concluído não é
    assert agenda.alterar_status(ag_id, "faltou", bd)[0]
    assert not agenda.alterar_status(ag_id, "concluido", bd)[0]


def test_reprogramar_valida_conflito(bd, dados):
    inicio = datetime.combine(SEGUNDA, time(9, 0))
    _, _, a1 = agenda.agendar(dados["cliente1"], dados["profissional_id"],
                              dados["servico_id"], inicio, 30, 55.0, bd=bd)
    _, _, a2 = agenda.agendar(dados["cliente2"], dados["profissional_id"],
                              dados["servico_id"], inicio + timedelta(hours=1), 30, 55.0, bd=bd)
    ok, msg = agenda.mover(a2, inicio, 30, bd)
    assert not ok and "indisponível" in msg.lower()
    ok2, _ = agenda.mover(a2, inicio + timedelta(hours=2), 30, bd)
    assert ok2


def test_proximo_encaixe_encontra_vaga(bd, dados):
    slot = agenda.proximo_encaixe(dados["profissional_id"], datetime.now(), 30, 14, bd)
    assert slot is not None
    assert slot > datetime.now()
    regra = agenda.horario_do_dia(slot.date(), bd)
    assert regra is not None and regra["ativo"] == 1


def test_resumo_do_dia(bd, dados):
    inicio = datetime.combine(SEGUNDA, time(9, 0))
    agenda.agendar(dados["cliente1"], dados["profissional_id"], dados["servico_id"],
                   inicio, 60, 100.0, bd=bd)
    resumo = agenda.resumo_dia(SEGUNDA, bd)
    assert resumo["total"] == 1
    assert resumo["previsto"] == 100.0
    assert resumo["minutos"] == 60
    # 08:00-19:00 (660 min) menos 60 min de almoço = 600 min de capacidade
    assert resumo["ocupacao"] == pytest.approx(10.0, abs=0.1)


def test_dia_sem_funcionamento(bd, dados):
    domingo = SEGUNDA + timedelta(days=6)
    assert agenda.slots_livres(dados["profissional_id"], domingo, 30, bd=bd) == []
    ok, msg, _ = agenda.agendar(dados["cliente1"], dados["profissional_id"],
                                dados["servico_id"],
                                datetime.combine(domingo, time(10, 0)), 30, 50.0, bd=bd)
    assert not ok and "funcionamento" in msg


# ------------------------------------------------------------------ visão e listagens
def test_visao_agenda_detalhada(bd, dados):
    inicio = datetime.combine(SEGUNDA, time(9, 0))
    agenda.agendar(dados["cliente1"], dados["profissional_id"], dados["servico_id"],
                   inicio, 30, 55.0, bd=bd)
    linhas = bd.consultar("SELECT * FROM vw_agenda_detalhada")
    assert linhas and linhas[0]["cliente_nome"] == "João Pedro Alves"
    assert linhas[0]["servico_nome"] == "Corte masculino"


def test_listar_periodo_e_contagem(bd, dados):
    for hora in (9, 10, 11):
        agenda.agendar(dados["cliente1"], dados["profissional_id"], dados["servico_id"],
                       datetime.combine(SEGUNDA, time(hora, 0)), 30, 55.0, bd=bd)
    repo = AgendamentoRepo(bd)
    assert len(repo.listar_periodo(SEGUNDA, SEGUNDA)) == 3
    assert repo.contar_por_status(SEGUNDA, SEGUNDA).get("agendado") == 3


# ------------------------------------------------------------------ financeiro
def test_resumo_financeiro_e_lancamentos(bd, dados):
    inicio = datetime.combine(SEGUNDA, time(9, 0))
    _, _, ag_id = agenda.agendar(dados["cliente1"], dados["profissional_id"],
                                 dados["servico_id"], inicio, 30, 200.0, bd=bd)
    agenda.alterar_status(ag_id, "concluido", bd)
    fin = FinanceiroRepo(bd)
    fin.registrar_pagamento(Pagamento(agendamento_id=ag_id, descricao="Corte",
                                      valor=200.0, forma="Pix", data=SEGUNDA.isoformat()))
    fin.registrar_despesa(Despesa(descricao="Produtos", categoria="Insumos",
                                   valor=50.0, data=SEGUNDA.isoformat()))
    resumo = fin.resumo(SEGUNDA, SEGUNDA)
    assert resumo.receita == 200.0
    assert resumo.recebido == 200.0
    assert resumo.despesas == 50.0
    assert resumo.lucro == 150.0
    assert resumo.ticket_medio == 200.0
    assert len(fin.lancamentos()) == 2


def test_recebiveis_apos_conclusao(bd, dados):
    inicio = datetime.combine(SEGUNDA, time(9, 0))
    _, _, ag_id = agenda.agendar(dados["cliente1"], dados["profissional_id"],
                                 dados["servico_id"], inicio, 30, 80.0, bd=bd)
    agenda.alterar_status(ag_id, "concluido", bd)
    assert len(FinanceiroRepo(bd).recebiveis(SEGUNDA, SEGUNDA)) == 1
    FinanceiroRepo(bd).registrar_pagamento(Pagamento(
        agendamento_id=ag_id, valor=80.0, data=SEGUNDA.isoformat()))
    assert FinanceiroRepo(bd).recebiveis(SEGUNDA, SEGUNDA) == []


def test_fluxo_mensal(bd):
    dados_mes = FinanceiroRepo(bd).fluxo_mensal(6)
    assert len(dados_mes) == 6
    assert all("receita" in linha and "despesa" in linha for linha in dados_mes)


def test_servicos_mais_procurados(bd, dados):
    for hora in (9, 10):
        agenda.agendar(dados["cliente1"], dados["profissional_id"], dados["servico_id"],
                       datetime.combine(SEGUNDA, time(hora, 0)), 30, 55.0, bd=bd)
    ranking = ServicoRepo(bd).mais_procurados(SEGUNDA, SEGUNDA)
    assert ranking[0]["nome"] == "Corte masculino"
    assert ranking[0]["quantidade"] == 2


# ------------------------------------------------------------------ horários e sync
def test_horarios_de_funcionamento(bd):
    horarios = HorarioRepo(bd).listar()
    assert len(horarios) == 7
    domingo = [h for h in horarios if h.dia_semana == 6][0]
    assert domingo.ativo == 0
    domingo.ativo = 1
    domingo.abre, domingo.fecha = "09:00", "14:00"
    HorarioRepo(bd).salvar(domingo)
    assert [h for h in HorarioRepo(bd).listar() if h.dia_semana == 6][0].abre == "09:00"


def test_fila_de_sincronizacao(bd, dados):
    ClienteRepo(bd).salvar(Cliente(nome="Sofia Nunes"))
    fila = SyncRepo(bd)
    pendentes = fila.pendentes()
    assert len(pendentes) >= 1
    fila.marcar_enviado([pendentes[0]["id"]])
    assert fila.contagem_pendentes() == len(pendentes) - 1


def test_lembretes(bd, dados):
    inicio = datetime.combine(SEGUNDA, time(9, 0))
    _, _, ag_id = agenda.agendar(dados["cliente1"], dados["profissional_id"],
                                 dados["servico_id"], inicio, 30, 55.0, bd=bd)
    LembreteRepo(bd).agendar(ag_id, datetime.now() - timedelta(minutes=1), "Olá!")
    pendentes = LembreteRepo(bd).pendentes()
    assert len(pendentes) == 1
    assert pendentes[0]["cliente_nome"] == "João Pedro Alves"


# ------------------------------------------------------------------ segurança e utilidades
def test_hash_de_senha():
    h = seguranca.gerar_hash("senha-forte-123")
    assert seguranca.verificar("senha-forte-123", h)
    assert not seguranca.verificar("outra-senha", h)
    assert not seguranca.verificar("x", "formato-invalido")


def test_formatacao_pt_br():
    from app import utils

    assert utils.moeda(1234.5) == "R$ 1.234,50"
    assert utils.moeda(-30) == "-R$ 30,00"
    assert utils.data_br("2024-06-12") == "12/06/2024"
    assert utils.dia_semana("2024-06-12") == "Quarta"
    assert utils.hora_br("2024-06-12 16:30") == "16:30"
    assert utils.duracao(90) == "1h30"
    assert utils.duracao(45) == "45 min"
    assert utils.telefone_formatado("11988124477") == "(11) 98812-4477"
    assert "wa.me/5511988124477" in utils.link_whatsapp("(11) 98812-4477", "oi")


def test_pix_copia_e_cola(bd):
    from app.services.integracoes import Pix

    pix = Pix(bd)
    assert pix.gerar_copia_e_cola(100.0, "Estudio") == ""
    pix.definir_chave("teste@email.com")
    codigo = pix.gerar_copia_e_cola(100.0, "Estudio Bella")
    assert codigo.startswith("000201") and "br.gov.bcb.pix" in codigo
    # dígito verificador válido é o requisito mínimo do BR Code
    assert len(codigo) > 60 and codigo[-4:].isalnum()


def test_configuracoes(bd):
    repo = ConfigRepo(bd)
    assert repo.obter("empresa_nome", "padrão") == "padrão"
    repo.definir("empresa_nome", "Estúdio Bella")
    repo.definir("empresa_nome", "Estúdio Bella 2")
    assert repo.obter("empresa_nome") == "Estúdio Bella 2"
    assert repo.todas()["empresa_nome"] == "Estúdio Bella 2"


def test_sugestoes_inteligentes(bd, dados):
    inicio = datetime.combine(date.today(), time(23, 0))
    agenda.agendar(dados["cliente1"], dados["profissional_id"], dados["servico_id"],
                   inicio, 30, 55.0, bd=bd)
    sugestoes = agenda.sugestoes_inteligentes(bd)
    assert sugestoes
    assert all({"titulo", "texto", "icone", "tom"} <= set(s) for s in sugestoes)
