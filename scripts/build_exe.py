# -*- coding: utf-8 -*-
"""Gera o executável do AgendaPro com PyInstaller.

Uso:
    python scripts/build_exe.py            # arquivo único (AgendaPro.exe)
    python scripts/build_exe.py --onedir   # pasta com o .exe + bibliotecas (abre mais rápido)
    python scripts/build_exe.py --limpar   # apaga a pasta build/ antes de compilar
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
SEPARADOR = ";" if sys.platform.startswith("win") else ":"
NOME = "AgendaPro"


def gerar_icone() -> Path | None:
    """Cria o arquivo .ico a partir do logotipo desenhado em código."""
    destino = RAIZ / "assets" / "agenda.ico"
    destino.parent.mkdir(exist_ok=True)
    if destino.exists():
        return destino
    try:
        import os

        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        from app.ui import icons

        aplicativo = QApplication.instance() or QApplication([])
        maior = icons.logo_pixmap(256)
        if not maior.save(str(destino), "ICO"):
            maior.save(str(destino), "PNG")
            return None
        del aplicativo
        return destino
    except Exception as erro:  # noqa: BLE001
        print(f"[aviso] não foi possível gerar o ícone: {erro}")
        return None


def montar_comando(onedir: bool, limpar: bool, icone: Path | None) -> list[str]:
    comando = [
        sys.executable, "-m", "PyInstaller",
        "--name", NOME,
        "--noconfirm",
        "--windowed" if sys.platform.startswith("win") else "--noconsole",
        "--onedir" if onedir else "--onefile",
        # esquema e migrações viajam dentro do executável
        "--add-data", f"{RAIZ / 'app' / 'db'}{SEPARADOR}app/db",
        "--collect-submodules", "app",
        "--hidden-import", "app.main",
        "--exclude-module", "tkinter",
        "--exclude-module", "PySide6.QtWebEngineCore",
        "--exclude-module", "PySide6.QtWebEngineWidgets",
        "--exclude-module", "PySide6.Qt3DCore",
        "--exclude-module", "PySide6.QtMultimedia",
        "--exclude-module", "PySide6.QtCharts",
        "--exclude-module", "matplotlib",
        "--exclude-module", "numpy",
        "--exclude-module", "pandas",
    ]
    if icone:
        comando += ["--icon", str(icone)]
    if limpar:
        comando.append("--clean")
    comando.append(str(RAIZ / "app" / "main.py"))
    return comando


def main() -> int:
    onedir = "--onedir" in sys.argv
    limpar = "--limpar" in sys.argv

    icone = gerar_icone()
    comando = montar_comando(onedir, limpar, icone)
    print("Executando:\n  " + " ".join(comando) + "\n")

    resultado = subprocess.run(comando, cwd=RAIZ, check=False)
    if resultado.returncode != 0:
        print("\n[erro] a compilação falhou.")
        return resultado.returncode

    # copia o schema e um LEIA-ME ao lado do executável
    destino = RAIZ / "dist" / (NOME if onedir else "")
    destino.mkdir(parents=True, exist_ok=True)
    (destino / "LEIA-ME.txt").write_text(
        f"{NOME} — agenda inteligente para profissionais\n\n"
        "1. Execute AgendaPro.exe (não precisa instalar).\n"
        "2. Na primeira execução será criada a pasta 'dados' ao lado do executável,\n"
        "   com o banco agenda.db e os backups automáticos.\n"
        "3. Para levar seus dados para outro computador, copie a pasta 'dados' inteira.\n"
        "4. O sistema funciona sem internet; as integrações são opcionais.\n",
        encoding="utf-8")

    print(f"\n[ok] executável gerado em: {RAIZ / 'dist'}")
    if limpar:
        shutil.rmtree(RAIZ / "build", ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
