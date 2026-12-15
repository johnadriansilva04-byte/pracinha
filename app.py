"""Instagram DM and Messenger auto-reply webhook.

Meta notifies this server when someone messages (or comments on) the Instagram
professional account, or messages the Facebook Page. The reply goes back
through the Instagram Messaging API or the Messenger Platform.
"""

import hashlib
import hmac
import json
import os
import time
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, HTMLResponse

import brio
import conversas
import contato
import pagamento
import painel
import palavras
import pesquisa
import seguranca
import vendas
from brain import generate_reply

# Unified Login tokens (SUAT) only work on the Facebook host; Instagram Login
# tokens (IGAA...) only work on graph.instagram.com.
GRAPH_URL = os.environ.get("IG_GRAPH_URL", "https://graph.facebook.com/v27.0")
FB_GRAPH_URL = "https://graph.facebook.com/v27.0"

_seen_mids: deque[str] = deque(maxlen=1000)
# Short per-sender memory so the bot can follow a conversation.
_history: dict[str, deque] = {}
# Guards against loops, spam and unwanted contact.
_rate: dict[str, deque] = {}
_recent: dict[str, deque] = {}
_muted: dict[str, float] = {}

MAX_PER_MINUTE = int(os.environ.get("MAX_REPLIES_PER_MINUTE", "6"))
MUTE_SECONDS = 24 * 3600
STOP_WORDS = {"pare", "para", "stop", "sair", "cancelar", "chega", "nao quero", "não quero"}

_http = httpx.AsyncClient(timeout=15)


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    await _http.aclose()


app = FastAPI(lifespan=lifespan)


def _access_token() -> str:
    token = os.environ.get("IG_ACCESS_TOKEN", "").strip()
    if token:
        return token
    path = Path(os.environ.get("TOKEN_FILE", ".token"))
    if path.exists():
        return path.read_text().strip()
    raise HTTPException(status_code=500, detail="sem IG_ACCESS_TOKEN nem .token")


def _page_token() -> str:
    token = os.environ.get("PAGE_ACCESS_TOKEN", "").strip()
    if not token:
        raise HTTPException(status_code=500, detail="sem PAGE_ACCESS_TOKEN")
    return token


def _dry_run() -> bool:
    return os.environ.get("DRY_RUN", "").lower() in {"1", "true", "yes"}


def _verify(request: Request) -> Response:
    params = request.query_params
    esperado = (os.environ.get("META_VERIFY_TOKEN") or "").strip()
    recebido = (params.get("hub.verify_token") or "").strip()
    modo = (params.get("hub.mode") or "subscribe").lower()
    if esperado and modo == "subscribe" and recebido == esperado:
        return Response(params.get("hub.challenge", ""), media_type="text/plain")
    raise HTTPException(status_code=403, detail="verify token mismatch")


async def send_dm(account_id: str, igsid: str, text: str) -> httpx.Response | None:
    conversas.anotar("instagram", igsid, "saida", text)
    if _dry_run():
        print(f"[DRY_RUN] DM -> {igsid}: {text}", flush=True)
        return None
    resposta = await _http.post(
        f"{GRAPH_URL}/{account_id}/messages",
        headers={"Authorization": f"Bearer {_access_token()}"},
        json={"recipient": {"id": igsid}, "message": {"text": text}},
    )
    if resposta is not None and resposta.status_code >= 300:
        print(f"[ig] falha ao enviar DM para {igsid}: {resposta.status_code} {resposta.text[:200]}", flush=True)
    return resposta


async def send_messenger(page_id: str, psid: str, text: str) -> httpx.Response | None:
    conversas.anotar("messenger", psid, "saida", text)
    if _dry_run():
        print(f"[DRY_RUN] Messenger -> {psid}: {text}", flush=True)
        return None
    resposta = await _http.post(
        f"{GRAPH_URL}/{page_id}/messages",
        headers={"Authorization": f"Bearer {_page_token()}"},
        json={"recipient": {"id": psid}, "message": {"text": text}},
    )
    if resposta is not None and resposta.status_code >= 300:
        print(f"[fb] falha ao enviar Messenger para {psid}: {resposta.status_code} {resposta.text[:200]}", flush=True)
    return resposta


