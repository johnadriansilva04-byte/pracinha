"""Webhook server: receives WhatsApp / Instagram events and answers them."""

import os
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, HTTPException, Request, Response

from brain import generate_reply

GRAPH_URL = "https://graph.facebook.com/v25.0"
VERIFY_TOKEN = lambda: os.environ.get("META_VERIFY_TOKEN", "change-me")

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
    if params.get("hub.mode") == "subscribe" and params.get("hub.verify_token") == VERIFY_TOKEN():
        return Response(params.get("hub.challenge", ""), media_type="text/plain")
    raise HTTPException(status_code=403, detail="verify token mismatch")


async def send_whatsapp_text(to: str, text: str) -> httpx.Response | None:
    if _dry_run():
        print(f"[DRY_RUN] whatsapp -> {to}: {text}", flush=True)
        return None
    return await _http.post(
        f"{GRAPH_URL}/{os.environ['WHATSAPP_PHONE_NUMBER_ID']}/messages",
        headers={"Authorization": f"Bearer {os.environ['WHATSAPP_TOKEN']}"},
        json={
            "messaging_product": "whatsapp",
            "to": to,
            "type": "text",
            "text": {"body": text},
        },
    )


async def reply_to_comment(comment_id: str, text: str) -> httpx.Response | None:
    if _dry_run():
        print(f"[DRY_RUN] instagram reply -> {comment_id}: {text}", flush=True)
        return None
    return await _http.post(
        f"{GRAPH_URL}/{comment_id}/replies",
        headers={"Authorization": f"Bearer {os.environ['IG_ACCESS_TOKEN']}"},
        data={"message": text},
    )


@app.get("/webhook/whatsapp")
async def verify_whatsapp(request: Request) -> Response:
    return _verify(request)


@app.post("/webhook/whatsapp")
async def whatsapp_webhook(request: Request) -> dict:
    body = await request.json()
    for entry in body.get("entry", []):
        for change in entry.get("changes", []):
            for message in change.get("value", {}).get("messages", []):
                text = (message.get("text") or {}).get("body")
                if message.get("type") != "text" or not text:
                    continue
                reply = await generate_reply(text, channel="whatsapp")
                await send_whatsapp_text(message["from"], reply)
    return {"status": "ok"}


@app.get("/webhook/instagram")
async def verify_instagram(request: Request) -> Response:
    return _verify(request)


@app.post("/webhook/instagram")
async def instagram_webhook(request: Request) -> dict:
    body = await request.json()
    for entry in body.get("entry", []):
        for change in entry.get("changes", []):
            if change.get("field") != "comments":
                continue
            value = change.get("value", {})
            text = value.get("text")
            if not text:
                continue
            reply = await generate_reply(text, channel="instagram")
            await reply_to_comment(value["id"], reply)
    return {"status": "ok"}
