# -*- coding: utf-8 -*-
"""Modelos de domínio (dataclasses) e conversão a partir das linhas do SQLite."""
from __future__ import annotations

import sqlite3
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from typing import Any, Mapping

FMT_DT = "%Y-%m-%d %H:%M"


def para_dt(valor: Any) -> datetime | None:
    if valor in (None, ""):
        return None
    if isinstance(valor, datetime):
        return valor
    texto = str(valor).strip().replace("T", " ")
    for fmt in (FMT_DT, "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(texto, fmt)
        except ValueError:
            continue
    return None


def para_data(valor: Any) -> date | None:
    d = para_dt(valor)
    return d.date() if d else None


def dt_iso(d: datetime | None) -> str:
    return d.strftime(FMT_DT) if d else ""


def de_row(cls, linha: Mapping[str, Any] | sqlite3.Row | None):
    """Cria a dataclass a partir de uma linha, ignorando colunas extras."""
    if linha is None:
        return None
    campos = {f for f in cls.__dataclass_fields__}
    dados = {k: linha[k] for k in linha.keys() if k in campos}
    return cls(**dados)


# --------------------------------------------------------------------- clientes
@dataclass
class Cliente:
    id: int | None = None
    nome: str = ""
    telefone: str = ""
    email: str = ""
    nascimento: str = ""
    documento: str = ""
    endereco: str = ""
    observacoes: str = ""
    tags: str = ""
    ativo: int = 1
    criado_em: str = ""
    atualizado_em: str = ""

    @property
    def iniciais(self) -> str:
        partes = [p for p in self.nome.split() if p]
        return "".join(p[0] for p in partes[:2]).upper() or "?"

    @property
    def primeiro_nome(self) -> str:
        return self.nome.split()[0] if self.nome else ""

    @classmethod
    def de_row(cls, linha) -> "Cliente | None":
        return de_row(cls, linha)


# ---------------------------------------------------------------- profissionais
@dataclass
class Profissional:
    id: int | None = None
    nome: str = ""
    cargo: str = ""
    telefone: str = ""
    email: str = ""
    cor: str = "#2563EB"
    comissao_pct: float = 0.0
    comissao_produtos_pct: float = 0.0
    ativo: int = 1
    criado_em: str = ""

    @property
    def iniciais(self) -> str:
        return "".join(p[0] for p in self.nome.split()[:2]).upper() or "?"

    @classmethod
    def de_row(cls, linha) -> "Profissional | None":
        return de_row(cls, linha)


# --------------------------------------------------------------------- serviços
@dataclass
class Servico:
    id: int | None = None
    nome: str = ""
    descricao: str = ""
    duracao_min: int = 30
    preco: float = 0.0
    cor: str = "#2563EB"
    ativo: int = 1
    criado_em: str = ""

    @classmethod
    def de_row(cls, linha) -> "Servico | None":
        return de_row(cls, linha)


# ----------------------------------------------------------------- agendamentos
@dataclass
class Agendamento:
    id: int | None = None
    cliente_id: int = 0
    profissional_id: int = 0
    servico_id: int | None = None
    inicio: str = ""
    fim: str = ""
    duracao_min: int = 30
    valor: float = 0.0
    desconto: float = 0.0
    status: str = "agendado"
    origem: str = "interno"
    observacoes: str = ""
    lembrete_enviado: int = 0
    criado_em: str = ""
    atualizado_em: str = ""
    sync_status: str = "pendente"
    sync_id_externo: str | None = None
    # campos vindos da visão (não persistidos diretamente)
    cliente_nome: str = ""
    cliente_telefone: str = ""
    profissional_nome: str = ""
    profissional_cor: str = "#2563EB"
    servico_nome: str = ""
    servico_cor: str = "#2563EB"

    @property
    def inicio_dt(self) -> datetime | None:
        return para_dt(self.inicio)

    @property
    def fim_dt(self) -> datetime | None:
        return para_dt(self.fim)

    @property
    def valor_liquido(self) -> float:
        return round(max(0.0, self.valor - self.desconto), 2)

    @property
    def iniciais(self) -> str:
        return "".join(p[0] for p in self.cliente_nome.split()[:2]).upper() or "?"

    @classmethod
    def de_row(cls, linha) -> "Agendamento | None":
        return de_row(cls, linha)


# --------------------------------------------------------------------- finanças
@dataclass
class Pagamento:
    id: int | None = None
    agendamento_id: int | None = None
    venda_id: int | None = None
    descricao: str = ""
    valor: float = 0.0
    forma: str = "Pix"
    tipo: str = "sinal"
    data: str = ""
    status: str = "recebido"
    criado_em: str = ""

    @classmethod
    def de_row(cls, linha) -> "Pagamento | None":
        return de_row(cls, linha)


@dataclass
class Despesa:
    id: int | None = None
    descricao: str = ""
    categoria: str = "Outros"
    valor: float = 0.0
    data: str = ""
    recorrente: int = 0
    criado_em: str = ""

    @classmethod
    def de_row(cls, linha) -> "Despesa | None":
        return de_row(cls, linha)


# ------------------------------------------------------- horários e bloqueios
@dataclass
class HorarioFuncionamento:
    id: int | None = None
    dia_semana: int = 0
    abre: str = "08:00"
    fecha: str = "19:00"
    intervalo_i: str | None = "12:00"
    intervalo_f: str | None = "13:00"
    ativo: int = 1

    @classmethod
    def de_row(cls, linha) -> "HorarioFuncionamento | None":
        return de_row(cls, linha)


@dataclass
class Bloqueio:
    id: int | None = None
    profissional_id: int | None = None
    inicio: str = ""
    fim: str = ""
    motivo: str = "Bloqueio"
    criado_em: str = ""

    @classmethod
    def de_row(cls, linha) -> "Bloqueio | None":
        return de_row(cls, linha)


@dataclass
class ResumoFinanceiro:
    receita: float = 0.0
    recebido: float = 0.0
    pendente: float = 0.0
    despesas: float = 0.0
    ticket_medio: float = 0.0
    atendimentos: int = 0
    receita_servicos: float = 0.0
    receita_produtos: float = 0.0
    custo_produtos: float = 0.0
    vendas: int = 0

    @property
    def lucro(self) -> float:
        return round(self.receita - self.despesas - self.custo_produtos, 2)

    @property
    def margem(self) -> float:
        return round((self.lucro / self.receita) * 100, 1) if self.receita else 0.0

    def como_dict(self) -> dict[str, Any]:
        return asdict(self)


# --------------------------------------------------------------------- produtos
@dataclass
class Produto:
    id: int | None = None
    nome: str = ""
    categoria: str = "Geral"
    sku: str = ""
    unidade: str = "un"
    preco_custo: float = 0.0
    preco_venda: float = 0.0
    estoque: float = 0.0
    estoque_minimo: float = 0.0
    controla_validade: int = 0
    ativo: int = 1
    observacoes: str = ""
    criado_em: str = ""
    atualizado_em: str = ""
    # campos calculados pela visão de estoque
    situacao: str = ""
    margem: float = 0.0
    vendidos: float = 0.0
    proxima_validade: str = ""
    estoque_vencido: float = 0.0

    @property
    def precisa_repor(self) -> bool:
        return self.estoque <= self.estoque_minimo

    @property
    def margem_pct(self) -> float:
        return round((self.margem / self.preco_venda) * 100, 1) if self.preco_venda else 0.0

    @property
    def controla_lote(self) -> bool:
        return bool(self.controla_validade)

    @classmethod
    def de_row(cls, linha) -> "Produto | None":
        return de_row(cls, linha)


@dataclass
class ProdutoLote:
    id: int | None = None
    produto_id: int = 0
    lote: str = ""
    validade: str = ""
    quantidade: float = 0.0
    criado_em: str = ""
    atualizado_em: str = ""
    produto_nome: str = ""

    @property
    def validade_dt(self):
        return para_data(self.validade)

    def dias_para_vencer(self, referencia: date | None = None) -> int | None:
        """Dias até o vencimento (negativo quando já venceu); None se não tem validade."""
        vencimento = self.validade_dt
        if vencimento is None:
            return None
        return (vencimento - (referencia or date.today())).days

    def situacao(self, referencia: date | None = None, alerta_dias: int = 30) -> str:
        dias = self.dias_para_vencer(referencia)
        if dias is None:
            return "sem validade"
        if dias < 0:
            return "vencido"
        if dias <= alerta_dias:
            return "vence em breve"
        return "ok"

    @classmethod
    def de_row(cls, linha) -> "ProdutoLote | None":
        return de_row(cls, linha)


@dataclass
class VendaItem:
    id: int | None = None
    venda_id: int | None = None
    produto_id: int | None = None
    kit_id: int | None = None
    descricao: str = ""
    quantidade: float = 1.0
    preco_unitario: float = 0.0
    desconto: float = 0.0

    @property
    def subtotal(self) -> float:
        return round(max(0.0, (self.quantidade * self.preco_unitario) - self.desconto), 2)

    @property
    def eh_kit(self) -> bool:
        return bool(self.kit_id)

    @classmethod
    def de_row(cls, linha) -> "VendaItem | None":
        return de_row(cls, linha)


@dataclass
class KitItem:
    id: int | None = None
    kit_id: int | None = None
    produto_id: int = 0
    quantidade: float = 1.0
    produto_nome: str = ""
    unidade: str = "un"
    preco_custo: float = 0.0
    preco_venda: float = 0.0
    disponivel: float = 0.0

    @property
    def custo_total(self) -> float:
        return round(self.quantidade * self.preco_custo, 2)

    @classmethod
    def de_row(cls, linha) -> "KitItem | None":
        return de_row(cls, linha)


@dataclass
class Kit:
    id: int | None = None
    nome: str = ""
    descricao: str = ""
    preco: float = 0.0
    cor: str = "#6D4AFF"
    ativo: int = 1
    criado_em: str = ""
    componentes: int = 0
    custo: float = 0.0
    margem: float = 0.0
    preco_avulso: float = 0.0
    itens: list[KitItem] = field(default_factory=list)

    @property
    def margem_pct(self) -> float:
        return round((self.margem / self.preco) * 100, 1) if self.preco else 0.0

    @property
    def economia(self) -> float:
        """Quanto o cliente economiza comprando o kit em vez dos itens separados."""
        return round(max(0.0, self.preco_avulso - self.preco), 2)

    @property
    def quantos_disponiveis(self) -> int:
        """Quantos kits o estoque atual permite montar."""
        if not self.itens:
            return 0
        possiveis = [int(item.disponivel // item.quantidade) for item in self.itens
                     if item.quantidade > 0]
        return max(0, min(possiveis)) if possiveis else 0

    @classmethod
    def de_row(cls, linha) -> "Kit | None":
        return de_row(cls, linha)


@dataclass
class Venda:
    id: int | None = None
    agendamento_id: int | None = None
    cliente_id: int | None = None
    data: str = ""
    subtotal: float = 0.0
    desconto: float = 0.0
    total: float = 0.0
    troco: float = 0.0
    forma_pagamento: str = "Pix"
    status: str = "recebido"
    observacoes: str = ""
    criado_em: str = ""
    cliente_nome: str = ""
    itens: list[VendaItem] = field(default_factory=list)

    @classmethod
    def de_row(cls, linha) -> "Venda | None":
        return de_row(cls, linha)


@dataclass
class MovimentoEstoque:
    id: int | None = None
    produto_id: int = 0
    tipo: str = "entrada"       # entrada|saida|ajuste
    quantidade: float = 0.0
    saldo_apos: float = 0.0
    motivo: str = ""
    venda_id: int | None = None
    usuario: str = "sistema"
    criado_em: str = ""
    produto_nome: str = ""
    lote_id: int | None = None
    lote: str = ""
    validade: str = ""

    @classmethod
    def de_row(cls, linha) -> "MovimentoEstoque | None":
        return de_row(cls, linha)
