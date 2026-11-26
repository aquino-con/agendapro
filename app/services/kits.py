# -*- coding: utf-8 -*-
"""Kits e combos: composição, disponibilidade e baixa dos componentes.

Regras acordadas:

* o kit é um item vendável com **preço próprio** (não é a soma dos componentes);
* vender o kit dá baixa no estoque **dos componentes**, respeitando lote/FEFO
  quando o componente controla validade;
* se faltar qualquer componente, a venda é **recusada** indicando qual item faltou;
* a composição nunca é excluída por engano: produto que faz parte de kit ativo não
  pode ser apagado (o banco bloqueia por chave estrangeira).
"""
from __future__ import annotations

from app.db.connection import Banco, banco as banco_padrao
from app.db.repositories import EstoqueRepo, KitRepo
from app.domain.models import Kit, KitItem

TOLERANCIA = 1e-9


def disponiveis(bd: Banco | None = None, kit_id: int = 0) -> int:
    """Quantos kits o estoque atual permite montar (o menor componente manda)."""
    bd = bd or banco_padrao
    kit = KitRepo(bd).obter(kit_id)
    return kit.quantos_disponiveis if kit else 0


def analisar(bd: Banco | None = None, kit_id: int = 0,
             quantidade: float = 1.0) -> dict:
    """Confere se há componentes suficientes para montar a quantidade pedida."""
    bd = bd or banco_padrao
    kit = KitRepo(bd).obter(kit_id)
    if kit is None:
        return {"ok": False, "kit": None, "faltantes": [],
                "mensagem": "Kit não encontrado."}
    if not kit.itens:
        return {"ok": False, "kit": kit, "faltantes": [],
                "mensagem": f"O kit {kit.nome} não tem componentes cadastrados."}
    faltantes = []
    for item in kit.itens:
        necessario = round(float(item.quantidade) * float(quantidade), 3)
        if float(item.disponivel) + TOLERANCIA < necessario:
            faltantes.append({
                "produto": item.produto_nome,
                "necessario": necessario,
                "disponivel": float(item.disponivel),
                "unidade": item.unidade,
            })
    mensagem = ""
    if faltantes:
        mensagem = f"Kit {kit.nome}: " + "; ".join(
            f"{f['produto']} precisa de {f['necessario']:g} e há {f['disponivel']:g}"
            for f in faltantes)
    return {"ok": not faltantes, "kit": kit, "faltantes": faltantes, "mensagem": mensagem}


def baixar_estoque(bd: Banco | None = None, kit_id: int = 0, quantidade: float = 1.0,
                   venda_id: int | None = None, usuario: str = "sistema",
                   conn=None) -> list[dict]:
    """Baixa os componentes do kit. Levanta ValueError se algum faltar."""
    bd = bd or banco_padrao
    conferencia = analisar(bd, kit_id, quantidade)
    if not conferencia["ok"]:
        raise ValueError(conferencia["mensagem"] or "Componentes insuficientes para o kit.")
    kit: Kit = conferencia["kit"]
    if conn is not None:
        return _baixar(bd, kit, quantidade, venda_id, usuario, conn)
    with bd.transacao() as conexao:
        return _baixar(bd, kit, quantidade, venda_id, usuario, conexao)


def _baixar(bd: Banco, kit: Kit, quantidade: float, venda_id: int | None,
            usuario: str, conexao) -> list[dict]:
    usados: list[dict] = []
    for item in kit.itens:
        necessario = round(float(item.quantidade) * float(quantidade), 3)
        if necessario <= 0:
            continue
        EstoqueRepo(bd).movimentar(
            int(item.produto_id), "saida", necessario,
            f"Kit {kit.nome}" + (f" · venda #{venda_id}" if venda_id else ""),
            usuario, venda_id, conexao)
        usados.append({"produto_id": int(item.produto_id),
                       "produto": item.produto_nome, "quantidade": necessario})
    return usados


def devolver_estoque(bd: Banco | None = None, kit_id: int = 0, quantidade: float = 1.0,
                     venda_id: int | None = None, usuario: str = "sistema",
                     motivo: str = "Devolução de kit", conn=None) -> float:
    """Devolve os componentes de um kit ao estoque (cancelamento/edição de venda).

    Quando a venda é informada, a devolução usa os movimentos dela — voltando ao
    lote de origem. Sem a venda, devolve pelo cadastro do kit (sem lote).
    """
    bd = bd or banco_padrao()
    if venda_id:
        return EstoqueRepo(bd).devolver_venda(venda_id, usuario, motivo, conn)

    kit = KitRepo(bd).obter(kit_id)
    if kit is None:
        raise ValueError("Kit não encontrado.")

    def _aplicar(conexao) -> float:
        total = 0.0
        for item in kit.itens:
            devolver = round(float(item.quantidade) * float(quantidade), 3)
            if devolver <= 0:
                continue
            EstoqueRepo(bd).movimentar(int(item.produto_id), "entrada", devolver,
                                       f"{motivo} — kit {kit.nome}", usuario, None, conexao)
            total += devolver
        return round(total, 3)

    if conn is not None:
        return _aplicar(conn)
    with bd.transacao() as conexao:
        return _aplicar(conexao)


def custo(bd: Banco | None = None, kit_id: int = 0) -> float:
    """Custo do kit (soma do custo dos componentes)."""
    bd = bd or banco_padrao
    return round(float(bd.escalar(
        """SELECT COALESCE(SUM(ki.quantidade * p.preco_custo),0)
             FROM kit_itens ki JOIN produtos p ON p.id = ki.produto_id
            WHERE ki.kit_id = ?""", (kit_id,), 0.0)), 2)


def itens_do_kit(itens_venda: list) -> list:
    return [item for item in itens_venda if item.eh_kit]


def novos_itens(kit: Kit, quantidade: float = 1.0) -> KitItem:
    return KitItem(kit_id=kit.id, quantidade=quantidade)
