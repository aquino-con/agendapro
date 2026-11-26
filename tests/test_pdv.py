# -*- coding: utf-8 -*-
"""Testes de PDV, estoque, rotinas automáticas e impressão."""
from datetime import date, datetime, time, timedelta

import pytest

from app.db.repositories import (
    AgendamentoRepo, ConfigRepo, EstoqueRepo, FinanceiroRepo, ProdutoRepo, VendaRepo,
)
from app.domain import agenda
from app.domain.models import Despesa, Produto, Venda, VendaItem
from app.services import impressao, rotinas

HOJE = date.today()
SEGUNDA = HOJE + timedelta(days=(7 - HOJE.weekday()) % 7 or 7)


# ------------------------------------------------------------------ estoque
def test_migracao_v2_disponivel(bd):
    assert bd.versao_schema() == 7
    colunas = {r["name"] for r in bd.consultar("PRAGMA table_info(produtos)")}
    assert {"nome", "preco_custo", "preco_venda", "estoque", "estoque_minimo"} <= colunas
    # migração 003: vínculo do pagamento com a venda e troco registrado
    colunas_pagamento = {r["name"] for r in bd.consultar("PRAGMA table_info(pagamentos)")}
    assert "venda_id" in colunas_pagamento
    colunas_venda = {r["name"] for r in bd.consultar("PRAGMA table_info(vendas)")}
    assert "troco" in colunas_venda


def test_produto_crud(bd):
    repo = ProdutoRepo(bd)
    pid = repo.salvar(Produto(nome="Pomada modeladora", categoria="Finalizador",
                              preco_custo=18.0, preco_venda=45.0, estoque_minimo=3))
    produto = repo.obter(pid)
    assert produto.nome == "Pomada modeladora"
    assert produto.preco_venda == 45.0
    assert produto.situacao == "sem estoque"

    produto.nome = "Pomada modeladora 120g"
    repo.salvar(produto)
    assert repo.obter(pid).nome == "Pomada modeladora 120g"

    repo.excluir(pid)
    assert repo.obter(pid).ativo == 0
    assert repo.listar() == []


def test_movimentos_de_estoque(bd):
    pid = ProdutoRepo(bd).salvar(Produto(nome="Shampoo", preco_custo=10, preco_venda=30,
                                         estoque_minimo=2))
    estoque = EstoqueRepo(bd)
    assert estoque.movimentar(pid, "entrada", 10, "Compra inicial") == 10
    assert estoque.movimentar(pid, "saida", 4, "Uso interno") == 6
    assert estoque.movimentar(pid, "ajuste", 5, "Contagem física") == 5
    produto = ProdutoRepo(bd).obter(pid)
    assert produto.estoque == 5
    historico = estoque.historico(pid)
    assert len(historico) == 3
    assert historico[0].motivo == "Contagem física"
    assert historico[0].saldo_apos == 5


def test_movimento_invalido(bd):
    pid = ProdutoRepo(bd).salvar(Produto(nome="Cera"))
    with pytest.raises(ValueError):
        EstoqueRepo(bd).movimentar(pid, "saida", 0)
    with pytest.raises(ValueError):
        EstoqueRepo(bd).movimentar(pid, "transferencia", 1)


def test_alerta_de_estoque_baixo(bd):
    repo = ProdutoRepo(bd)
    repo.salvar(Produto(nome="Gel", estoque=1, estoque_minimo=3))
    repo.salvar(Produto(nome="Óleo", estoque=10, estoque_minimo=2))
    baixos = repo.estoque_baixo()
    assert [p.nome for p in baixos] == ["Gel"]
    valor = repo.valor_estoque()
    assert valor["itens"] == 2


# ------------------------------------------------------------------ PDV
def test_venda_baixa_estoque_e_total(bd, dados):
    produto_id = ProdutoRepo(bd).salvar(Produto(nome="Pomada", preco_custo=10, preco_venda=40))
    EstoqueRepo(bd).movimentar(produto_id, "entrada", 10, "Compra")
    venda_id = VendaRepo(bd).registrar(
        Venda(cliente_id=dados["cliente1"], data=HOJE.isoformat(), forma_pagamento="Pix"),
        [VendaItem(produto_id=produto_id, descricao="Pomada", quantidade=2, preco_unitario=40.0)])
    venda = VendaRepo(bd).obter(venda_id)
    assert venda.total == 80.0
    assert venda.subtotal == 80.0
    assert venda.status == "recebido"
    assert len(venda.itens) == 1
    assert ProdutoRepo(bd).obter(produto_id).estoque == 8
    assert EstoqueRepo(bd).historico(produto_id)[0].tipo == "saida"


