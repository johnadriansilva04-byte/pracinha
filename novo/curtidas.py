"""Curtidas de bom grado: o canal curte vídeos do nicho, ~15 por dia.

O algoritmo recompensa quem participa da comunidade, não só quem
publica. O risco é cota: `videos.rate` custa 50 unidades e
`search.list` 100 — os uploads da grade já comem ~9.600/dia, então o
teto fica em 6 curtidas/dia de propósito (o resto da folga é dos
comentários) e o disjuntor de quota encerra o dia no primeiro 403:
like nunca compete com upload nem com resposta a comentário.

Uma rodada por hora curte até POR_RODADA vídeos novos, sorteados entre
os temas das séries. Vídeo do próprio canal e já curtido nunca
entram duas vezes.
"""
import os
import random
import time
from datetime import datetime, timedelta, timezone

import cofre

from . import youtube

COFRE, OBJETO = "docs", "curtidas.json"
TETO_DIA = int(os.environ.get("CURTIDAS_DIA") or 6)
POR_RODADA = int(os.environ.get("CURTIDAS_RODADA") or 2)
INTERVALO_S = int(os.environ.get("CURTIDAS_INTERVALO") or 3600)
JANELA_DIAS = 730          # só vídeo dos últimos 2 anos
# Search Queries tem cota própria de 100/dia e já anda apertada:
# uma busca rende 25 candidatos, então a fila de candidatos fica
# guardada no cofre e só busca de novo quando seca.
MAX_FILA = 200

# Temas das séries da grade + vizinhança: o que a casa fala, o canal
# curte — nunca música aleatória nem polêmica.
BUSCAS = (
    "história curiosidades", "tecnologia explicada", "psicologia",
    "direito e leis", "história da guerra", "ciência curiosa",
    "finanças para iniciantes", "história do brasil",
    "inteligência artificial", "empreendedorismo",
)


def _hoje() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _ler() -> dict:
    dados = cofre.ler(COFRE, OBJETO, dict, padrao={}) or {}
    if dados.get("dia") != _hoje():
        dados = {"dia": _hoje(), "total": 0,
                 "ids": (dados.get("ids") or [])[-400:],
                 "fila": []}
    dados.setdefault("total", 0)
    dados.setdefault("ids", [])
    dados.setdefault("fila", [])
    dados.setdefault("ultima", 0.0)
    return dados


def _gravar(dados: dict) -> None:
    cofre.gravar(COFRE, OBJETO, dados)


def _eh_cota(exc: Exception) -> bool:
    texto = str(exc).lower()
    return "quota" in texto or "rateLimit" in texto or "403" in texto


def _candidatos(termo: str, proprio: str) -> list[str]:
    """Ids de vídeos do tema, sem os do próprio canal."""
    desde = (datetime.now(timezone.utc)
             - timedelta(days=JANELA_DIAS)) \
        .strftime("%Y-%m-%dT%H:%M:%SZ")
    dados = youtube._get_api("search", {
        "part": "snippet", "type": "video", "maxResults": "25",
        "order": "relevance", "q": termo, "publishedAfter": desde,
        "relevanceLanguage": "pt",
    })
    saida = []
    for item in dados.get("items") or []:
        snip = item.get("snippet") or {}
        vid = str((item.get("id") or {}).get("videoId") or "")
        if vid and snip.get("channelId") != proprio:
            saida.append(vid)
    return saida


def rodada(proprio: str | None = None, dormir=time.sleep) -> dict:
    """Uma passada: até POR_RODADA curtidas novas. Devolve resumo."""
    if not youtube.autorizado():
        return {"pulou": "youtube sem autorização"}
    dados = _ler()
    if dados["total"] >= TETO_DIA:
        return {"pulou": f"teto de {TETO_DIA}/dia",
                "total_hoje": dados["total"]}
    # Restart não é rodada: sem este compasso, cada deploy do vigia
    # queimava curtidas e buscas fora de hora.
    if time.time() - float(dados.get("ultima") or 0) \
            < INTERVALO_S * 0.75:
        return {"pulou": "intervalo entre rodadas",
                "total_hoje": dados["total"]}
    dados["ultima"] = time.time()
    if proprio is None:
        proprio = youtube.canal_id()
    vistas = set(dados.get("ids") or [])
    fila = [v for v in (dados.get("fila") or []) if v not in vistas]
    feitas = 0
    buscas = 0
    while feitas < POR_RODADA and dados["total"] < TETO_DIA \
            and buscas < 3:
        if not fila:
            buscas += 1
            termo = random.choice(BUSCAS)
            try:
                fila = _candidatos(termo, proprio)
            except Exception as exc:
                print(f"[curtidas] busca '{termo}' falhou: {exc}",
                      flush=True)
                break
            random.shuffle(fila)
            fila = fila[:MAX_FILA]
        while fila and feitas < POR_RODADA \
                and dados["total"] < TETO_DIA:
            vid = fila.pop(0)
            if vid in vistas:
                continue
            vistas.add(vid)
            try:
                youtube.curtir(vid)
            except Exception as exc:
                print(f"[curtidas] rate {vid}: {exc}", flush=True)
                if _eh_cota(exc):
                    # Cota acabou: o dia de like morre aqui e o
                    # upload/comentário nunca perde prioridade.
                    dados["total"] = TETO_DIA
                    dados["ids"] = list(vistas)[-400:]
                    dados["fila"] = fila[:MAX_FILA]
                    _gravar(dados)
                    return {"curtidas": feitas,
                            "total_hoje": dados["total"],
                            "erro": "quota do youtube estourada"}
                continue
            dados["total"] += 1
            feitas += 1
            dormir(2)
    dados["ids"] = list(vistas)[-400:]
    dados["fila"] = fila[:MAX_FILA]
    _gravar(dados)
    return {"curtidas": feitas, "total_hoje": dados["total"]}
