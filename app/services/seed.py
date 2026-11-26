# -*- coding: utf-8 -*-
"""Carga de dados de exemplo — útil na primeira execução e em demonstrações.

Nada é criado se já existirem clientes cadastrados.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

from app.db.connection import Banco, banco as banco_padrao
from app.domain.models import dt_iso

PROFISSIONAIS = [
    ("Juliana Reis", "Cabeleireira", "#6D4AFF", 40.0, 10.0),
    ("Carlos Mendes", "Barbeiro", "#2563EB", 50.0, 15.0),
    ("Bianca Rocha", "Esteticista", "#0E8C99", 35.0, 10.0),
    ("Diego Matos", "Barbeiro", "#C97A00", 45.0, 12.0),
]

SERVICOS = [
    ("Corte masculino", 30, 55.0, "#2563EB"),
    ("Corte + Barba", 60, 75.0, "#2563EB"),
    ("Barba", 30, 45.0, "#2563EB"),
    ("Corte infantil", 30, 45.0, "#0F9D58"),
    ("Escova + Tratamento", 45, 120.0, "#C97A00"),
    ("Coloração", 90, 210.0, "#6D4AFF"),
    ("Mechas + Corte", 120, 320.0, "#6D4AFF"),
    ("Hidratação", 60, 120.0, "#0E8C99"),
]

PRODUTOS = [
    ("Pomada modeladora 120g", "Finalizador", 18.0, 45.0, 12, 4),
    ("Shampoo profissional 300ml", "Higiene", 22.0, 58.0, 8, 3),
    ("Máscara de hidratação 250g", "Tratamento", 26.0, 72.0, 2, 3),
    ("Óleo para barba 30ml", "Barbearia", 15.0, 42.0, 6, 2),
    ("Cera matte 100g", "Finalizador", 20.0, 49.0, 0, 3),
]

CLIENTES = [
    ("Marina Alves Costa", "(11) 98812-4477", "marina@email.com", "1990-06-12", "VIP"),
    ("João Pedro Alves", "(11) 97744-1122", "joao.pedro@email.com", "1988-03-04", ""),
    ("Ana Paula Souza", "(11) 96633-8890", "ana.souza@email.com", "1995-11-22", ""),
    ("Rafael Lima Prado", "(11) 95522-3341", "rafael.lima@email.com", "1992-01-30", ""),
    ("Bianca Rocha", "(11) 94411-7766", "bianca.rocha@email.com", "1999-06-18", "Indicação"),
    ("Carlos Eduardo Souza", "(11) 93300-5512", "carlos.edu@email.com", "1985-08-09", ""),
    ("Juliana Reis Melo", "(11) 92288-9901", "juliana.reis@email.com", "1993-06-25", "VIP"),
    ("Bruno Dias", "(11) 91177-2233", "bruno.dias@email.com", "1991-04-14", ""),
    ("Larissa Melo", "(11) 90066-1188", "larissa@email.com", "1997-09-02", ""),
    ("Sofia Nunes", "(11) 98844-5522", "sofia.nunes@email.com", "1994-12-11", "VIP"),
    ("Pedro Henrique Dias", "(11) 97711-3399", "pedro.h@email.com", "2000-02-27", ""),
    ("Renata Lima", "(11) 96622-4400", "renata.lima@email.com", "1989-07-07", ""),
]

# (dia da semana, hora, duração, cliente, serviço, profissional, status)
GRADE = [
    (0, "09:00", 60, "João Pedro Alves", "Corte + Barba", "Carlos Mendes", "confirmado"),
    (0, "11:00", 90, "Marina Alves Costa", "Coloração", "Juliana Reis", "confirmado"),
    (0, "14:00", 30, "Rafael Lima Prado", "Corte masculino", "Carlos Mendes", "concluido"),
    (0, "16:00", 30, "Carlos Eduardo Souza", "Barba", "Diego Matos", "concluido"),
    (1, "08:30", 45, "Ana Paula Souza", "Escova + Tratamento", "Bianca Rocha", "concluido"),
    (1, "10:30", 90, "Bianca Rocha", "Coloração", "Juliana Reis", "confirmado"),
    (1, "13:30", 120, "Juliana Reis Melo", "Mechas + Corte", "Juliana Reis", "confirmado"),
    (1, "17:00", 30, "Bruno Dias", "Corte masculino", "Diego Matos", "agendado"),
    (2, "09:00", 60, "Bruno Dias", "Corte + Barba", "Carlos Mendes", "confirmado"),
    (2, "11:00", 60, "Larissa Melo", "Hidratação", "Bianca Rocha", "confirmado"),
    (2, "14:30", 90, "Sofia Nunes", "Coloração", "Juliana Reis", "agendado"),
    (2, "16:30", 30, "Pedro Henrique Dias", "Barba", "Diego Matos", "agendado"),
    (3, "08:00", 30, "Pedro Henrique Dias", "Corte masculino", "Carlos Mendes", "confirmado"),
    (3, "10:00", 45, "Renata Lima", "Escova + Tratamento", "Bianca Rocha", "confirmado"),
    (3, "13:30", 30, "Sofia Nunes", "Corte infantil", "Diego Matos", "agendado"),
    (3, "15:00", 120, "Renata Lima", "Mechas + Corte", "Juliana Reis", "agendado"),
    (4, "09:00", 90, "Marina Alves Costa", "Coloração", "Juliana Reis", "agendado"),
    (4, "11:00", 60, "Ana Paula Souza", "Corte + Barba", "Carlos Mendes", "agendado"),
    (4, "13:00", 30, "Larissa Melo", "Barba", "Diego Matos", "agendado"),
    (4, "15:00", 45, "Renata Lima", "Escova + Tratamento", "Bianca Rocha", "agendado"),
    (5, "08:30", 60, "João Pedro Alves", "Corte + Barba", "Carlos Mendes", "agendado"),
    (5, "10:00", 30, "Sofia Nunes", "Corte infantil", "Diego Matos", "agendado"),
    (5, "11:30", 45, "Bianca Rocha", "Escova + Tratamento", "Bianca Rocha", "agendado"),
    (5, "13:00", 90, "Juliana Reis Melo", "Coloração", "Juliana Reis", "agendado"),
    (5, "15:00", 30, "Carlos Eduardo Souza", "Corte masculino", "Diego Matos", "agendado"),
]


def base_vazia(bd: Banco | None = None) -> bool:
    bd = bd or banco_padrao
    return int(bd.escalar("SELECT COUNT(*) FROM clientes")) == 0


def popular_demo(bd: Banco | None = None, forcar: bool = False) -> bool:
    """Cria profissionais, serviços, clientes e uma semana de agendamentos."""
    bd = bd or banco_padrao
    if not forcar and not base_vazia(bd):
        return False

    ids_prof: dict[str, int] = {}
    for nome, cargo, cor, comissao, comissao_produto in PROFISSIONAIS:
        if bd.consultar_um("SELECT 1 FROM profissionais WHERE nome=?", (nome,)) is None:
            ids_prof[nome] = int(bd.executar(
                """INSERT INTO profissionais (nome, cargo, cor, comissao_pct, comissao_produtos_pct)
                   VALUES (?,?,?,?,?)""", (nome, cargo, cor, comissao, comissao_produto)))
        else:
            ids_prof[nome] = int(bd.consultar_um(
                "SELECT id FROM profissionais WHERE nome=?", (nome,))["id"])

    ids_srv: dict[str, int] = {}
    for nome, dur, preco, cor in SERVICOS:
        if bd.consultar_um("SELECT 1 FROM servicos WHERE nome=?", (nome,)) is None:
            ids_srv[nome] = int(bd.executar(
                """INSERT INTO servicos (nome, duracao_min, preco, cor) VALUES (?,?,?,?)""",
                (nome, dur, preco, cor)))
        else:
            ids_srv[nome] = int(bd.consultar_um(
                "SELECT id FROM servicos WHERE nome=?", (nome,))["id"])

    ids_cli: dict[str, int] = {}
    for nome, tel, mail, nasc, tags in CLIENTES:
        if bd.consultar_um("SELECT 1 FROM clientes WHERE nome=?", (nome,)) is None:
            ids_cli[nome] = int(bd.executar(
                """INSERT INTO clientes (nome, telefone, email, nascimento, tags)
                   VALUES (?,?,?,?,?)""", (nome, tel, mail, nasc, tags)))
        else:
            ids_cli[nome] = int(bd.consultar_um(
                "SELECT id FROM clientes WHERE nome=?", (nome,))["id"])

    hoje = date.today()
    segunda = hoje - timedelta(days=hoje.weekday())
    for dia_sem, hora, dur, cliente, servico, prof, status in GRADE:
        dia = segunda + timedelta(days=dia_sem)
        inicio = datetime.combine(dia, time(int(hora[:2]), int(hora[3:])))
        fim = inicio + timedelta(minutes=dur)
        existe = bd.consultar_um(
            "SELECT 1 FROM agendamentos WHERE profissional_id=? AND inicio=?",
            (ids_prof[prof], dt_iso(inicio)))
        if existe:
            continue
        preco = next(p for n, d, p, c in SERVICOS if n == servico)
        bd.executar(
            """INSERT INTO agendamentos
                   (cliente_id, profissional_id, servico_id, inicio, fim, duracao_min,
                    valor, status, observacoes)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (ids_cli[cliente], ids_prof[prof], ids_srv[servico], dt_iso(inicio), dt_iso(fim),
             dur, preco, status, ""))

    # pagamentos e despesas do mês corrente (para o financeiro e relatórios)
    if int(bd.escalar("SELECT COUNT(*) FROM pagamentos")) == 0:
        for i in range(6):
            mes = hoje.replace(day=1) - timedelta(days=30 * i)
            base = mes.replace(day=min(5, 28))
            for forma, valor in (("Pix", 4200.0), ("Cartão de crédito", 2600.0), ("Dinheiro", 900.0)):
                bd.executar(
                    """INSERT INTO pagamentos (descricao, valor, forma, tipo, data, status)
                       VALUES (?,?,?, 'final', ?, 'recebido')""",
                    (f"Recebimentos {forma}", valor * (1 - i * 0.06), forma, base.isoformat()))
        bd.executar(
            """INSERT INTO pagamentos (descricao, valor, forma, tipo, data, status)
               VALUES ('Sinal de coloração', 63.00, 'Pix', 'sinal', ?, 'pendente')""",
            (hoje.isoformat(),))

    if int(bd.escalar("SELECT COUNT(*) FROM despesas")) == 0:
        despesas = [
            ("Compra de produtos", "Insumos", 380.0),
            ("Conta de energia", "Fixo", 420.0),
            ("Aluguel do espaço", "Aluguel", 2400.0),
            ("Anúncios locais", "Marketing", 300.0),
            ("Materiais de coloração", "Insumos", 620.0),
            ("Contador", "Impostos", 280.0),
        ]
        for i, (desc, cat, valor) in enumerate(despesas):
            dia = hoje.replace(day=min(1 + i * 4, 28))
            bd.executar(
                "INSERT INTO despesas (descricao, categoria, valor, data) VALUES (?,?,?,?)",
                (desc, cat, valor, dia.isoformat()))

    # produtos de exemplo (o estoque entra como movimentação auditável)
    from app.db.repositories import ProdutoRepo
    from app.domain.models import Produto

    if int(bd.escalar("SELECT COUNT(*) FROM produtos")) == 0:
        repo_produtos = ProdutoRepo(bd)
        for nome, categoria, custo, venda, estoque, minimo in PRODUTOS:
            repo_produtos.salvar(Produto(
                nome=nome, categoria=categoria, preco_custo=custo, preco_venda=venda,
                estoque=estoque, estoque_minimo=minimo, unidade="un"))

    # algumas vendas de produto para o PDV e os relatórios já terem conteúdo
    from app.db.repositories import VendaRepo
    from app.domain.models import Venda, VendaItem

    if int(bd.escalar("SELECT COUNT(*) FROM vendas")) == 0:
        repo_vendas = VendaRepo(bd)
        catalogo = {p.nome: p for p in ProdutoRepo(bd).listar()}
        # a primeira venda fica ligada a um atendimento concluído, para a comissão
        # de produtos aparecer já na primeira execução
        atendimento = bd.consultar_um(
            "SELECT id, cliente_id FROM agendamentos WHERE status='concluido' "
            "ORDER BY inicio LIMIT 1")
        combinacoes = [
            (0, "Pix", [("Pomada modeladora 120g", 2)]),
            (0, "Cartão de crédito", [("Shampoo profissional 300ml", 1),
                                      ("Óleo para barba 30ml", 1)]),
            (3, "Dinheiro", [("Pomada modeladora 120g", 1)]),
            (6, "Pix", [("Shampoo profissional 300ml", 2)]),
        ]
        for posicao, (deslocamento, forma, itens) in enumerate(combinacoes):
            dia = hoje - timedelta(days=deslocamento)
            linhas = []
            for nome_produto, quantidade in itens:
                produto = catalogo[nome_produto]
                linhas.append(VendaItem(produto_id=produto.id, descricao=produto.nome,
                                        quantidade=quantidade,
                                        preco_unitario=float(produto.preco_venda)))
            vinculo = atendimento if (posicao == 0 and atendimento) else None
            try:
                repo_vendas.registrar(
                    Venda(data=dia.isoformat(), forma_pagamento=forma,
                          agendamento_id=int(vinculo["id"]) if vinculo else None,
                          cliente_id=(int(vinculo["cliente_id"]) if vinculo
                                      else ids_cli.get("Marina Alves Costa"))), linhas)
            except ValueError:
                continue

    # produto com controle de validade e lotes (um vencido, um vencendo, um folgado)
    from app.services import lotes as servico_lotes

    if int(bd.escalar("SELECT COUNT(*) FROM produto_lotes")) == 0:
        alvo = ProdutoRepo(bd).por_nome("Máscara de hidratação 250g")
        if alvo:
            bd.executar("UPDATE produtos SET estoque=0, controla_validade=1 WHERE id=?",
                        (alvo.id,))
            bd.executar("DELETE FROM estoque_movimentos WHERE produto_id=?", (alvo.id,))
            servico_lotes.entrada(bd, int(alvo.id), 4, "L-2401",
                                  (hoje - timedelta(days=5)).isoformat(),
                                  "Compra do fornecedor (lote vencido)")
            servico_lotes.entrada(bd, int(alvo.id), 10, "L-2402",
                                  (hoje + timedelta(days=15)).isoformat(),
                                  "Compra do fornecedor")
            servico_lotes.entrada(bd, int(alvo.id), 8, "L-2403",
                                  (hoje + timedelta(days=180)).isoformat(),
                                  "Compra do fornecedor")

    # kits e combos de exemplo (preço próprio, abaixo da soma dos itens)
    from app.db.repositories import KitRepo
    from app.domain.models import Kit, KitItem

    if int(bd.escalar("SELECT COUNT(*) FROM kits")) == 0:
        catalogo = {p.nome: p for p in ProdutoRepo(bd).listar()}
        combos = [
            ("Kit barba completa", 70.0, "#2563EB",
             [("Pomada modeladora 120g", 1), ("Óleo para barba 30ml", 1)]),
            ("Kit hidratação", 110.0, "#0E8C99",
             [("Shampoo profissional 300ml", 1), ("Máscara de hidratação 250g", 1)]),
        ]
        for nome, preco, cor, componentes in combos:
            itens = [KitItem(produto_id=catalogo[nome_produto].id, quantidade=quantidade)
                     for nome_produto, quantidade in componentes if nome_produto in catalogo]
            if len(itens) == len(componentes):
                KitRepo(bd).salvar(Kit(nome=nome, preco=preco, cor=cor,
                                       descricao="Combo com preço especial", itens=itens))

    bd.executar(
        """INSERT INTO configuracoes (chave, valor) VALUES ('empresa_nome','Meu Estúdio')
           ON CONFLICT(chave) DO NOTHING""")
    return True