async def send_botao(
    platform: str, sender: str, text: str, botoes: list[tuple[str, str]], postback: bool = False
) -> httpx.Response | None:
    """Manda texto com até três botões. Se o canal recusar, cai para texto puro."""
    tipo = "postback" if postback else "web_url"
    validos = [(titulo[:20], destino) for titulo, destino in botoes[:3] if destino][:3]
    if not validos:
        return await (send_messenger if platform == "messenger" else send_dm)("", sender, text)
    conta, token = (
        (os.environ.get("PAGE_ID", ""), _page_token())
        if platform == "messenger"
        else (os.environ.get("IG_ID", "me"), _access_token())
    )
    corpo = {
        "recipient": {"id": sender},
        "message": {
            "attachment": {
                "type": "template",
                "payload": {
                    "template_type": "button",
                    "text": text,
                    "buttons": [
                        {"type": tipo, ("payload" if postback else "url"): destino, "title": titulo}
                        for titulo, destino in validos
                    ],
                },
            }
        },
    }
    conversas.anotar(platform, sender, "saida", text)
    if _dry_run():
        print(f"[DRY_RUN] botao -> {sender}: {text} {validos}", flush=True)
        return None
    resposta = await _http.post(f"{GRAPH_URL}/{conta}/messages", headers={"Authorization": f"Bearer {token}"}, json=corpo)
    if resposta.is_success:
        return resposta
    print(f"[{platform}] botao recusado {resposta.status_code}: {resposta.text[:200]}", flush=True)
    link = validos[0][1]
    return await (send_messenger if platform == "messenger" else send_dm)(conta, sender, f"{text} {link}")


async def send_private_reply(comment_id: str, text: str) -> httpx.Response | None:
    """Leva o comentario para o direct (recurso de resposta privada da Meta)."""
    if _dry_run():
        print(f"[DRY_RUN] direct privado -> {comment_id}: {text}", flush=True)
        return None
    conta = os.environ.get("IG_ID", "me")
    try:
        resposta = await _http.post(
            f"{GRAPH_URL}/{conta}/messages",
            headers={"Authorization": f"Bearer {_access_token()}"},
            json={"recipient": {"comment_id": comment_id}, "message": {"text": text}},
        )
    except Exception as exc:
        print(f"[instagram] private reply falhou: {exc}", flush=True)
        return None
    if not resposta.is_success:
        print(f"[instagram] private reply recusado {resposta.status_code}: {resposta.text[:200]}", flush=True)
    return resposta


async def reply_to_comment(comment_id: str, text: str) -> httpx.Response | None:
    if _dry_run():
        print(f"[DRY_RUN] comment reply -> {comment_id}: {text}", flush=True)
        return None
    return await _http.post(
        f"{GRAPH_URL}/{comment_id}/replies",
        headers={"Authorization": f"Bearer {_access_token()}"},
        data={"message": text},
    )