def test_venda_com_desconto_e_cancelamento(bd):
    repo_produto = ProdutoRepo(bd)
    produto_id = repo_produto.salvar(Produto(nome="Máscara", preco_custo=20, preco_venda=90))
    EstoqueRepo(bd).movimentar(produto_id, "entrada", 4, "Compra")
    vendas = VendaRepo(bd)
    venda_id = vendas.registrar(
        Venda(data=HOJE.isoformat(), desconto=10.0),
        [VendaItem(produto_id=produto_id, descricao="Máscara", quantidade=1, preco_unitario=90.0)])
    assert vendas.obter(venda_id).total == 80.0
    assert repo_produto.obter(produto_id).estoque == 3

    vendas.cancelar(venda_id)
    assert vendas.obter(venda_id).status == "cancelado"
    assert repo_produto.obter(produto_id).estoque == 4
    assert vendas.resumo(HOJE, HOJE)["quantidade"] == 0


def test_venda_exige_item(bd):
    with pytest.raises(ValueError):
        VendaRepo(bd).registrar(Venda(data=HOJE.isoformat()), [])


def test_mais_vendidos(bd):
    repo = ProdutoRepo(bd)
    a = repo.salvar(Produto(nome="Pomada", preco_custo=10, preco_venda=40))
    b = repo.salvar(Produto(nome="Shampoo", preco_custo=15, preco_venda=50))
    EstoqueRepo(bd).movimentar(a, "entrada", 10)
    EstoqueRepo(bd).movimentar(b, "entrada", 10)
    vendas = VendaRepo(bd)
    vendas.registrar(Venda(data=HOJE.isoformat()),
                     [VendaItem(produto_id=a, quantidade=3, preco_unitario=40)])
    vendas.registrar(Venda(data=HOJE.isoformat()),
                     [VendaItem(produto_id=b, quantidade=1, preco_unitario=50)])
    ranking = repo.mais_vendidos(HOJE, HOJE)
    assert ranking[0]["nome"] == "Pomada"
    assert ranking[0]["quantidade"] == 3


def test_financeiro_considera_produtos(bd, dados):
    # serviço de R$ 200
    _, _, ag_id = agenda.agendar(
        dados["cliente1"], dados["profissional_id"], dados["servico_id"],
        datetime.combine(SEGUNDA, time(9, 0)), 30, 200.0, bd=bd)
    agenda.alterar_status(ag_id, "concluido", bd)
    financeiro = FinanceiroRepo(bd)
    financeiro.registrar_pagamento_servico = None  # apenas documenta a intenção

    produto_id = ProdutoRepo(bd).salvar(Produto(nome="Pomada", preco_custo=10, preco_venda=50))
    EstoqueRepo(bd).movimentar(produto_id, "entrada", 5)
    VendaRepo(bd).registrar(
        Venda(cliente_id=dados["cliente1"], agendamento_id=ag_id, data=SEGUNDA.isoformat()),
        [VendaItem(produto_id=produto_id, descricao="Pomada", quantidade=2, preco_unitario=50.0)])
    financeiro.registrar_despesa(Despesa(descricao="Produtos", categoria="Insumos",
                                          valor=50.0, data=SEGUNDA.isoformat()))

    resumo = financeiro.resumo(SEGUNDA, SEGUNDA)
    assert resumo.receita_servicos == 200.0
    assert resumo.receita_produtos == 100.0
    assert resumo.receita == 300.0
    assert resumo.custo_produtos == 20.0          # 2 unidades x R$ 10 de custo
    assert resumo.despesas == 50.0
    assert resumo.lucro == 230.0                  # 300 - 50 - 20
    assert resumo.vendas == 1


