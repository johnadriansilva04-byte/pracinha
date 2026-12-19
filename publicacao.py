"""Publicar no Instagram e na Página: o container da Meta, a espera e o post.

O cliente HTTP entra de fora: o app tem um só, aberto no start, e o teste troca
o dele. Aqui não se decide o que publicar, só como falar com o Graph.
"""

import asyncio
import json
import os
import time

import audios
import capas

GRAPH_URL = os.environ.get("IG_GRAPH_URL", "https://graph.facebook.com/v27.0")

# Declaração de IA (ordem do dono, regra da Meta): vídeo/áudio realista feito
# ou alterado com IA precisa do rótulo; sem ele, desde dez/2026 o Instagram
# tira das recomendações. Na Graph API o rótulo é is_ai_generated=true no
# container (pai, nunca filho de carrossel). A legenda declara também, curta,
# pra valer em qualquer caminho — inclusive Página, onde o parâmetro pode
# não ser aceito em todo endpoint.
DECLARACAO_IA = "Feito com IA: roteiro e voz gerados por inteligência artificial."


def legenda_declarada(legenda: str, limite: int) -> str:
    """Legenda com a declaração de IA no fim, uma vez só, dentro do limite."""
    texto = (legenda or "").strip()
    if "feito com ia" in texto.lower():
        return texto[:limite]
    espaco = limite - len(DECLARACAO_IA) - 2
    corpo = texto[:espaco].rstrip() if espaco > 0 else ""
    return f"{corpo}\n\n{DECLARACAO_IA}" if corpo else DECLARACAO_IA


def eh_video(url: str) -> bool:
    return url.lower().split("?")[0].endswith((".mp4", ".mov", ".m4v"))


async def esperar_container(container: str, cabecalhos: dict, http, segundos: int = 90) -> None:
    """O Instagram processa a mídia depois de criar o container; publicar cedo demais dá erro."""
    limite = time.time() + segundos
    while time.time() < limite:
        try:
            consulta = await http.get(
                f"{GRAPH_URL}/{container}", headers=cabecalhos, params={"fields": "status_code,status"}, timeout=30
            )
            corpo = consulta.json() if consulta.status_code < 300 else {}
        except Exception:
            corpo = {}
        estado = (corpo.get("status_code") or "").upper()
        if estado == "FINISHED":
            return
        if estado in {"ERROR", "EXPIRED"}:
            detalhe = (corpo.get("status") or consulta.text)[:150]
            raise RuntimeError(f"o Instagram recusou a mídia do post ({detalhe})")
        await asyncio.sleep(4)
    raise RuntimeError(f"o Instagram ainda estava processando a mídia depois de {segundos}s")


async def publicar_carrossel(conta: str, cabecalhos: dict, imagens: list[str], legenda: str, http) -> str:
    """Carrossel: cada foto vira container filho, depois o pai junta todas.

    Devolve "" quando o Instagram recusa: aí o post sai com a primeira foto,
    que é melhor do que o lote inteiro ficar parado na fila.
    """
    filhos = []
    for url in imagens:
        tentativa = await http.post(
            f"{GRAPH_URL}/{conta}/media",
            headers=cabecalhos,
            data={"image_url": url, "is_carousel_item": "true"},
        )
        corpo = tentativa.json() if tentativa.status_code < 300 else {}
        if corpo.get("id"):
            filhos.append(corpo["id"])
        else:
            print(f"[instagram] foto do carrossel recusada {tentativa.status_code}: {tentativa.text[:140]}", flush=True)
    if len(filhos) < 2:
        return ""
    pai = await http.post(
        f"{GRAPH_URL}/{conta}/media",
        headers=cabecalhos,
        data={"media_type": "CAROUSEL", "children": ",".join(filhos), "caption": legenda_declarada(legenda, 2200), "is_ai_generated": "true"},
    )
    corpo = pai.json() if pai.status_code < 300 else {}
    if not corpo.get("id"):
        print(f"[instagram] carrossel recusado {pai.status_code}: {pai.text[:160]}", flush=True)
        return ""
    await esperar_container(corpo["id"], cabecalhos, http, 180)
    publicacao = await http.post(
        f"{GRAPH_URL}/{conta}/media_publish",
        headers=cabecalhos,
        data={"creation_id": corpo["id"]},
        timeout=180,
    )
    if publicacao.status_code >= 300:
        print(f"[instagram] carrossel não publicou {publicacao.status_code}: {publicacao.text[:160]}", flush=True)
        return ""
    publicado = publicacao.json() if publicacao.headers.get("content-type", "").startswith("application/json") else {}
    return str(publicado.get("id") or corpo["id"])


