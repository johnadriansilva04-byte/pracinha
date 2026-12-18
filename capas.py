"""Trava anti-capa-colorida: capa de post é foto ou quadro do próprio vídeo.

Antes este módulo gerava arte psicodélica por série e a publicação anexava a
mesma capa repetida em tudo. O dono mandou tirar. Sobrou só a trava: URL de
arte gerada (registrada em capas.json ou no padrão questao-*.jpg do gerador
antigo) nunca vira cover, mesmo vindo de item velho da fila. Sem capa
legítima, a publicação omite o cover e a rede pega quadro do vídeo.
"""

import os
import re

CORES = {
    "cinema": ("#f2b544", "#1b1206"),
    "brasil": ("#4fd1a5", "#04211a"),
    "guerra": ("#e0563f", "#1d0a06"),
    "questao": ("#5aa9ff", "#061423"),
    "reversa": ("#c084fc", "#160b23"),
    "social": ("#ff8fab", "#240a12"),
    "comercial": ("#ffd166", "#231a05"),
    "replica": ("#8fd3ff", "#06131c"),
    "eugenia": ("#d7b45a", "#141005"),
    "ausencia": ("#9aa5b1", "#101418"),
}
PADRAO = ("#f4f7f5", "#101418")

# nome que o gerador antigo dava à arte ao subir pro bucket posts
_ARTE = re.compile(r"/questao-\d+-[0-9a-f]+\.(?:jpg|jpeg|png)(?:\?|$)", re.I)


def _cores(serie: str) -> tuple[str, str]:
    return CORES.get((serie or "").strip(), PADRAO)


def _kicker(serie: str) -> str:
    import series

    try:
        return series.dados(serie)["kicker"]
    except Exception:
        return (serie or "PRACINHA").upper()


def legitima(url: str | None) -> bool:
    """Só foto da caixa ou quadro do vídeo passa; arte gerada, nunca."""
    endereco = (url or "").strip()
    if not endereco:
        return False
    if _ARTE.search(endereco):
        return False
    return endereco not in set(_ler().values())


def _chave_nuvem() -> tuple[str, str]:
    url = (os.environ.get("SUPABASE_URL") or "").strip().rstrip("/")
    chave = (os.environ.get("SUPABASE_KEY") or "").strip()
    return url, chave


def _ler() -> dict:
    import json
    import urllib.request

    url, chave = _chave_nuvem()
    if not (url and chave):
        return {}
    pedido = urllib.request.Request(
        f"{url}/storage/v1/object/docs/capas.json",
        headers={"apikey": chave, "Authorization": f"Bearer {chave}"},
    )
    try:
        with urllib.request.urlopen(pedido, timeout=15) as resposta:
            return json.load(resposta) or {}
    except Exception:
        return {}