def test_lancamentos_incluem_vendas(bd):
    produto_id = ProdutoRepo(bd).salvar(Produto(nome="Pomada", preco_custo=5, preco_venda=30))
    EstoqueRepo(bd).movimentar(produto_id, "entrada", 3)
    VendaRepo(bd).registrar(Venda(data=HOJE.isoformat()),
                            [VendaItem(produto_id=produto_id, quantidade=1, preco_unitario=30)])
    descricoes = [linha["descricao"] for linha in FinanceiroRepo(bd).lancamentos()]
    assert any("Venda #" in d for d in descricoes)


def test_fluxo_mensal_soma_vendas(bd):
    produto_id = ProdutoRepo(bd).salvar(Produto(nome="Cera", preco_custo=5, preco_venda=60))
    EstoqueRepo(bd).movimentar(produto_id, "entrada", 2)
    VendaRepo(bd).registrar(Venda(data=HOJE.isoformat()),
                            [VendaItem(produto_id=produto_id, quantidade=1, preco_unitario=60)])
    fluxo = FinanceiroRepo(bd).fluxo_mensal(1)
    assert fluxo[-1]["receita"] == 60.0


# ------------------------------------------------------------------ rotinas
def test_backup_automatico_uma_vez_por_dia(bd, tmp_path, monkeypatch):
    from app.services import backup as servico_backup

    monkeypatch.setattr(servico_backup.config, "BACKUP_DIR", tmp_path / "backups")
    ConfigRepo(bd).definir(rotinas.CHAVE_BACKUP_ATIVO, "1")

    primeiro = rotinas.backup_automatico(bd)
    assert primeiro is not None and primeiro.exists()
    # na segunda chamada no mesmo dia nada é criado
    assert rotinas.backup_automatico(bd) is None
    # forçando, gera outro arquivo
    assert rotinas.backup_automatico(bd, forcar=True) is not None
    assert len(servico_backup.listar_backups()) == 2
    assert rotinas.ultimo_backup(bd)["data"] == date.today().isoformat()


def test_backup_respeita_desativacao(bd, tmp_path, monkeypatch):
    from app.services import backup as servico_backup

    monkeypatch.setattr(servico_backup.config, "BACKUP_DIR", tmp_path / "backups")
    ConfigRepo(bd).definir(rotinas.CHAVE_BACKUP_ATIVO, "0")
    assert rotinas.backup_automatico(bd) is None
    assert rotinas.backup_habilitado(bd) is False


def test_retencao_remove_backups_antigos(bd, tmp_path, monkeypatch):
    import os
    from app.services import backup as servico_backup
    from datetime import datetime as dt

    pasta = tmp_path / "backups"
    monkeypatch.setattr(servico_backup.config, "BACKUP_DIR", pasta)
    antigo = servico_backup.fazer_backup(bd, pasta / "agenda_antigo.db")
    carimbo = (dt.now() - timedelta(days=40)).timestamp()
    os.utime(antigo, (carimbo, carimbo))

    ConfigRepo(bd).definir(rotinas.CHAVE_BACKUP_DIAS, "30")
    assert rotinas.dias_de_retencao(bd) == 30
    rotinas.backup_automatico(bd)
    nomes = [item["nome"] for item in servico_backup.listar_backups()]
    assert "agenda_antigo.db" not in nomes


def test_sincronizacao_sem_servidor(bd):
    resultado = rotinas.sincronizar_agora(bd, forcar=True)
    assert resultado.ok is False
    assert "servidor" in resultado.mensagem.lower() or "internet" in resultado.mensagem.lower()


def test_sincronizacao_desativada(bd):
    ConfigRepo(bd).definir(rotinas.CHAVE_SYNC_ATIVO, "0")
    resultado = rotinas.sincronizar_agora(bd)
    assert resultado.ok is False and "desativada" in resultado.mensagem


def test_situacao_das_rotinas(bd, tmp_path, monkeypatch):
    from app.services import backup as servico_backup

    monkeypatch.setattr(servico_backup.config, "BACKUP_DIR", tmp_path / "backups")
    rotinas.backup_automatico(bd)
    info = rotinas.situacao(bd)
    assert info["backup_hoje"] is True
    assert info["backup_ativo"] is True
    assert info["retencao_dias"] == 30
    assert "online" in info and "fila" in info


