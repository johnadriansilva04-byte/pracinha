"""Menu público de venda do bot Telegram (@pracinha21_bot).

Estranho que chega com /start ou oi recebe boas-vindas curtas e
botões de link. Presença e sentinela continuam só do dono: este
módulo nunca atende chat reservado nem expõe função interna.
"""
import re
import unicodedata
from datetime import datetime, timezone

BOAS_VINDAS = (
    "Fala! Aqui é o Pracinha.\n"
    "Autonomia intelectual e soberania: teu próprio aplicativo, "
    "sem mensalidade e sem depender de agência.\n"
    "Lembra como eram bons os desenhos da tua infância? "
    "Já imaginou teu filho consumindo isso no século XXI?\n"
    "Escolhe aí:"
)

KIDS_TEXTO = (
    "🧒 Pracinha Kids — Pracinha em Ação\n"
    "Tu lembra como era bom acordar pra ver desenho? "
    "Agora imagina teu filho consumindo esse tipo de conteúdo "
    "no século XXI: história do dia, pintar, achar o escondido "
    "e aprender brincando.\n"
    "Estamos preparando o app. Registrei teu interesse — "
    "por enquanto, fica no hub:"
)
KIDS_CALLBACK = "venda:kids"

TECLADO = [
    [{"text": "🚀 Fila do Código — R$ 97,99",
      "url": "https://pracinha.online/codigo"}],
    [{"text": "📘 Ebook Método Pracinha — R$ 49,99",
      "url": "https://pracinha.online/metodo"}],
    [{"text": "🛒 Vitrine",
      "url": "https://collshp.com/pracinhafeb?view=storefront"},
     {"text": "🔬 ScienceChat",
      "url": "https://sciencechat.pracinha.online"}],
    [{"text": "🧒 Pracinha Kids — Pracinha em Ação",
      "callback_data": KIDS_CALLBACK}],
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


def registrar_interesse_kids(chat: str, usuario: dict = None) -> bool:
    """Guarda interesse no Kids no cofre, sem duplicar o mesmo chat."""
    try:
        import cofre
        dados = cofre.ler("docs", "kids-interesse.json", dict, padrao={})
        if not isinstance(dados, dict):
            dados = {}
        interessados = dados.get("interessados")
        if not isinstance(interessados, list):
            interessados = []
        if not any(str(i.get("chat")) == str(chat)
                   for i in interessados if isinstance(i, dict)):
            usuario = usuario or {}
            interessados.append({
                "chat": str(chat),
                "username": str(usuario.get("username") or ""),
                "nome": str(usuario.get("first_name") or ""),
                "quando": datetime.now(timezone.utc).isoformat(),
                "origem": "telegram",
            })
            dados["interessados"] = interessados
            cofre.gravar("docs", "kids-interesse.json", dados)
        return True
    except Exception as exc:
        print(f"[telegram] ERRO_ALTO registrando interesse Kids: {exc}",
              flush=True)
        return False


def atender_callback(callback: dict, chats_reservados=(), api=None,
                     registrar=None) -> bool:
    """Botão Kids: registra interesse e leva ao hub (app sem URL pública)."""
    cb = callback or {}
    if str(cb.get("data") or "") != KIDS_CALLBACK or api is None:
        return False
    mensagem = cb.get("message") or {}
    chat_info = mensagem.get("chat") or {}
    chat = str(chat_info.get("id") or "")
    tipo = str(chat_info.get("type") or "private")
    reservados = {str(c) for c in chats_reservados if str(c or "")}
    if not chat or chat in reservados or tipo != "private":
        return False
    (registrar or registrar_interesse_kids)(chat, cb.get("from") or {})
    api("answerCallbackQuery", {"callback_query_id": cb.get("id") or ""})
    resposta = api("sendMessage", {
        "chat_id": chat,
        "text": KIDS_TEXTO,
        "disable_web_page_preview": True,
        "reply_markup": {"inline_keyboard": [[
            {"text": "🔗 Abrir o hub do Pracinha",
             "url": "https://pracinha.online/links"}]]},
    }) or {}
    return bool(resposta.get("ok", True))
