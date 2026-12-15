"""Generates the reply text sent back to the customer."""

import os
from pathlib import Path

from openai import AsyncOpenAI

from acervo import buscar as buscar_acervo
from acervo import como_contexto

DOSSIE = Path(__file__).with_name("dossie.md")


def _dossie() -> str:
    return DOSSIE.read_text(encoding="utf-8").strip() if DOSSIE.exists() else ""


DEFAULT_PROMPT = (
    "You are the assistant of a small business. Answer the customer in Brazilian "
    "Portuguese, in at most 3 short sentences, in a friendly and objective tone. "
    "If you don't know something, say that a human will follow up."
)


CF_BASE = "https://api.cloudflare.com/client/v4/accounts/{}/ai/v1"
CF_DEFAULT_MODEL = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"


def _client() -> tuple[AsyncOpenAI, str] | None:
    cf_token = os.environ.get("CF_API_TOKEN")
    cf_account = os.environ.get("CF_ACCOUNT_ID")
    if cf_token and cf_account:
        return (
            AsyncOpenAI(base_url=CF_BASE.format(cf_account), api_key=cf_token),
            os.environ.get("LLM_MODEL", CF_DEFAULT_MODEL),
        )

    key = os.environ.get("MODEL_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if not key:
        return None
    return (
        AsyncOpenAI(base_url=os.environ.get("LLM_BASE_URL", "https://api.meta.ai/v1"), api_key=key),
        os.environ.get("LLM_MODEL", "muse-spark-1.3"),
    )


def _fallback_reply(channel: str) -> str:
    return os.environ.get("FALLBACK_REPLY") or f"Recebemos sua mensagem no {channel} e já vamos responder. Obrigado!"


async def _contexto_do_acervo(text: str) -> str:
    try:
        return como_contexto(await buscar_acervo(text))
    except Exception as exc:  # acervo fora do ar não pode derrubar o atendimento
        print(f"[brain] acervo indisponivel: {exc}", flush=True)
        return ""


async def generate_reply(
    text: str, channel: str = "instagram", history: list[dict] | None = None
) -> str:
    configured = _client()
    if configured is None:
        return _fallback_reply(channel)
    client, model = configured

    system = os.environ.get("BUSINESS_PROMPT", DEFAULT_PROMPT)
    dossie = _dossie()
    if dossie:
        system = f"{system}\n\n{dossie}"
    contexto = await _contexto_do_acervo(text)
    if contexto:
        system = f"{system}\n\n{contexto}"

    messages = [{"role": "system", "content": system}]
    messages.extend(history or [])
    messages.append({"role": "user", "content": text})

    try:
        response = await client.chat.completions.create(
            model=model, messages=messages, max_tokens=int(os.environ.get("LLM_MAX_TOKENS", "160"))
        )
    except Exception as exc:  # a bad key or a provider hiccup must not drop the DM
        print(f"[brain] falha no modelo: {exc}", flush=True)
        return _fallback_reply(channel)

    reply = (response.choices[0].message.content or "").strip()
    return reply or _fallback_reply(channel)