def test_lembretes_vencidos(bd, dados):
    from app.db.repositories import LembreteRepo

    inicio = datetime.combine(SEGUNDA, time(9, 0))
    _, _, ag_id = agenda.agendar(dados["cliente1"], dados["profissional_id"],
                                 dados["servico_id"], inicio, 30, 55.0, bd=bd)
    LembreteRepo(bd).agendar(ag_id, datetime.now() - timedelta(minutes=5), "Olá!")
    vencidos = rotinas.lembretes_vencidos(bd)
    assert len(vencidos) == 1
    rotinas.marcar_lembrete_enviado(int(vencidos[0]["id"]), bd)
    assert rotinas.lembretes_vencidos(bd) == []


# ------------------------------------------------------------------ impressão
def test_recibo_html_tem_os_dados_do_atendimento(bd, dados):
    inicio = datetime.combine(SEGUNDA, time(14, 0))
    _, _, ag_id = agenda.agendar(dados["cliente1"], dados["profissional_id"],
                                 dados["servico_id"], inicio, 30, 55.0, bd=bd)
    produto_id = ProdutoRepo(bd).salvar(Produto(nome="Pomada", preco_custo=10, preco_venda=40))
    EstoqueRepo(bd).movimentar(produto_id, "entrada", 3)
    VendaRepo(bd).registrar(
        Venda(cliente_id=dados["cliente1"], agendamento_id=ag_id, data=SEGUNDA.isoformat()),
        [VendaItem(produto_id=produto_id, descricao="Pomada", quantidade=1, preco_unitario=40.0)])

    html, agendamento = impressao.recibo_do_agendamento(bd, ag_id)
    assert "João Pedro Alves" in html
    assert "Corte masculino" in html
    assert "Pomada" in html
    assert "R$ 95,00" in html          # 55 (serviço) + 40 (produto)
    assert "Recibo de atendimento" in html
    assert "não fiscal" in html
    assert agendamento.id == ag_id


def test_recibo_sem_pagamento_avisa(bd, dados):
    inicio = datetime.combine(SEGUNDA, time(15, 0))
    _, _, ag_id = agenda.agendar(dados["cliente1"], dados["profissional_id"],
                                 dados["servico_id"], inicio, 30, 55.0, bd=bd)
    html, _ = impressao.recibo_do_agendamento(bd, ag_id)
    assert "Nenhum pagamento lançado" in html


def test_agenda_do_dia_html(bd, dados):
    for hora in (9, 10, 11):
        agenda.agendar(dados["cliente1"], dados["profissional_id"], dados["servico_id"],
                       datetime.combine(SEGUNDA, time(hora, 0)), 30, 55.0, bd=bd)
    registros = AgendamentoRepo(bd).listar_dia(SEGUNDA)
    html = impressao.agenda_dia_html(registros, SEGUNDA, {"nome": "Estúdio Bella"})
    assert "Agenda do dia" in html
    assert "Estúdio Bella" in html
    assert html.count("Corte masculino") == 3
    assert "3 atendimento(s)" in html


def test_agenda_do_dia_vazia(bd):
    html = impressao.agenda_dia_html([], SEGUNDA, {"nome": "Estúdio"})
    assert "Nenhum atendimento agendado" in html


# ------------------------------------------------------------------ regras do PDV
def test_configuracao_do_pdv(bd):
    from app.services import pdv as regras

    config = regras.configuracao(bd)
    assert config.desconto_maximo == 20.0
    assert config.politica_estoque == regras.POLITICA_AUTORIZAR

    regras.salvar_configuracao(bd, desconto_maximo=12.5,
                               politica_estoque=regras.POLITICA_BLOQUEAR, favoritos=8)
    config = regras.configuracao(bd)
    assert config.desconto_maximo == 12.5
    assert config.politica_estoque == regras.POLITICA_BLOQUEAR
    assert config.favoritos == 8
    assert "Bloquear" in config.rotulo_politica

    # valor absurdo na configuração não quebra a leitura
    ConfigRepo(bd).definir(regras.CHAVE_DESCONTO, "texto-invalido")
    assert regras.configuracao(bd).desconto_maximo == regras.DESCONTO_PADRAO


