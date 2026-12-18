"""Autonomia com limites: o que o Pracinha pode fazer sozinho e o que ele nunca pode.

A missão é fixa. O acervo é protegido. O gasto do dia tem teto. Fora disso ele
pesquisa, escreve e publica sem pedir licença.
"""

import time
from datetime import datetime, timedelta, timezone

import cofre

FUSO = timezone(timedelta(hours=-3))

COFRE, OBJETO = "docs", "autonomia.json"

MISSAO = (
    "Levar ao povo, em linguagem de gente, o que o documento prova: o Brasil que podia ser, "
    "a guerra que a humanidade repete e a defesa do cidadão diante do golpe e do Estado. "
    "A missão não muda por conta própria: só o dono altera."
)

REGRAS = (
    "Não altera a própria missão nem o próprio prompt.",
    "Não apaga nem sobrescreve o acervo: filme baixado, post publicado e dossiê ficam.",
    "Não publica acima do teto diário de posts e de vídeos.",
    "Não gasta em serviço pago sem autorização do dono.",
    "Toda decisão que sai da rotina fica registrada e espera o dono no painel.",
)

TETO_POSTS = 12
TETO_VIDEOS = 6

_MEMORIA: dict = {}




def _ler() -> dict:
    return cofre.ler(COFRE, OBJETO, dict, padrao=dict(_MEMORIA))




def _gravar(dados: dict) -> None:
    _MEMORIA.clear()
    _MEMORIA.update(dados)
    cofre.gravar(COFRE, OBJETO, dados)




def _hoje() -> str:
    # o dia é o de Brasília: em UTC o contador zerava às 21h e liberava cota extra
    return datetime.now(FUSO).date().isoformat()


def consumo() -> dict:
    """Quanto já foi usado hoje, contra o teto."""
    dados = _ler()
    if dados.get("dia") != _hoje():
        return {"dia": _hoje(), "posts": 0, "videos": 0}
    return {"dia": dados["dia"], "posts": int(dados.get("posts") or 0), "videos": int(dados.get("videos") or 0)}


def registrar(tipo: str = "posts") -> None:
    dados = consumo()
    dados[tipo] = int(dados.get(tipo) or 0) + 1
    _gravar(dados)


def pode(tipo: str = "posts") -> bool:
    dados = consumo()
    if tipo == "videos":
        return int(dados["videos"]) < TETO_VIDEOS
    return int(dados["posts"]) < TETO_POSTS


def recontar() -> dict:
    """Refaz o número do dia a partir do que saiu de verdade.

    A fila pode ter vinte posts esperando; o teto é sobre publicação. Se o contador
    ficou inflado (fila contada como se fosse post), esta conta conserta.
    """
    import posts

    hoje = _hoje()
    saiu = [i for i in posts.publicados() if (i.get("publicado_em") or "").startswith(hoje)]
    dados = {
        "dia": hoje,
        "posts": sum(1 for i in saiu if not (i.get("imagem") or "").endswith(".mp4")),
        "videos": sum(1 for i in saiu if (i.get("imagem") or "").endswith(".mp4")),
    }
    _gravar(dados)
    return dados


def resumo() -> dict:
    dados = consumo()
    return {
        "missao": MISSAO,
        "regras": list(REGRAS),
        "teto": {"posts": TETO_POSTS, "videos": TETO_VIDEOS},
        "uso": dados,
    }
