# -*- coding: utf-8 -*-
"""Regras do PDV: configuração, busca por código, validação e autorizações.

Mantém a interface magra: a tela só desenha e chama estas funções, que são
testáveis sem abrir janela.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Iterable

from app.db.connection import Banco, banco as banco_padrao
from app.db.repositories import AuditoriaRepo, ConfigRepo, EstoqueRepo, ProdutoRepo, VendaRepo
from app.domain.models import Produto, VendaItem

# ------------------------------------------------------------------ políticas
POLITICA_BLOQUEAR = "bloquear"
POLITICA_AUTORIZAR = "autorizar"
POLITICA_PERMITIR = "permitir"
POLITICA_ENCOMENDA = "encomenda"

POLITICAS = [
    (POLITICA_AUTORIZAR, "Permitir com autorização do responsável"),
    (POLITICA_BLOQUEAR, "Bloquear a venda"),
    (POLITICA_PERMITIR, "Permitir sempre (o saldo pode ficar negativo)"),
    (POLITICA_ENCOMENDA, "Tratar como encomenda (baixa quando chegar)"),
]

CHAVE_DESCONTO = "pdv_desconto_maximo"
CHAVE_POLITICA = "pdv_politica_estoque"
CHAVE_FAVORITOS = "pdv_favoritos_qtd"
CHAVE_VALIDADE = "pdv_validade_alerta_dias"

DESCONTO_PADRAO = 20.0
FAVORITOS_PADRAO = 12
VALIDADE_PADRAO = 30


@dataclass
class ConfiguracaoPDV:
    desconto_maximo: float = DESCONTO_PADRAO
    politica_estoque: str = POLITICA_AUTORIZAR
    favoritos: int = FAVORITOS_PADRAO
    validade_dias: int = VALIDADE_PADRAO

    @property
    def rotulo_politica(self) -> str:
        return dict(POLITICAS).get(self.politica_estoque, self.politica_estoque)


@dataclass
class ResultadoValidacao:
    ok: bool = True
    exige_autorizacao: bool = False
    titulo: str = ""
    mensagem: str = ""
    detalhes: list[str] = field(default_factory=list)
    desconto_percentual: float = 0.0


def configuracao(bd: Banco | None = None) -> ConfiguracaoPDV:
    bd = bd or banco_padrao
    repo = ConfigRepo(bd)

    def numero(chave: str, padrao: float) -> float:
        try:
            return float(repo.obter(chave, str(padrao)).replace(",", "."))
        except (TypeError, ValueError):
            return padrao

    politica = repo.obter(CHAVE_POLITICA, POLITICA_AUTORIZAR)
    if politica not in dict(POLITICAS):
        politica = POLITICA_AUTORIZAR
    return ConfiguracaoPDV(
        desconto_maximo=numero(CHAVE_DESCONTO, DESCONTO_PADRAO),
        politica_estoque=politica,
        favoritos=int(numero(CHAVE_FAVORITOS, FAVORITOS_PADRAO)),
        validade_dias=int(numero(CHAVE_VALIDADE, VALIDADE_PADRAO)))


def salvar_configuracao(bd: Banco | None = None, desconto_maximo: float | None = None,
                        politica_estoque: str | None = None, favoritos: int | None = None,
                        validade_dias: int | None = None) -> None:
    repo = ConfigRepo(bd or banco_padrao)
    if desconto_maximo is not None:
        repo.definir(CHAVE_DESCONTO, f"{max(0.0, float(desconto_maximo)):.2f}")
    if politica_estoque:
        repo.definir(CHAVE_POLITICA, politica_estoque)
    if favoritos is not None:
        repo.definir(CHAVE_FAVORITOS, str(max(4, int(favoritos))))
    if validade_dias is not None:
        repo.definir(CHAVE_VALIDADE, str(max(1, int(validade_dias))))


# ------------------------------------------------------------------ busca
def buscar_por_codigo(codigo: str, bd: Banco | None = None) -> Produto | None:
    """Código de barras / SKU (leitor USB) ou nome digitado — apenas produtos."""
    tipo, item = buscar_item(codigo, bd)
    return item if tipo == "produto" else None


def buscar_item(codigo: str, bd: Banco | None = None) -> tuple[str | None, Any]:
    """Procura produto **ou kit**: devolve ('produto'|'kit', objeto) ou (None, None).

    Produto tem prioridade (código de barras é sempre de produto); o kit é
    encontrado pelo nome exato ou por um único resultado parcial.
    """
    bd = bd or banco_padrao
    codigo = (codigo or "").strip()
    if not codigo:
        return None, None
    repo = ProdutoRepo(bd)
    exato = bd.consultar_um(
        "SELECT id FROM produtos WHERE ativo=1 AND COALESCE(sku,'') <> '' "
        "AND sku = ? COLLATE NOCASE LIMIT 1", (codigo,))
    if exato:
        return "produto", repo.obter(int(exato["id"]))
    produto = repo.por_nome(codigo)
    if produto:
        return "produto", produto

    from app.db.repositories import KitRepo

    kit = KitRepo(bd).por_nome(codigo)
    if kit:
        return "kit", kit
    encontrados = repo.listar(codigo, True)
    if len(encontrados) == 1:
        return "produto", encontrados[0]
    kits = [k for k in KitRepo(bd).listar() if codigo.lower() in k.nome.lower()]
    if len(encontrados) == 0 and len(kits) == 1:
        return "kit", kits[0]
    return None, None


def favoritos(bd: Banco | None = None, limite: int | None = None) -> list[Produto]:
    """Produtos mais vendidos nos últimos 90 dias; completa com os ativos."""
    bd = bd or banco_padrao
    limite = limite or configuracao(bd).favoritos
    ranking = ProdutoRepo(bd).mais_vendidos(date.today() - timedelta(days=90), date.today(), limite)
    produtos = ProdutoRepo(bd).listar()
    por_nome = {p.nome: p for p in produtos}
    escolhidos: list[Produto] = []
    for linha in ranking:
        produto = por_nome.get(linha["nome"])
        if produto and produto not in escolhidos:
            escolhidos.append(produto)
    for produto in produtos:
        if len(escolhidos) >= limite:
            break
        if produto not in escolhidos:
            escolhidos.append(produto)
    return escolhidos[:limite]


def kits_em_destaque(bd: Banco | None = None, limite: int = 4) -> list:
    """Kits ativos com estoque para montar, para os atalhos do PDV."""
    from app.db.repositories import KitRepo

    bd = bd or banco_padrao
    kits = [kit for kit in KitRepo(bd).listar() if kit.quantos_disponiveis > 0]
    kits.sort(key=lambda k: -k.quantos_disponiveis)
    return kits[:limite]


# ------------------------------------------------------------------ validação
def analisar_itens(itens: Iterable[VendaItem], bd: Banco | None = None) -> dict[str, Any]:
    """Resume o carrinho e aponta o que impede a venda (estoque ou validade).

    Para produtos com controle de validade, o que vale é o **disponível válido**
    (lotes não vencidos); o restante fica registrado como vencido.
    """
    from app.services import kits as servico_kits
    from app.services import lotes as servico_lotes

    bd = bd or banco_padrao
    repo = ProdutoRepo(bd)
    faltantes: list[dict[str, Any]] = []
    vencidos: list[dict[str, Any]] = []
    kits_incompletos: list[dict[str, Any]] = []
    subtotal = 0.0
    custo = 0.0
    for item in itens:
        subtotal += item.subtotal
        if item.kit_id:
            conferencia = servico_kits.analisar(bd, int(item.kit_id), float(item.quantidade))
            kit = conferencia["kit"]
            if kit is not None:
                custo += float(kit.custo) * float(item.quantidade)
            if not conferencia["ok"]:
                kits_incompletos.append({
                    "kit": kit.nome if kit else "Kit",
                    "pedido": float(item.quantidade),
                    "faltantes": conferencia["faltantes"],
                    "mensagem": conferencia["mensagem"],
                })
            continue
        if not item.produto_id:
            continue
        produto = repo.obter(int(item.produto_id))
        if produto is None:
            continue
        custo += float(produto.preco_custo) * float(item.quantidade)
        pedido = float(item.quantidade)
        fisico = float(produto.estoque)
        if produto.controla_lote:
            valido = servico_lotes.disponivel_valido(bd, int(produto.id))
            vencido = float(produto.estoque_vencido or 0)
        else:
            valido, vencido = fisico, 0.0

        if pedido > fisico + 1e-9:
            faltantes.append({
                "produto": produto.nome,
                "saldo": fisico,
                "pedido": pedido,
                "restante": fisico - pedido,
                "unidade": produto.unidade,
            })
        # só é caso de validade quando o produto controla lote e o que falta
        # está justamente nas unidades vencidas
        if produto.controla_lote and pedido > valido + 1e-9:
            vencidos.append({
                "produto": produto.nome,
                "pedido": pedido,
                "valido": valido,
                "vencido": vencido,
                "unidade": produto.unidade,
                "fisico": fisico,
            })
    return {"itens": len(list(itens)), "subtotal": round(subtotal, 2),
            "custo": round(custo, 2), "faltantes": faltantes, "vencidos": vencidos,
            "kits_incompletos": kits_incompletos}


def validar(bd: Banco | None, itens: list[VendaItem], desconto: float,
            subtotal: float | None = None) -> ResultadoValidacao:
    """Decide se a venda pode ser gravada, se exige autorização ou se é recusada."""
    bd = bd or banco_padrao
    config = configuracao(bd)
    if not itens:
        return ResultadoValidacao(ok=False, titulo="Venda vazia",
                                  mensagem="Adicione pelo menos um produto à venda.")
    subtotal = subtotal if subtotal is not None else sum(i.subtotal for i in itens)
    if desconto > subtotal:
        return ResultadoValidacao(
            ok=False, titulo="Desconto inválido",
            mensagem="O desconto não pode ser maior que o subtotal da venda.")
    desconto = float(desconto or 0)
    percentual = round((desconto / subtotal) * 100, 2) if subtotal else 0.0
    analise = analisar_itens(itens, bd)
    faltantes = analise["faltantes"]
    vencidos = analise["vencidos"]
    kits_incompletos = analise.get("kits_incompletos", [])

    # kit sem componentes é bloqueio: não há como montar o combo
    if kits_incompletos:
        detalhes_kit: list[str] = []
        for item in kits_incompletos:
            for falta in item["faltantes"]:
                detalhes_kit.append(
                    f"{item['kit']}: {falta['produto']} precisa de {falta['necessario']:g} "
                    f"e há {falta['disponivel']:g} {falta['unidade']}.")
        return ResultadoValidacao(
            ok=False, exige_autorizacao=False, titulo="Kit incompleto",
            mensagem="Não há componentes suficientes para montar este kit.\n"
                     "Reponha o estoque dos itens listados para vender o combo.",
            detalhes=detalhes_kit, desconto_percentual=percentual)

    detalhes: list[str] = []
    for item in faltantes:
        detalhes.append(
            f"{item['produto']}: saldo {item['saldo']:g} {item['unidade']}, "
            f"venda de {item['pedido']:g} (ficaria {item['restante']:g}).")

    # lote vencido é bloqueio fixo, sem autorização
    if vencidos:
        avisos = []
        for item in vencidos:
            if item["vencido"] > 0:
                avisos.append(f"{item['produto']}: {item['vencido']:g} {item['unidade']} "
                              f"vencidas — disponível válido {item['valido']:g}.")
            else:
                avisos.append(f"{item['produto']}: disponível válido {item['valido']:g} "
                              f"{item['unidade']} para um pedido de {item['pedido']:g}.")
        return ResultadoValidacao(
            ok=False, exige_autorizacao=False, titulo="Produto vencido",
            mensagem="Há unidades vencidas neste pedido e elas não podem ser vendidas.\n"
                     "Dê baixa como perda (Produtos → Lotes e validade) ou ajuste o lote.",
            detalhes=avisos, desconto_percentual=percentual)

    if faltantes and config.politica_estoque == POLITICA_BLOQUEAR:
        return ResultadoValidacao(
            ok=False, exige_autorizacao=False, titulo="Estoque insuficiente",
            mensagem="A venda foi bloqueada pela política de estoque configurada.\n"
                     "Reponha o estoque ou altere a política em Configurações.",
            detalhes=detalhes, desconto_percentual=percentual)

    if desconto > config.desconto_maximo:
        detalhes.insert(0, f"Desconto de {percentual:.1f}% acima do limite de "
                           f"{config.desconto_maximo:.1f}% — exige autorização.")

    exige = (desconto > config.desconto_maximo) or (
        bool(faltantes) and config.politica_estoque == POLITICA_AUTORIZAR)

    if exige:
        return ResultadoValidacao(
            ok=True, exige_autorizacao=True, titulo="Confirmação necessária",
            mensagem="Esta venda precisa da autorização do responsável.",
            detalhes=detalhes, desconto_percentual=percentual)

    if faltantes and config.politica_estoque == POLITICA_ENCOMENDA:
        detalhes.append("Itens sem estoque serão tratados como encomenda "
                        "(a baixa ocorre quando o produto chegar).")

    return ResultadoValidacao(ok=True, detalhes=detalhes, desconto_percentual=percentual)


def autorizar(bd: Banco | None, usuario: str, motivo: str, detalhes: str = "",
              desconto_percentual: float = 0.0) -> None:
    """Registra em auditoria que alguém autorizou uma venda fora do padrão."""
    AuditoriaRepo(bd or banco_padrao).registrar(
        "venda", None, "autorizacao",
        f"desconto {desconto_percentual:.1f}% | {motivo} | {detalhes}".strip(), usuario)


def cancelar_venda(bd: Banco | None, venda_id: int, motivo: str, usuario: str = "sistema") -> None:
    """Cancela a venda (devolvendo o estoque) e registra o motivo."""
    bd = bd or banco_padrao
    venda = VendaRepo(bd).obter(venda_id)
    if venda is None:
        raise ValueError("Venda não encontrada.")
    if venda.status == "cancelado":
        raise ValueError("Esta venda já está cancelada.")
    VendaRepo(bd).cancelar(venda_id, usuario)
    AuditoriaRepo(bd).registrar(
        "venda", venda_id, "cancelamento",
        f"total {venda.total:.2f} | motivo: {motivo or 'não informado'}", usuario)


def aplicar_baixa_de_estoque(bd: Banco | None, itens: list[VendaItem]) -> None:
    """Devolve ao estoque os itens de uma venda em encomenda (uso manual)."""
    bd = bd or banco_padrao
    for item in itens:
        if item.produto_id:
            EstoqueRepo(bd).movimentar(int(item.produto_id), "saida", float(item.quantidade),
                                       "Baixa de encomenda")
