# -*- coding: utf-8 -*-
"""Utilitário de manutenção: remove um bloco final de um arquivo pelo marcador."""
import ast
import pathlib
import sys

caminho = pathlib.Path(sys.argv[1])
marcador = sys.argv[2]

linhas = caminho.read_text(encoding="utf-8").splitlines(keepends=True)
indices = [i for i, linha in enumerate(linhas) if linha.startswith(marcador)]
if not indices:
    raise SystemExit("marcador não encontrado")

novo = "".join(linhas[:indices[0]]).rstrip() + "\n"
ast.parse(novo)
caminho.write_text(novo, encoding="utf-8")
print(f"{caminho}: cortado na linha {indices[0]} -> {len(novo.splitlines())} linhas")