def test_busca_por_codigo(bd):
    from app.services import pdv as regras

    repo = ProdutoRepo(bd)
    produto_id = repo.salvar(Produto(nome="Pomada modeladora", sku="7891234567890",
                                     preco_custo=10, preco_venda=45))
    repo.salvar(Produto(nome="Shampoo neutro", sku="SH-01", preco_venda=30))

    assert regras.buscar_por_codigo("7891234567890", bd).id == produto_id
    assert regras.buscar_por_codigo("sh-01", bd).nome == "Shampoo neutro"   # sem diferenciar maiúsculas
    assert regras.buscar_por_codigo("Pomada modeladora", bd).id == produto_id
    assert regras.buscar_por_codigo("  ", bd) is None
    assert regras.buscar_por_codigo("inexistente-xyz", bd) is None


def test_validacao_por_desconto(bd):
    from app.services import pdv as regras

    produto_id = ProdutoRepo(bd).salvar(Produto(nome="Cera", preco_custo=5, preco_venda=100))
    EstoqueRepo(bd).movimentar(produto_id, "entrada", 10)
    itens = [VendaItem(produto_id=produto_id, descricao="Cera", quantidade=1,
                       preco_unitario=100.0)]

    dentro = regras.validar(bd, itens, 10.0)          # 10% (limite 20%)
    assert dentro.ok and not dentro.exige_autorizacao

    acima = regras.validar(bd, itens, 30.0)           # 30%
    assert acima.ok and acima.exige_autorizacao
    assert acima.desconto_percentual == 30.0
    assert any("acima do limite" in d for d in acima.detalhes)

    exagerado = regras.validar(bd, itens, 150.0)
    assert not exagerado.ok and "Desconto" in exagerado.titulo

    vazia = regras.validar(bd, [], 0.0)
    assert not vazia.ok and "vazia" in vazia.titulo.lower()


def test_validacao_por_estoque(bd):
    from app.services import pdv as regras

    produto_id = ProdutoRepo(bd).salvar(Produto(nome="Gel", preco_custo=5, preco_venda=40))
    EstoqueRepo(bd).movimentar(produto_id, "entrada", 2)
    itens = [VendaItem(produto_id=produto_id, descricao="Gel", quantidade=5,
                       preco_unitario=40.0)]

    regras.salvar_configuracao(bd, politica_estoque=regras.POLITICA_AUTORIZAR)
    resultado = regras.validar(bd, itens, 0.0)
    assert resultado.ok and resultado.exige_autorizacao
    assert any("saldo" in d for d in resultado.detalhes)

    regras.salvar_configuracao(bd, politica_estoque=regras.POLITICA_BLOQUEAR)
    bloqueado = regras.validar(bd, itens, 0.0)
    assert not bloqueado.ok and "Estoque insuficiente" in bloqueado.titulo

    regras.salvar_configuracao(bd, politica_estoque=regras.POLITICA_PERMITIR)
    permitido = regras.validar(bd, itens, 0.0)
    assert permitido.ok and not permitido.exige_autorizacao

    regras.salvar_configuracao(bd, politica_estoque=regras.POLITICA_ENCOMENDA)
    encomenda = regras.validar(bd, itens, 0.0)
    assert encomenda.ok
    assert any("encomenda" in d for d in encomenda.detalhes)


def test_autorizacao_gera_auditoria(bd):
    from app.db.repositories import AuditoriaRepo
    from app.services import pdv as regras

    regras.autorizar(bd, "Marina", "cliente antigo", "desconto 35%", 35.0)
    registros = AuditoriaRepo(bd).ultimos(5)
    assert registros
    assert registros[0]["entidade"] == "venda"
    assert registros[0]["acao"] == "autorizacao"
    assert "cliente antigo" in registros[0]["dados"]
    assert registros[0]["usuario"] == "Marina"