async def _handle_message(event: dict, platform: str, send) -> None:
    message = event.get("message") or {}
    mid = message.get("mid")
    key = f"{platform}:{mid}"
    if not mid or key in _seen_mids:
        return
    # Echoes are our own outgoing messages coming back through the webhook.
    if message.get("is_echo") or message.get("is_self"):
        _seen_mids.append(key)
        return
    text = message.get("text")
    sender = (event.get("sender") or {}).get("id")
    if not text or not sender:
        _seen_mids.append(key)
        return

    print(f"[{platform}] {sender}: {text}", flush=True)
    conversas.anotar(platform, sender, "entrada", text)

    pendente = pesquisa.pendente_valido(sender)
    if pendente is not None:
        resposta_binaria = seguranca.resposta_sim_nao(text)
        if resposta_binaria is not None:
            await pesquisa.gravar(platform, sender, pendente, resposta_binaria)
            pesquisa.limpar_pendente(sender)
            await _entregar_explicacao(platform, sender, pendente, resposta_binaria)
            _seen_mids.append(key)
            return

    now = time.monotonic()
    if _muted.get(sender, 0.0) > now:
        print(f"[{platform}] {sender} pediu para não ser contactado", flush=True)
        _seen_mids.append(key)
        return
    if text.strip().lower().rstrip("!.") in STOP_WORDS:
        _muted[sender] = now + MUTE_SECONDS
        await send(sender, "Entendido, companheiro. Não te escrevo mais.")
        _seen_mids.append(key)
        return

    window = _rate.setdefault(sender, deque())
    while window and now - window[0] > 60:
        window.popleft()
    if len(window) >= MAX_PER_MINUTE:
        print(f"[{platform}] {sender} passou de {MAX_PER_MINUTE} mensagens por minuto, ignorado", flush=True)
        _seen_mids.append(key)
        return

    extra = []
    if vendas.detecta_intencao(text):
        brio.encerrar(sender)
        extra.append(vendas.bloco_oferta())
        vendas.registrar_lead(platform, sender, text, "intencao_compra")

    turns = _history.setdefault(f"{platform}:{sender}", deque(maxlen=10))
    recentes = _recent.setdefault(sender, deque(maxlen=3))
    if contato.pergunta_se_e_bot(text):
        reply = contato.resposta_bot()
    elif contato.pergunta_quem_e(text):
        reply = contato.resposta_identidade()
    elif contato.saudacao(text):
        reply = contato.resposta_saudacao()
    elif palavras.fluxo(text) and not (vendas.detecta_intencao(text) and "kit" in text.lower()):
        await _abrir_fluxo(platform, sender, palavras.fluxo(text))
        _seen_mids.append(key)
        return
    elif brio.ativo(sender):
        reply = brio.responder(sender, text)
    else:
        reply = await generate_reply(
            text, channel=platform, history=list(turns), recent=list(recentes), extra="\n\n".join(extra)
        )
    if reply in recentes:
        reply = await generate_reply(
            text,
            channel=platform,
            history=list(turns) + [{"role": "system", "content": "Você acabou de responder exatamente isso. Responda de outro jeito."}],
            recent=list(recentes),
        )
    if reply in recentes:
        print(f"[{platform}] resposta repetida, não enviada", flush=True)
        _seen_mids.append(key)
        return

    response = await send(sender, reply)
    if response is None or response.is_success:
        _seen_mids.append(key)
        window.append(now)
        recentes.append(reply)
        turns.append({"role": "user", "content": text})
        turns.append({"role": "assistant", "content": reply})
        print(f"[{platform}] respondido: {reply}", flush=True)
        if vendas.detecta_intencao(text) and pagamento.configurado():
            link = pagamento.criar_link(platform, sender)
            if link:
                await send_botao(platform, sender, "Aqui está o link do pagamento, companheiro.", [("Comprar o manual", link)])
    else:
        print(f"[{platform}] envio falhou {response.status_code}: {response.text[:300]}", flush=True)


def _primeira_mensagem(fluxo: str, sender: str) -> tuple[str, list[tuple[str, str]], bool]:
    link_curso = (os.environ.get("HACKERS_LINK") or "").strip()
    if fluxo == "brio":
        return brio.responder(sender, None), [], False
    if fluxo == "seguranca":
        pergunta = seguranca.sortear(sender)
        pesquisa.guardar_pendente(sender, pergunta)
        return (
            pergunta["pergunta"],
            [("Sim", f"pesq:{pergunta['id']}:sim"), ("Não", f"pesq:{pergunta['id']}:nao")],
            True,
        )
    if fluxo == "curso":
        botoes = [("Curso grátis", link_curso)] if link_curso else []
        return seguranca.convite_curso(), botoes, False
    if fluxo == "metodo":
        link = (os.environ.get("OFFER_KIT_LINK") or "").strip()
        botoes = [("Ver o manual", link)] if link else []
        return vendas.bloco_oferta(), botoes, False
    return (
        "É um estudo de caso sobre eugenia burocrática e a dor de peticionar: como as instituições tratam quem pede. Os artigos estão aqui.",
        [("Ler os artigos", palavras.ZENODO)],
        False,
    )


