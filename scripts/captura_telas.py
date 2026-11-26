# -*- coding: utf-8 -*-
"""Captura as telas reais do sistema em PNG (verificação visual automatizada).

Executa a interface no modo offscreen, percorre todas as páginas e salva o
resultado em `capturas/`. Serve para conferir o layout sem depender de olhar
a tela — e para documentar o produto.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# no modo offscreen o Qt não localiza as fontes do sistema — apontamos a pasta
if sys.platform.startswith("win") and os.path.isdir(r"C:\Windows\Fonts"):
    os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app.db import migrations  # noqa: E402
from app.db.connection import Banco  # noqa: E402
from app.services import seed  # noqa: E402
from app.ui import theme  # noqa: E402
from app.ui.main_window import JanelaPrincipal  # noqa: E402

PAGINAS = ["dashboard", "agenda", "agendamentos", "clientes", "servicos", "produtos",
           "profissionais", "financeiro", "comissoes", "relatorios", "configuracoes"]

SAIDA = RAIZ / "capturas"


def dialogos(janela) -> list[tuple[str, object]]:
    """Diálogos principais, na ordem em que aparecem na rotina do balcão."""
    from datetime import datetime

    from app.db.repositories import AgendamentoRepo, ProdutoRepo
    from app.ui.dialogs import (
        DialogoAgendamento, DialogoCarrinhosSuspensos, DialogoCliente,
        DialogoMovimentoEstoque, DialogoProduto,
    )
    from app.ui.kits_ui import DialogoKit, DialogoKits
    from app.ui.login import DialogoLogin
    from app.ui.pdv import DialogoFechamento, DialogoVenda, DialogoVendasDoDia

    lista: list[tuple[str, object]] = []
    lista.append(("pdv", DialogoVenda(janela)))
    lista.append(("vendas-do-dia", DialogoVendasDoDia(janela)))

    # fechamento unificado já com produto no carrinho e pagamento dividido
    proximos = AgendamentoRepo(janela.bd).proximos(datetime.now(), 1)
    if proximos:
        fechamento = DialogoFechamento(janela, int(proximos[0].id))
        produto = ProdutoRepo(janela.bd).listar()[0]
        fechamento.carrinho.adicionar_produto(int(produto.id), 2)
        fechamento._preencher_faltante()
        lista.append(("fechamento", fechamento))

    lista.extend([
        ("novo-produto", DialogoProduto(janela)),
        ("movimentar-estoque", DialogoMovimentoEstoque(janela)),
        ("kits", DialogoKits(janela)),
    ])

    # uma venda suspensa de exemplo, para o diálogo não aparecer vazio
    from app.db.repositories import CarrinhoRepo, KitRepo, ProdutoRepo
    from app.domain.models import VendaItem

    if CarrinhoRepo(janela.bd).quantidade() == 0:
        produto = ProdutoRepo(janela.bd).listar()[0]
        CarrinhoRepo(janela.bd).salvar(
            [VendaItem(produto_id=produto.id, descricao=produto.nome, quantidade=2,
                       preco_unitario=produto.preco_venda)],
            descricao="Cliente foi buscar dinheiro")
    lista.append(("vendas-suspensas", DialogoCarrinhosSuspensos(janela)))

    # formulário de um kit existente, com a composição preenchida
    kits = KitRepo(janela.bd).listar()
    if kits:
        lista.append(("kit-formulario", DialogoKit(janela, int(kits[0].id))))

    lista.extend([
        ("novo-agendamento", DialogoAgendamento(janela)),
        ("cliente", DialogoCliente(janela)),
        ("acesso", DialogoLogin(janela.bd)),
    ])
    return lista


def aguardar(aplicativo: QApplication, milissegundos: int) -> None:
    """Deixa os timers rodarem (backup do dia, sincronização) antes de capturar."""
    import time

    fim = time.monotonic() + milissegundos / 1000.0
    while time.monotonic() < fim:
        aplicativo.processEvents()
        time.sleep(0.01)


def main() -> int:
    SAIDA.mkdir(exist_ok=True)
    bd = Banco(RAIZ / "dados" / "captura.db")
    bd.caminho.unlink(missing_ok=True)
    migrations.inicializar(bd)
    seed.popular_demo(bd, forcar=True)

    aplicativo = QApplication(sys.argv)
    aplicativo.setFont(QFont("Segoe UI", 10))
    aplicativo.setStyleSheet(theme.folha_de_estilo())

    janela = JanelaPrincipal(bd, {"nome": "Marina Ribeiro", "perfil": "Administradora",
                                  "email": "marina@estudiobella.com"})
    janela.resize(1440, 900)
    janela.show()
    aguardar(aplicativo, 1500)   # deixa o agendador fazer o backup do dia
    print("barra lateral:", janela.lateral.lb_status.text().replace("●", "*"), "|",
          janela.lateral.lb_backup.text())

    for indice, chave in enumerate(PAGINAS):
        janela.trocar_pagina(chave)
        aguardar(aplicativo, 220)
        arquivo = SAIDA / f"{indice + 1:02d}-{chave}.png"
        janela.grab().save(str(arquivo))
        print("capturado:", arquivo.name)

    # diálogos (PDV, vendas, cadastros e acesso)
    janela.trocar_pagina("produtos")
    aguardar(aplicativo, 200)
    for indice, (nome, dialogo) in enumerate(dialogos(janela), start=1):
        dialogo.show()
        aguardar(aplicativo, 260)
        arquivo = SAIDA / f"d{indice:02d}-{nome}.png"
        dialogo.grab().save(str(arquivo))
        print("capturado:", arquivo.name)
        dialogo.reject()
        aguardar(aplicativo, 60)

    janela.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
