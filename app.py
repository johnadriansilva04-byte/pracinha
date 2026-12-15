"""Instagram DM auto-reply webhook.

Meta sends a notification when someone messages (or comments on) the
Instagram professional account; this server answers through the
Instagram Messaging API.
"""

import os
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse

from brain import generate_reply

# Unified Login tokens (SUAT) only work on the Facebook host; Instagram Login
# tokens (IGAA...) only work on graph.instagram.com.
GRAPH_URL = os.environ.get("IG_GRAPH_URL", "https://graph.facebook.com/v27.0")
FB_GRAPH_URL = "https://graph.facebook.com/v27.0"

_seen_mids: deque[str] = deque(maxlen=1000)
# Short per-sender memory so the bot can follow a conversation.
_history: dict[str, deque] = {}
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


def _dry_run() -> bool:
    return os.environ.get("DRY_RUN", "").lower() in {"1", "true", "yes"}


def _verify(request: Request) -> Response:
    params = request.query_params
    if params.get("hub.mode") == "subscribe" and params.get("hub.verify_token") == os.environ.get("META_VERIFY_TOKEN"):
        return Response(params.get("hub.challenge", ""), media_type="text/plain")
    raise HTTPException(status_code=403, detail="verify token mismatch")


async def send_dm(account_id: str, igsid: str, text: str) -> httpx.Response | None:
    if _dry_run():
        print(f"[DRY_RUN] DM -> {igsid}: {text}", flush=True)
        return None
    return await _http.post(
        f"{GRAPH_URL}/{account_id}/messages",
        headers={"Authorization": f"Bearer {_access_token()}"},
        json={"recipient": {"id": igsid}, "message": {"text": text}},
    )


async def reply_to_comment(comment_id: str, text: str) -> httpx.Response | None:
    if _dry_run():
        print(f"[DRY_RUN] comment reply -> {comment_id}: {text}", flush=True)
        return None
    return await _http.post(
        f"{GRAPH_URL}/{comment_id}/replies",
        headers={"Authorization": f"Bearer {_access_token()}"},
        data={"message": text},
    )


async def _handle_dm(event: dict, account_id: str) -> None:
    message = event.get("message") or {}
    mid = message.get("mid")
    if not mid or mid in _seen_mids:
        return
    # Echoes are our own outgoing messages coming back through the webhook.
    if message.get("is_echo") or message.get("is_self"):
        _seen_mids.append(mid)
        return
    text = message.get("text")
    sender = (event.get("sender") or {}).get("id")
    if not text or not sender:
        _seen_mids.append(mid)
        return

    print(f"[dm] {sender}: {text}", flush=True)
    turns = _history.setdefault(sender, deque(maxlen=10))
    reply = await generate_reply(text, channel="instagram", history=list(turns))
    response = await send_dm(account_id, sender, reply)
    if response is None or response.is_success:
        _seen_mids.append(mid)
        turns.append({"role": "user", "content": text})
        turns.append({"role": "assistant", "content": reply})
        print(f"[dm] respondido: {reply}", flush=True)
    else:
        print(f"[dm] envio falhou {response.status_code}: {response.text[:300]}", flush=True)


async def _handle_comment(value: dict) -> None:
    text = value.get("text")
    if not text or not value.get("id"):
        return
    reply = await generate_reply(text, channel="instagram")
    await reply_to_comment(value["id"], reply)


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


@app.get("/webhook")
async def verify(request: Request) -> Response:
    return _verify(request)


@app.post("/webhook")
async def webhook(request: Request) -> dict:
    body = await request.json()
    for entry in body.get("entry", []):
        account_id = entry.get("id") or os.environ.get("IG_ID", "me")
        for event in entry.get("messaging", []):
            await _handle_dm(event, account_id)
        for change in entry.get("changes", []):
            if change.get("field") in {"comments", "live_comments"}:
                await _handle_comment(change.get("value") or {})
    return {"status": "ok"}