async def _abrir_fluxo(platform: str, sender: str, fluxo: str) -> None:
    texto, botoes, postback = _primeira_mensagem(fluxo, sender)
    await send_botao(platform, sender, texto, botoes, postback=postback)


async def _entregar_explicacao(platform: str, sender: str, pergunta: dict, respondeu_sim: bool) -> None:
    texto = seguranca.explicacao(pergunta, respondeu_sim)
    link = (os.environ.get("HACKERS_LINK") or "").strip()
    if link:
        await send_botao(platform, sender, texto, [("Curso grátis", link)])
    else:
        await (send_messenger if platform == "messenger" else send_dm)("", sender, texto)


async def _handle_postback(event: dict, platform: str) -> None:
    payload = str((event.get("postback") or {}).get("payload") or "")
    sender = (event.get("sender") or {}).get("id")
    if not sender or not payload.startswith("pesq:"):
        return
    _, pergunta_id, valor = payload.split(":", 2)
    pergunta = seguranca.por_id(pergunta_id)
    if pergunta is None:
        return
    respondeu_sim = valor == "sim"
    await pesquisa.gravar(platform, sender, pergunta, respondeu_sim)
    pesquisa.limpar_pendente(sender)
    await _entregar_explicacao(platform, sender, pergunta, respondeu_sim)


async def _handle_comment(value: dict) -> None:
    text = value.get("text")
    if not text or not value.get("id"):
        return
    escolhido = palavras.fluxo(text)
    if escolhido:
        await reply_to_comment(value["id"], palavras.PUBLICO[escolhido])
        await send_private_reply(value["id"], palavras.PUBLICO[escolhido])
        return
    reply = await generate_reply(text, channel="instagram")
    await reply_to_comment(value["id"], reply)


@app.get("/pesquisa")
async def pesquisa_online(chave: str = "") -> Response:
    esperada = os.environ.get("ADMIN_KEY") or os.environ.get("META_VERIFY_TOKEN") or ""
    if not esperada or chave != esperada:
        raise HTTPException(status_code=403, detail="chave inválida")
    import relatorio

    registros = await pesquisa.ler_remoto()
    linhas = pesquisa.resumo(registros)
    total = pesquisa.termometro(registros)
    return Response(relatorio._tabela(linhas, total), media_type="text/plain; charset=utf-8")


@app.get("/healthz")
async def healthz() -> dict:
    return {"ok": True, "pagamento": pagamento.configurado()}


@app.get("/kit/obrigado")
async def kit_obrigado() -> Response:
    return HTMLResponse(
        "<h1>Pagamento recebido</h1><p>Se aprovado, o manual chega no seu direct em instantes.</p>"
    )


@app.get("/kit/{token}")
async def entregar_kit(token: str, ref: str = "") -> Response:
    if not ref or not pagamento.token_confere(ref, token):
        raise HTTPException(status_code=403, detail="link inválido ou expirado")
    return FileResponse(pagamento.KIT_PDF, media_type="application/pdf", filename="metodo-pracinha-manual-analitico.pdf")


