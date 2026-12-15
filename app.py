"""Instagram DM auto-reply webhook.

Meta sends a notification when someone messages (or comments on) the
Instagram professional account; this server answers through the
Instagram Messaging API.
"""

import os
from collections import deque
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, HTTPException, Request, Response

from brain import generate_reply

GRAPH_URL = "https://graph.instagram.com/v27.0"

_seen_mids: deque[str] = deque(maxlen=1000)
_http = httpx.AsyncClient(timeout=15)


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    await _http.aclose()


app = FastAPI(lifespan=lifespan)


def _dry_run() -> bool:
    return os.environ.get("DRY_RUN", "").lower() in {"1", "true", "yes"}


def _verify(request: Request) -> Response:
    params = request.query_params
    if params.get("hub.mode") == "subscribe" and params.get("hub.verify_token") == os.environ.get("META_VERIFY_TOKEN"):
        return Response(params.get("hub.challenge", ""), media_type="text/plain")
    raise HTTPException(status_code=403, detail="verify token mismatch")


async def send_dm(igsid: str, text: str) -> httpx.Response | None:
    if _dry_run():
        print(f"[DRY_RUN] DM -> {igsid}: {text}", flush=True)
        return None
    return await _http.post(
        f"{GRAPH_URL}/{os.environ.get('IG_ID', 'me')}/messages",
        headers={"Authorization": f"Bearer {os.environ['IG_ACCESS_TOKEN']}"},
        json={"recipient": {"id": igsid}, "message": {"text": text}},
    )


async def reply_to_comment(comment_id: str, text: str) -> httpx.Response | None:
    if _dry_run():
        print(f"[DRY_RUN] comment reply -> {comment_id}: {text}", flush=True)
        return None
    return await _http.post(
        f"{GRAPH_URL}/{comment_id}/replies",
        headers={"Authorization": f"Bearer {os.environ['IG_ACCESS_TOKEN']}"},
        data={"message": text},
    )


async def _handle_dm(event: dict) -> None:
    message = event.get("message") or {}
    mid = message.get("mid")
    if not mid or mid in _seen_mids:
        return
    _seen_mids.append(mid)

    # Echoes are our own outgoing messages coming back through the webhook.
    if message.get("is_echo") or message.get("is_self"):
        return
    text = message.get("text")
    sender = (event.get("sender") or {}).get("id")
    if not text or not sender:
        return

    reply = await generate_reply(text, channel="instagram")
    await send_dm(sender, reply)


async def _handle_comment(value: dict) -> None:
    text = value.get("text")
    if not text or not value.get("id"):
        return
    reply = await generate_reply(text, channel="instagram")
    await reply_to_comment(value["id"], reply)


@app.get("/webhook")
async def verify(request: Request) -> Response:
    return _verify(request)


@app.post("/webhook")
async def webhook(request: Request) -> dict:
    body = await request.json()
    for entry in body.get("entry", []):
        for event in entry.get("messaging", []):
            await _handle_dm(event)
        for change in entry.get("changes", []):
            if change.get("field") in {"comments", "live_comments"}:
                await _handle_comment(change.get("value") or {})
    return {"status": "ok"}
