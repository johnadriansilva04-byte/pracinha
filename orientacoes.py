"""Orientações do dono: o recado que ele manda pelo painel e que entra na próxima produção."""

import time

import cofre

COFRE, OBJETO = "docs", "orientacoes.json"
_MEMORIA: dict = {}


def _ler() -> dict:
    return cofre.ler(COFRE, OBJETO, dict, padrao=dict(_MEMORIA))


def _gravar(dados: dict) -> None:
    _MEMORIA.clear()
    _MEMORIA.update(dados)
    cofre.gravar(COFRE, OBJETO, dados)


def guardar(texto: str, serie: str = "") -> dict:
    """Aceita a orientação e guarda com data; a produção lê a mais recente."""
    limpo = " ".join((texto or "").split())
    if not limpo:
        raise ValueError("orientação vazia")
    item = {"texto": limpo[:600], "serie": serie or "", "quando": time.time()}
    dados = _ler()
    lista = list(dados.get("lista") or [])
    lista.append(item)
    _gravar({"lista": lista[-60:]})
    return item


def listar(quantas: int = 10) -> list[dict]:
    return list(reversed(list(_ler().get("lista") or [])))[:quantas]


def ultima(serie: str = "") -> str:
    """A orientação mais recente, que entra no pedido do modelo."""
    for item in listar(20):
        if not serie or not item.get("serie") or item.get("serie") == serie:
            return item.get("texto") or ""
    return ""
