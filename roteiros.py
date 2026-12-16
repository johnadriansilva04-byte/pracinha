"""Roteiros prontos por série: o vídeo nasce daqui, não do improviso.

Cada roteiro é uma chamada de capa e uma fala curta. O roteiro usado nunca
volta: fica marcado com a data e o post, e a série puxa o próximo.
"""

import threading
import uuid
from datetime import datetime
from pathlib import Path

import posts

OBJETO = "roteiros.json"
ARQUIVO = Path("roteiros.json")
_TRAVA = threading.Lock()


def todos() -> list[dict]:
    return posts._ler_de(OBJETO, ARQUIVO)


def guardar(itens: list[dict]) -> None:
    posts._gravar_em(OBJETO, ARQUIVO, itens)


def por_serie(serie: str = "") -> list[dict]:
    itens = todos()
    if not serie:
        return itens
    return [i for i in itens if i.get("serie") == serie]


def restantes(serie: str = "") -> int:
    return len([i for i in por_serie(serie) if not i.get("usado_em")])


def sortear(serie: str) -> dict | None:
    """O próximo roteiro livre da série, na ordem em que foi escrito."""
    for item in por_serie(serie):
        if not item.get("usado_em"):
            return item
    return None


def usar(item_id: str, post_id: str = "") -> dict | None:
    with _TRAVA:
        itens = todos()
        alvo = None
        for item in itens:
            if item.get("id") == item_id:
                item["usado_em"] = datetime.now().isoformat(timespec="seconds")
                item["post_id"] = post_id
                alvo = item
        if alvo:
            guardar(itens)
        return alvo


def acrescentar(novos: list[dict]) -> int:
    """Aceita lote novo e ignora o que já existe (mesmo título na mesma série)."""
    with _TRAVA:
        itens = todos()
        vistos = {(i.get("serie"), (i.get("titulo") or "").strip().lower()) for i in itens}
        entraram = 0
        for novo in novos:
            chave = (novo.get("serie"), (novo.get("titulo") or "").strip().lower())
            if not chave[0] or not chave[1] or chave in vistos:
                continue
            vistos.add(chave)
            novo.setdefault("id", uuid.uuid4().hex[:12])
            novo.setdefault("usado_em", "")
            novo.setdefault("post_id", "")
            itens.append(novo)
            entraram += 1
        if entraram:
            guardar(itens)
        return entraram


def resumo() -> dict[str, dict]:
    """Quanto cada série tem e quanto ainda sobra — é o que o painel desenha."""
    saida: dict[str, dict] = {}
    for item in todos():
        serie = item.get("serie") or ""
        if not serie:
            continue
        conta = saida.setdefault(serie, {"total": 0, "restam": 0})
        conta["total"] += 1
        if not item.get("usado_em"):
            conta["restam"] += 1
    return saida
