# -*- coding: utf-8 -*-
"""Lote e validade: entrada por lote, consumo FEFO e bloqueio de vencidos.

Regras acordadas:

* o controle é **opcional por produto** (`produtos.controla_validade`); quem não
  controla continua com saldo único, como sempre foi;
* a saída consome **FEFO** — primeiro o lote que vence antes; lotes sem validade
  ficam por último;
* **venda de lote vencido é bloqueada**, sem autorização: o operador precisa dar
  baixa (perda) ou ajustar o estoque;
* `produtos.estoque` segue sendo o total físico (soma dos lotes), atualizado em
  cada movimento — a soma é conferida por teste.
"""
from __future__ import annotations

from datetime import date, timedelta

from app.db.connection import Banco, banco as banco_padrao
from app.domain.models import Produto, ProdutoLote, para_data

TOLERANCIA = 1e-9


def _agora() -> str:
    from datetime import datetime

    return datetime.now().strftime("%Y-%m-%d %H:%M")


def controla_lote(produto: Produto | None) -> bool:
    return bool(produto and produto.controla_validade)


def _vencido(validade: str, referencia: date | None = None) -> bool:
    vencimento = para_data(validade) if validade else None
    if vencimento is None:
        return False
    return vencimento < (referencia or date.today())


def _ordenar_fefo(linhas) -> list:
    """Ordena por validade (mais próxima primeiro); sem validade vai para o fim."""
    return sorted(linhas, key=lambda l: (1 if not l["validade"] else 0,
                                         l["validade"] or "9999-12-31",
                                         l["id"]))


# ------------------------------------------------------------------ consultas
def listar(bd: Banco | None = None, produto_id: int = 0,
           apenas_com_saldo: bool = False) -> list[ProdutoLote]:
    bd = bd or banco_padrao
    sql = """SELECT l.*, p.nome AS produto_nome
               FROM produto_lotes l JOIN produtos p ON p.id = l.produto_id
              WHERE l.produto_id = ?"""
    if apenas_com_saldo:
        sql += " AND l.quantidade > 0"
    sql += " ORDER BY CASE WHEN l.validade = '' THEN 1 ELSE 0 END, l.validade, l.id"
    return [ProdutoLote.de_row(r) for r in bd.consultar(sql, (produto_id,))]


def disponivel_valido(bd: Banco | None = None, produto_id: int = 0,
                      referencia: date | None = None) -> float:
    """Quanto pode ser vendido: lotes não vencidos (ou o saldo, se não controla lote)."""
    bd = bd or banco_padrao
    produto = _produto(bd, produto_id)
    if produto is None:
        return 0.0
    if not controla_lote(produto):
        return float(produto.estoque)
    referencia = (referencia or date.today()).isoformat()
    return round(float(bd.escalar(
        """SELECT COALESCE(SUM(quantidade),0) FROM produto_lotes
            WHERE produto_id = ? AND quantidade > 0
              AND (validade = '' OR date(validade) >= date(?))""",
        (produto_id, referencia), 0.0)), 3)


def disponivel_vencido(bd: Banco | None = None, produto_id: int = 0,
                       referencia: date | None = None) -> float:
    bd = bd or banco_padrao()
    referencia = (referencia or date.today()).isoformat()
    return round(float(bd.escalar(
        """SELECT COALESCE(SUM(quantidade),0) FROM produto_lotes
            WHERE produto_id = ? AND quantidade > 0
              AND validade <> '' AND date(validade) < date(?)""",
        (produto_id, referencia), 0.0)), 3)


def _produto(bd: Banco, produto_id: int) -> Produto | None:
    from app.db.repositories import ProdutoRepo

    return ProdutoRepo(bd).obter(produto_id)


