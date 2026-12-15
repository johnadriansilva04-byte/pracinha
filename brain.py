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


async def generate_reply(text: str, channel: str = "whatsapp") -> str:
    client = _client()
    if client is None:
        return _fallback_reply(channel)

    response = await client.responses.create(
        model=os.environ.get("LLM_MODEL", "muse-spark-1.3"),
        instructions=os.environ.get("BUSINESS_PROMPT", DEFAULT_PROMPT),
        input=text,
    )
    reply = (response.output_text or "").strip()
    return reply or _fallback_reply(channel)
