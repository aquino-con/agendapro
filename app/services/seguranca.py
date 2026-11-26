# -*- coding: utf-8 -*-
"""Segurança local: hash de senha com PBKDF2-HMAC-SHA256 (sem dependências)."""
from __future__ import annotations

import hashlib
import hmac
import os

ITERACOES = 240_000


def gerar_hash(senha: str, iteracoes: int = ITERACOES) -> str:
    salt = os.urandom(16)
    derivado = hashlib.pbkdf2_hmac("sha256", senha.encode("utf-8"), salt, iteracoes)
    return f"pbkdf2_sha256${iteracoes}${salt.hex()}${derivado.hex()}"


def verificar(senha: str, hash_guardado: str) -> bool:
    try:
        algoritmo, iteracoes, salt_hex, hash_hex = hash_guardado.split("$")
        if algoritmo != "pbkdf2_sha256":
            return False
        derivado = hashlib.pbkdf2_hmac(
            "sha256", senha.encode("utf-8"), bytes.fromhex(salt_hex), int(iteracoes))
        return hmac.compare_digest(derivado.hex(), hash_hex)
    except (ValueError, AttributeError):
        return False