def a_vencer(bd: Banco | None = None, dias: int = 30,
             incluir_vencidos: bool = True) -> list[ProdutoLote]:
    """Lotes com saldo que vencem nos próximos `dias` (e, opcionalmente, já vencidos)."""
    bd = bd or banco_padrao()
    limite = (date.today() + timedelta(days=max(0, dias))).isoformat()
    sql = """SELECT l.*, p.nome AS produto_nome
               FROM produto_lotes l JOIN produtos p ON p.id = l.produto_id
              WHERE l.quantidade > 0 AND l.validade <> '' AND date(l.validade) <= date(?)"""
    if not incluir_vencidos:
        sql += " AND date(l.validade) >= date('now','localtime')"
    sql += " ORDER BY l.validade, p.nome"
    return [ProdutoLote.de_row(r) for r in bd.consultar(sql, (limite,))]


def resumo_validade(bd: Banco | None = None, dias: int = 30) -> dict:
    """Totais para os alertas da tela de produtos e do painel."""
    bd = bd or banco_padrao()
    lotes = a_vencer(bd, dias)
    vencidos = [lote for lote in lotes if lote.situacao(alerta_dias=dias) == "vencido"]
    vencendo = [lote for lote in lotes if lote.situacao(alerta_dias=dias) == "vence em breve"]
    valor_vencido = 0.0
    for lote in vencidos:
        produto = _produto(bd, lote.produto_id)
        if produto:
            valor_vencido += float(produto.preco_custo) * float(lote.quantidade)
    return {
        "vencidos": len(vencidos),
        "vencendo": len(vencendo),
        "unidades_vencidas": round(sum(l.quantidade for l in vencidos), 3),
        "unidades_vencendo": round(sum(l.quantidade for l in vencendo), 3),
        "valor_vencido": round(valor_vencido, 2),
        "lotes": lotes,
    }


# ------------------------------------------------------------------ operações
def _saldo_produto(conn, produto_id: int, data_hora: str) -> float:
    total = conn.execute(
        "SELECT COALESCE(SUM(quantidade),0) AS total FROM produto_lotes WHERE produto_id = ?",
        (produto_id,)).fetchone()["total"]
    conn.execute(
        "UPDATE produtos SET estoque = ?, atualizado_em = ? WHERE id = ?",
        (round(float(total), 3), data_hora, produto_id))
    return round(float(total), 3)


def _registrar_movimento(conexao, produto_id: int, tipo: str, delta: float, saldo: float,
                         motivo: str, usuario: str, venda_id: int | None,
                         lote_id: int | None) -> None:
    conexao.execute(
        """INSERT INTO estoque_movimentos
               (produto_id, tipo, quantidade, saldo_apos, motivo, venda_id, usuario, lote_id)
           VALUES (?,?,?,?,?,?,?,?)""",
        (produto_id, tipo, delta, saldo, motivo, venda_id, usuario, lote_id))


def entrada(bd: Banco | None = None, produto_id: int = 0, quantidade: float = 0.0,
            lote: str = "", validade: str = "", motivo: str = "Entrada de estoque",
            usuario: str = "sistema", conn=None) -> float:
    """Soma quantidade a um lote (criando-o se necessário) e devolve o saldo do produto."""
    if quantidade <= 0:
        raise ValueError("A quantidade precisa ser maior que zero.")
    bd = bd or banco_padrao()
    validade = (validade or "").strip()
    if validade:
        if para_data(validade) is None:
            raise ValueError("Data de validade inválida (use AAAA-MM-DD).")
        validade = para_data(validade).isoformat()
    lote = (lote or "").strip()

    def _aplicar(conexao) -> float:
        agora = _agora()
        existente = conexao.execute(
            """SELECT id, quantidade FROM produto_lotes
                WHERE produto_id = ? AND lote = ? AND validade = ?""",
            (produto_id, lote, validade)).fetchone()
        if existente:
            conexao.execute(
                "UPDATE produto_lotes SET quantidade = quantidade + ?, atualizado_em = ? WHERE id = ?",
                (quantidade, agora, existente["id"]))
            lote_id = existente["id"]
        else:
            cursor = conexao.execute(
                """INSERT INTO produto_lotes (produto_id, lote, validade, quantidade, criado_em)
                   VALUES (?,?,?,?,?)""", (produto_id, lote, validade, quantidade, agora))
            lote_id = cursor.lastrowid
        saldo = _saldo_produto(conexao, produto_id, agora)
        _registrar_movimento(conexao, produto_id, "entrada", quantidade, saldo, motivo,
                             usuario, None, lote_id)
        return saldo

    if conn is not None:
        return _aplicar(conn)
    with bd.transacao() as conexao:
        return _aplicar(conexao)


