# -*- coding: utf-8 -*-
"""Conferência do banco criado pelo executável: esquema, lotes e comissões."""
import sqlite3
import sys
from pathlib import Path

caminho = Path(sys.argv[1] if len(sys.argv) > 1 else r"dist\dados\agenda.db")
conexao = sqlite3.connect(caminho)


def escalar(sql, padrao=0):
    linha = conexao.execute(sql).fetchone()
    return padrao if linha is None or linha[0] is None else linha[0]


print("arquivo            :", caminho)
print("versao do esquema  :", escalar("PRAGMA user_version"))
for nome in ("clientes", "agendamentos", "produtos", "vendas", "produto_lotes",
             "estoque_movimentos", "pagamentos", "kits", "kit_itens", "pdv_carrinhos"):
    print(f"  {nome:<20} {escalar(f'SELECT COUNT(*) FROM {nome}')} registro(s)")
print("lotes vencidos      :", escalar(
    "SELECT COUNT(*) FROM produto_lotes WHERE quantidade > 0 AND validade <> '' "
    "AND date(validade) < date('now','localtime')"))
print("lotes a vencer (30d):", escalar(
    "SELECT COUNT(*) FROM produto_lotes WHERE quantidade > 0 AND validade <> '' "
    "AND date(validade) <= date('now','localtime','+30 day')"))
print("movimentos com lote :", escalar(
    "SELECT COUNT(*) FROM estoque_movimentos WHERE lote_id IS NOT NULL"))
print("comissao de produto :", "OK" if any(
    r[1] == "comissao_produtos_pct" for r in conexao.execute("PRAGMA table_info(profissionais)"))
    else "AUSENTE")
conexao.close()
