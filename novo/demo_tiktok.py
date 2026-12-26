"""Postar no TikTok na hora, sob demanda do dono.

Pega o episódio mais recente pronto na fila e manda pela Content
Posting API — só TikTok, sem render. Marca tiktok em canais_ok pra
o publicador não repetir quando a grade do episódio chegar.
"""
from . import tiktok
from .config import Config
from .fila import Fila
from .registro import Registro

_estado = {"ultimo": ""}


def postar_agora():
    """Posta no TikTok AGORA. Devolve (recibo, id do episódio)."""
    cfg = Config()
    if not tiktok.autorizado():
        raise RuntimeError("falta autorizar: abre /tiktok e clica Entrar no TikTok")
    fila = Fila(cfg, Registro(cfg.data_dir))
    itens = [i for i in fila.itens() if i.get("imagem")]
    if not itens:
        raise RuntimeError("fila sem vídeo pronto")
    item = max(itens, key=lambda i: str(i.get("quando") or ""))
    marca = tiktok.publicar(item["imagem"], item.get("legenda") or "")
    feitos = set(item.get("canais_ok") or [])
    feitos.add("tiktok")
    recibos = dict(item.get("recibos") or {})
    recibos["tiktok"] = marca
    fila.atualizar(item["id"], canais_ok=sorted(feitos), recibos=recibos)
    _estado["ultimo"] = f"{marca} ← {item.get('id')}"
    return marca, item.get("id") or "?"


def status() -> dict:
    return dict(_estado)