def consumir(bd: Banco | None = None, produto_id: int = 0, quantidade: float = 0.0,
             motivo: str = "Venda", usuario: str = "sistema", venda_id: int | None = None,
             conn=None, referencia: date | None = None) -> list[dict]:
    """Baixa a quantidade consumindo FEFO. Devolve os lotes usados.

    Levanta ValueError quando o disponível **válido** não cobre o pedido —
    inclusive no caso em que existem unidades vencidas que não podem ser vendidas.
    """
    if quantidade <= 0:
        raise ValueError("A quantidade precisa ser maior que zero.")
    bd = bd or banco_padrao()
    referencia = referencia or date.today()

    def _aplicar(conexao) -> list[dict]:
        linhas = conexao.execute(
            """SELECT id, lote, validade, quantidade FROM produto_lotes
                WHERE produto_id = ? AND quantidade > 0""", (produto_id,)).fetchall()
        lotes = _ordenar_fefo([dict(linha) for linha in linhas])
        validos = [l for l in lotes if not _vencido(l["validade"], referencia)]
        vencidos = [l for l in lotes if _vencido(l["validade"], referencia)]
        disponivel = round(sum(l["quantidade"] for l in validos), 3)
        vencido_total = round(sum(l["quantidade"] for l in vencidos), 3)

        if quantidade > disponivel + TOLERANCIA:
            produto = _produto(bd, produto_id)
            nome = produto.nome if produto else f"produto {produto_id}"
            if vencido_total > 0 and quantidade <= disponivel + vencido_total + TOLERANCIA:
                raise ValueError(
                    f"{nome}: {vencido_total:g} un estão vencidas e não podem ser vendidas "
                    f"(disponível válido: {disponivel:g}). Dê baixa como perda ou ajuste o lote.")
            raise ValueError(
                f"{nome}: estoque válido insuficiente "
                f"(disponível {disponivel:g}, pedido {quantidade:g}).")

        usados: list[dict] = []
        restante = quantidade
        agora = _agora()
        for lote in validos:
            if restante <= TOLERANCIA:
                break
            usar = min(float(lote["quantidade"]), restante)
            if usar <= TOLERANCIA:
                continue
            conexao.execute(
                "UPDATE produto_lotes SET quantidade = quantidade - ?, atualizado_em = ? WHERE id = ?",
                (usar, agora, lote["id"]))
            usados.append({"lote": lote["lote"], "validade": lote["validade"],
                           "quantidade": round(usar, 3), "lote_id": lote["id"]})
            restante -= usar
        if restante > TOLERANCIA:
            raise ValueError("Não foi possível completar a baixa: saldo de lotes inconsistente.")

        saldo = _saldo_produto(conexao, produto_id, agora)
        for usados_lote in usados:
            _registrar_movimento(conexao, produto_id, "saida", -usados_lote["quantidade"], saldo,
                                 motivo, usuario, venda_id, usados_lote["lote_id"])
        return usados

    if conn is not None:
        return _aplicar(conn)
    with bd.transacao() as conexao:
        return _aplicar(conexao)