@app.post("/mp/webhook")
async def mp_webhook(request: Request) -> dict:
    parametros = request.query_params
    data_id = parametros.get("data.id") or parametros.get("data_id") or parametros.get("id") or ""
    if not pagamento.assinatura_valida(dict(request.headers), data_id):
        print("[mp] webhook recusado: assinatura inválida ou segredo ausente", flush=True)
        raise HTTPException(status_code=401, detail="assinatura inválida")

    corpo = await request.json()
    tipo = str(corpo.get("type") or corpo.get("topic") or "")
    recurso = str((corpo.get("data") or {}).get("id") or corpo.get("id") or data_id)
    if tipo != "payment":
        return {"recebido": True, "ignorado": tipo}

    info = pagamento.buscar_pagamento(recurso)
    if not info:
        return {"recebido": True, "erro": "pagamento não encontrado"}
    if info.get("status") != "approved":
        return {"recebido": True, "status": info.get("status")}

    referencia = str(info.get("external_reference") or "")
    plataforma, _, remetente = referencia.partition(":")
    if plataforma not in {"instagram", "messenger"} or not remetente:
        return {"recebido": True, "erro": "referência inválida"}
    if pagamento.ja_processado(recurso):
        return {"recebido": True, "duplicado": True}

    pagamento.registrar_compra(referencia, recurso, float(info.get("transaction_amount") or 0))
    texto = (
        "Pagamento confirmado, companheiro. Aqui está o Método Pracinha — manual analítico: "
        f"{pagamento.link_entrega(referencia)} — o link vale 24 horas."
    )
    if plataforma == "messenger":
        await send_messenger(os.environ.get("PAGE_ID", ""), remetente, texto)
    else:
        await send_dm(os.environ.get("IG_ID", "me"), remetente, texto)
    print(f"[mp] manual entregue para {referencia}", flush=True)
    return {"recebido": True, "entregue": True}


@app.get("/auth/callback")
async def oauth_callback(request: Request) -> Response:
    """Catches the redirect of the Login URL and swaps the code for a token."""
    code = request.query_params.get("code")
    error = request.query_params.get("error_description")
    if not code:
        return HTMLResponse(f"<h1>Falhou</h1><p>{error or 'sem code'}</p>", status_code=400)

    response = await _http.get(
        f"{FB_GRAPH_URL}/oauth/access_token",
        params={
            "client_id": os.environ["APP_ID"],
            "client_secret": os.environ["APP_SECRET"],
            "redirect_uri": os.environ.get("OAUTH_REDIRECT_URI", ""),
            "code": code,
        },
    )
    data = response.json()
    token = data.get("access_token")
    if not token:
        return HTMLResponse(f"<h1>Falhou</h1><pre>{data}</pre>", status_code=400)

    Path(os.environ.get("TOKEN_FILE", ".token")).write_text(token)
    return HTMLResponse("<h1>Autorizado</h1><p>Token salvo. Pode fechar esta janela.</p>")


@app.get("/painel")
async def painel_view(request: Request) -> HTMLResponse:
    esperada = (os.environ.get("ADMIN_KEY") or os.environ.get("META_VERIFY_TOKEN") or "").strip()
    if not esperada or (request.query_params.get("chave") or "") != esperada:
        raise HTTPException(status_code=403, detail="chave invalida")
    return HTMLResponse(await painel.render())


@app.get("/webhook")
@app.get("/webhook/")
async def verify(request: Request) -> Response:
    return _verify(request)


def _assinatura_valida(corpo: bytes, cabecalho: str, segredo: str) -> bool:
    esperado = "sha256=" + hmac.new(segredo.encode(), corpo, hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperado, cabecalho)


@app.post("/webhook")
async def webhook(request: Request) -> dict:
    corpo = await request.body()
    segredo = (os.environ.get("APP_SECRET") or "").strip()
    if segredo:
        cabecalho = request.headers.get("X-Hub-Signature-256", "")
        if not _assinatura_valida(corpo, cabecalho, segredo):
            raise HTTPException(status_code=403, detail="assinatura invalida")
    body = json.loads(corpo or b"{}")
    for entry in body.get("entry", []):
        account_id = entry.get("id") or os.environ.get("IG_ID", "me")

        if body.get("object") == "page":
            for event in entry.get("messaging", []):
                if "postback" in event:
                    await _handle_postback(event, "messenger")
                    continue
                await _handle_message(event, "messenger", lambda to, text: send_messenger(account_id, to, text))
            continue

        for event in entry.get("messaging", []):
            if "postback" in event:
                await _handle_postback(event, "instagram")
                continue
            await _handle_message(event, "instagram", lambda to, text: send_dm(account_id, to, text))
        for change in entry.get("changes", []):
            if change.get("field") in {"comments", "live_comments"}:
                await _handle_comment(change.get("value") or {})
    return {"status": "ok"}
