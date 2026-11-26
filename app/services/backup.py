# -*- coding: utf-8 -*-
"""Backup local do banco: criação, listagem, restauração e limpeza."""
from __future__ import annotations

import shutil
from datetime import datetime, timedelta
from pathlib import Path

from app import config
from app.db.connection import Banco, banco as banco_padrao


def fazer_backup(bd: Banco | None = None, destino: Path | None = None, prefixo: str = "agenda") -> Path:
    """Gera um backup consistente (API de backup do SQLite).

    Se já existir um arquivo com o mesmo carimbo de tempo, acrescenta um sufixo
    numérico — assim dois backups no mesmo segundo não se sobrescrevem.
    """
    bd = bd or banco_padrao
    config.garantir_pastas()
    if destino is None:
        carimbo = datetime.now().strftime("%Y%m%d_%H%M%S")
        destino = config.BACKUP_DIR / f"{prefixo}_{carimbo}.db"
    destino = Path(destino)
    if destino.exists():
        contador = 1
        while destino.exists():
            contador += 1
            destino = destino.with_name(f"{destino.stem}_{contador}{destino.suffix}")
    return bd.backup(destino)


def listar_backups() -> list[dict[str, object]]:
    config.garantir_pastas()
    itens: list[dict[str, object]] = []
    for arquivo in sorted(config.BACKUP_DIR.glob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True):
        stat = arquivo.stat()
        itens.append({
            "caminho": arquivo,
            "nome": arquivo.name,
            "tamanho_mb": round(stat.st_size / (1024 * 1024), 2),
            "modificado": datetime.fromtimestamp(stat.st_mtime),
        })
    return itens


def restaurar(origem: Path | str, bd: Banco | None = None) -> None:
    bd = bd or banco_padrao
    bd.restaurar(Path(origem))


def limpar_antigos(dias: int = 30, bd: Banco | None = None) -> int:
    """Remove backups mais antigos que o prazo e devolve quantos foram apagados."""
    limite = datetime.now() - timedelta(days=dias)
    removidos = 0
    for item in listar_backups():
        if item["modificado"] < limite:  # type: ignore[operator]
            try:
                Path(item["caminho"]).unlink()  # type: ignore[arg-type]
                removidos += 1
            except OSError:
                pass
    return removidos


def exportar_csv(linhas: list[dict[str, object]], destino: Path | str, colunas: list[str] | None = None) -> Path:
    """Exporta resultados de consulta para CSV compatível com Excel (pt-BR)."""
    import csv

    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    colunas = colunas or (list(linhas[0].keys()) if linhas else [])
    with destino.open("w", newline="", encoding="utf-8-sig") as fh:
        escritor = csv.DictWriter(fh, fieldnames=colunas, delimiter=";")
        escritor.writeheader()
        for linha in linhas:
            escritor.writerow({c: linha.get(c, "") for c in colunas})
    return destino


def exportar_banco(destino: Path | str, bd: Banco | None = None) -> Path:
    """Cópia do arquivo .db para levar em pendrive ou nuvem."""
    bd = bd or banco_padrao
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    bd.fechar()
    shutil.copy2(bd.caminho, destino)
    bd.abrir()
    return destino