def ajustar(bd: Banco | None = None, produto_id: int = 0, lote_id: int = 0,
            quantidade: float = 0.0, motivo: str = "Ajuste de contagem",
            usuario: str = "sistema", conn=None) -> float:
    """Define o saldo exato de um lote (contagem física)."""
    if quantidade < 0:
        raise ValueError("A quantidade não pode ser negativa.")
    bd = bd or banco_padrao()

    def _aplicar(conexao) -> float:
        linha = conexao.execute(
            "SELECT quantidade FROM produto_lotes WHERE id = ? AND produto_id = ?",
            (lote_id, produto_id)).fetchone()
        if linha is None:
            raise ValueError("Lote não encontrado para este produto.")
        anterior = float(linha["quantidade"])
        delta = quantidade - anterior
        agora = _agora()
        conexao.execute(
            "UPDATE produto_lotes SET quantidade = ?, atualizado_em = ? WHERE id = ?",
            (quantidade, agora, lote_id))
        saldo = _saldo_produto(conexao, produto_id, agora)
        _registrar_movimento(conexao, produto_id, "ajuste", delta, saldo, motivo,
                             usuario, None, lote_id)
        return saldo

    if conn is not None:
        return _aplicar(conn)
    with bd.transacao() as conexao:
        return _aplicar(conexao)


def dar_baixa_vencidos(bd: Banco | None = None, produto_id: int = 0,
                       motivo: str = "Perda por vencimento", usuario: str = "sistema") -> dict:
    """Zera os lotes vencidos de um produto (perda), registrando em auditoria."""
    from app.db.repositories import AuditoriaRepo

    bd = bd or banco_padrao()
    vencidos = [lote for lote in listar(bd, produto_id, apenas_com_saldo=True)
                if lote.situacao() == "vencido"]
    if not vencidos:
        return {"lotes": 0, "unidades": 0.0}
    total = 0.0
    with bd.transacao() as conexao:
        for lote in vencidos:
            total += float(lote.quantidade)
            ajustar(bd, produto_id, int(lote.id), 0.0, f"{motivo} (lote {lote.lote or '—'})",
                    usuario, conn=conexao)
    AuditoriaRepo(bd).registrar(
        "estoque", produto_id, "baixa_vencidos",
        f"{len(vencidos)} lote(s), {total:g} unidade(s) — {motivo}", usuario)
    return {"lotes": len(vencidos), "unidades": round(total, 3)}


def conferir_saldo(bd: Banco | None = None, produto_id: int = 0) -> dict:
    """Compara o total gravado no produto com a soma dos lotes (auditoria de consistência)."""
    bd = bd or banco_padrao()
    produto = _produto(bd, produto_id)
    if produto is None:
        raise ValueError("Produto não encontrado.")
    soma = round(float(bd.escalar(
        "SELECT COALESCE(SUM(quantidade),0) FROM produto_lotes WHERE produto_id = ?",
        (produto_id,), 0.0)), 3)
    return {"produto": produto.nome, "estoque": float(produto.estoque), "lotes": soma,
            "confere": abs(float(produto.estoque) - soma) < 0.001}


def ativar_controle(bd: Banco | None = None, produto_id: int = 0,
                    controla: bool = True) -> None:
    """Liga/desliga o controle de validade; ao ligar, o saldo vira um lote inicial."""
    bd = bd or banco_padrao()
    produto = _produto(bd, produto_id)
    if produto is None:
        raise ValueError("Produto não encontrado.")
    with bd.transacao() as conexao:
        conexao.execute("UPDATE produtos SET controla_validade = ? WHERE id = ?",
                        (1 if controla else 0, produto_id))
        if controla:
            existentes = conexao.execute(
                "SELECT COUNT(*) AS total FROM produto_lotes WHERE produto_id = ?",
                (produto_id,)).fetchone()["total"]
            if not existentes and float(produto.estoque) > 0:
                agora = _agora()
                conexao.execute(
                    """INSERT INTO produto_lotes (produto_id, lote, validade, quantidade, criado_em)
                       VALUES (?, 'saldo inicial', '', ?, ?)""",
                    (produto_id, float(produto.estoque), agora))