def test_cancelamento_de_venda_devolve_estoque_e_audita(bd):
    from app.db.repositories import AuditoriaRepo
    from app.services import pdv as regras

    produto_id = ProdutoRepo(bd).salvar(Produto(nome="Máscara", preco_custo=20, preco_venda=90))
    EstoqueRepo(bd).movimentar(produto_id, "entrada", 4)
    venda_id = VendaRepo(bd).registrar(
        Venda(data=HOJE.isoformat(), desconto=0.0),
        [VendaItem(produto_id=produto_id, descricao="Máscara", quantidade=1,
                   preco_unitario=90.0)])
    assert ProdutoRepo(bd).obter(produto_id).estoque == 3

    regras.cancelar_venda(bd, venda_id, "cliente desistiu", "Marina")
    assert VendaRepo(bd).obter(venda_id).status == "cancelado"
    assert ProdutoRepo(bd).obter(produto_id).estoque == 4
    registro = AuditoriaRepo(bd).ultimos(1)[0]
    assert registro["acao"] == "cancelamento"
    assert "cliente desistiu" in registro["dados"]

    with pytest.raises(ValueError):
        regras.cancelar_venda(bd, venda_id, "de novo", "Marina")
    with pytest.raises(ValueError):
        regras.cancelar_venda(bd, 99999, "inexistente", "Marina")


def test_edicao_de_venda_ajusta_estoque(bd):
    produto_id = ProdutoRepo(bd).salvar(Produto(nome="Óleo", preco_custo=10, preco_venda=50))
    EstoqueRepo(bd).movimentar(produto_id, "entrada", 10)
    repo = VendaRepo(bd)
    venda_id = repo.registrar(Venda(data=HOJE.isoformat()),
                              [VendaItem(produto_id=produto_id, descricao="Óleo",
                                         quantidade=2, preco_unitario=50.0)])
    assert ProdutoRepo(bd).obter(produto_id).estoque == 8

    venda = repo.obter(venda_id)
    venda.desconto = 10.0
    repo.atualizar(venda_id, venda,
                   [VendaItem(produto_id=produto_id, descricao="Óleo", quantidade=5,
                              preco_unitario=50.0)])
    atualizada = repo.obter(venda_id)
    assert atualizada.subtotal == 250.0
    assert atualizada.total == 240.0
    assert ProdutoRepo(bd).obter(produto_id).estoque == 5

    with pytest.raises(ValueError):
        repo.atualizar(venda_id, venda, [])


def test_favoritos_do_pdv(bd):
    from app.services import pdv as regras

    repo = ProdutoRepo(bd)
    a = repo.salvar(Produto(nome="Pomada", preco_custo=10, preco_venda=40))
    b = repo.salvar(Produto(nome="Shampoo", preco_custo=15, preco_venda=50))
    EstoqueRepo(bd).movimentar(a, "entrada", 10)
    EstoqueRepo(bd).movimentar(b, "entrada", 10)
    VendaRepo(bd).registrar(Venda(data=HOJE.isoformat()),
                            [VendaItem(produto_id=a, quantidade=4, preco_unitario=40)])

    lista = regras.favoritos(bd, limite=4)
    assert lista[0].nome == "Pomada"      # mais vendido vem primeiro
    assert {p.nome for p in lista} == {"Pomada", "Shampoo"}
    assert len(regras.favoritos(bd, limite=1)) == 1


def test_pdv_respeita_limite_salvo_na_configuracao(bd):
    from app.services import pdv as regras

    produto_id = ProdutoRepo(bd).salvar(Produto(nome="Kit", preco_custo=10, preco_venda=100))
    EstoqueRepo(bd).movimentar(produto_id, "entrada", 5)
    itens = [VendaItem(produto_id=produto_id, descricao="Kit", quantidade=1,
                       preco_unitario=100.0)]
    regras.salvar_configuracao(bd, desconto_maximo=5.0)
    assert not regras.validar(bd, itens, 4.0).exige_autorizacao    # 4% dentro do limite
    assert regras.validar(bd, itens, 6.0).exige_autorizacao        # 6% acima do limite


def test_geracao_de_pdf(bd, dados, tmp_path, aplicativo):
    pytest.importorskip("PySide6")

    inicio = datetime.combine(SEGUNDA, time(14, 0))
    _, _, ag_id = agenda.agendar(dados["cliente1"], dados["profissional_id"],
                                 dados["servico_id"], inicio, 30, 55.0, bd=bd)
    html, _ = impressao.recibo_do_agendamento(bd, ag_id)
    destino = impressao.salvar_pdf(html, tmp_path / "recibo.pdf")
    assert destino.exists() and destino.stat().st_size > 800
