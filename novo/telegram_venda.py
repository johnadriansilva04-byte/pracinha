"""Menu público de venda do bot Telegram (@pracinha21_bot).

Estranho que chega com /start ou oi recebe boas-vindas curtas e
botões de link. Presença e sentinela continuam só do dono: este
módulo nunca atende chat reservado nem expõe função interna.
"""
import re
import unicodedata

BOAS_VINDAS = (
    "Fala! Aqui é o Pracinha.\n"
    "Autonomia intelectual e soberania: teu próprio aplicativo, "
    "sem mensalidade e sem depender de agência.\n"
    "Escolhe aí:"
)

TECLADO = [
    [{"text": "🚀 Fila do Código — R$ 97,99",
      "url": "https://pracinha.online/codigo"}],
    [{"text": "📘 Ebook Método Pracinha — R$ 49,99",
      "url": "https://pracinha.online/metodo"}],
    [{"text": "🛒 Vitrine",
      "url": "https://collshp.com/pracinhafeb?view=storefront"},
     {"text": "🔬 ScienceChat",
      "url": "https://sciencechat.pracinha.online"}],
    [{"text": "🔗 Todos os links",
      "url": "https://pracinha.online/links"}],
]

_SAUDACOES = {"/start", "start", "oi", "ola", "menu", "/menu",
              "ajuda", "/ajuda"}


def _normalizar(texto: str) -> str:
    limpo = unicodedata.normalize("NFKD", str(texto or "").strip().lower())
    limpo = "".join(c for c in limpo if not unicodedata.combining(c))
    limpo = re.sub(r"@[a-z0-9_]+", "", limpo).strip()
    return limpo.strip("!. ")


def eh_saudacao(texto: str) -> bool:
    limpo = _normalizar(texto)
    return limpo in _SAUDACOES or limpo.startswith("/start ")


def payload(chat: str) -> dict:
    return {
        "chat_id": chat,
        "text": BOAS_VINDAS,
        "disable_web_page_preview": True,
        "reply_markup": {"inline_keyboard": TECLADO},
    }


def atender(mensagem: dict, chats_reservados=(), api=None) -> bool:
    """True se mandou o menu. Dono/presença e grupo nunca entram."""
    chat_info = (mensagem or {}).get("chat") or {}
    chat = str(chat_info.get("id") or "")
    tipo = str(chat_info.get("type") or "private")
    reservados = {str(c) for c in chats_reservados if str(c or "")}
    if not chat or chat in reservados or tipo != "private":
        return False
    if not eh_saudacao(str((mensagem or {}).get("text") or "")):
        return False
    if api is None:
        return False
    resposta = api("sendMessage", payload(chat)) or {}
    return bool(resposta.get("ok", True))