async def publicar_post(item: dict, http, conta: str, token: str) -> str:
    """Publica um post no feed pelo Graph API. Devolve o id da mídia ou levanta erro."""
    cabecalhos = {"Authorization": f"Bearer {token}"}
    imagens = [str(url) for url in (item.get("imagens") or []) if url][:10]
    if len(imagens) > 1:
        marca = await publicar_carrossel(conta, cabecalhos, imagens, item.get("legenda") or "", http)
        if marca:
            return marca
    if eh_video(item["imagem"]):
        simples = {
            "media_type": "REELS",
            "video_url": item["imagem"],
            "caption": legenda_declarada(item.get("legenda", ""), 2200),
            "share_to_feed": "true",
            "is_ai_generated": "true",
        }
        completo = dict(simples)
        audio = audios.config_do_post(item.get("serie") or "")
        if audio:
            completo["audio_config"] = json.dumps(audio)
        # capa só foto/quadro legítimo do motor ou da caixa; sem ela, omite
        # o cover e a rede pega quadro do próprio vídeo. Arte gerada, nunca.
        if capas.legitima(item.get("capa")):
            completo["cover_url"] = item["capa"]
        # a Meta recusa o container inteiro quando capa ou áudio não servem;
        # o reels simples entra no lugar, e o arquivo não fica parado na fila
        variantes = [completo, simples] if completo != simples else [simples]
        variantes.append({**simples, "media_type": "VIDEO"})
    else:
        variantes = [{"image_url": item["imagem"], "caption": legenda_declarada(item.get("legenda", ""), 2200), "is_ai_generated": "true"}]

    corpo: dict = {}
    criacao = None
    for dados in variantes:
        criacao = await http.post(f"{GRAPH_URL}/{conta}/media", headers=cabecalhos, data=dados)
        corpo = criacao.json() if criacao.headers.get("content-type", "").startswith("application/json") else {}
        if criacao.status_code < 300 and corpo.get("id"):
            break
        print(
            f"[instagram] variante {dados.get('media_type') or 'imagem'} recusada "
            f"{criacao.status_code}: {criacao.text[:160]}",
            flush=True,
        )
    if criacao is None or criacao.status_code >= 300 or not corpo.get("id"):
        raise RuntimeError(f"criação do container recusada {criacao.status_code}: {criacao.text[:200]}")
    await esperar_container(corpo["id"], cabecalhos, http, 300 if eh_video(item["imagem"]) else 90)
    publicacao = await http.post(
        f"{GRAPH_URL}/{conta}/media_publish",
        headers=cabecalhos,
        data={"creation_id": corpo["id"]},
        timeout=180,
    )
    if publicacao.status_code >= 300:
        raise RuntimeError(f"publicação recusada {publicacao.status_code}: {publicacao.text[:200]}")
    publicado = publicacao.json() if publicacao.headers.get("content-type", "").startswith("application/json") else {}
    return str(publicado.get("id") or corpo["id"])


async def publicar_na_pagina(item: dict, http, pagina_id: str, token: str) -> str:
    """O mesmo post na Página do Facebook: vídeo vai por file_url, foto por url."""
    if eh_video(item["imagem"]):
        caminho, dados = f"{pagina_id}/videos", {
            "file_url": item["imagem"],
            "description": legenda_declarada(item.get("legenda") or "", 5000),
            "access_token": token,
        }
    else:
        caminho, dados = f"{pagina_id}/photos", {
            "url": item["imagem"],
            "message": legenda_declarada(item.get("legenda") or "", 5000),
            "published": "true",
            "access_token": token,
        }
    # rótulo de IA também na Página; se o endpoint recusar o parâmetro,
    # repete sem ele — a declaração na legenda continua valendo
    for tentativa in ({**dados, "is_ai_generated": "true"}, dados):
        resposta = await http.post(f"{GRAPH_URL}/{caminho}", data=tentativa)
        corpo = resposta.json() if resposta.headers.get("content-type", "").startswith("application/json") else {}
        if resposta.status_code < 300 and corpo.get("id"):
            return str(corpo["id"])
    raise RuntimeError(f"Página recusou {resposta.status_code}: {resposta.text[:200]}")
