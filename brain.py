"""Generates the reply text sent back to the customer."""

import os

from openai import AsyncOpenAI

DEFAULT_PROMPT = (
    "You are the assistant of a small business. Answer the customer in Brazilian "
    "Portuguese, in at most 3 short sentences, in a friendly and objective tone. "
    "If you don't know something, say that a human will follow up."
)


def _client() -> AsyncOpenAI | None:
    key = os.environ.get("MODEL_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if not key:
        return None
    return AsyncOpenAI(
        base_url=os.environ.get("LLM_BASE_URL", "https://api.meta.ai/v1"),
        api_key=key,
    )


def _fallback_reply(channel: str) -> str:
    return os.environ.get("FALLBACK_REPLY") or f"Recebemos sua mensagem no {channel} e já vamos responder. Obrigado!"


async def generate_reply(
    text: str, channel: str = "instagram", history: list[dict] | None = None
) -> str:
    client = _client()
    if client is None:
        return _fallback_reply(channel)

    messages = [{"role": "system", "content": os.environ.get("BUSINESS_PROMPT", DEFAULT_PROMPT)}]
    messages.extend(history or [])
    messages.append({"role": "user", "content": text})

    response = await client.chat.completions.create(
        model=os.environ.get("LLM_MODEL", "muse-spark-1.3"),
        messages=messages,
    )
    reply = (response.choices[0].message.content or "").strip()
    return reply or _fallback_reply(channel)
