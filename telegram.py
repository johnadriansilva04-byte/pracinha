"""Canal do dono no Telegram: menu, vídeo e aviso, sem depender do WhatsApp.

O Telegram é a ponte mais simples para mandar arquivo: o bot baixa vídeo de até
20 MB direto, sem número oficial e sem burocracia da Meta.
"""

import os
import threading
from pathlib import Path

import httpx

import posts
import zap

API = "https://api.telegram.org"
VISTOS_OBJETO = "telegram_vistos.json"
VISTOS_ARQUIVO = Path("telegram_vistos.json")
_TRAVA = threading.Lock()


def responder_callback(callback: dict) -> None:
    """Botão apertado: a escolha entra no fluxo como se tivesse sido digitada."""
    if not token():
        return
    try:
        httpx.post(
            f"{API}/bot{token()}/answerCallbackQuery",
            json={"callback_query_id": callback.get("id") or ""},
            timeout=15,
        )
    except Exception:
        pass
    chat = str(((callback.get("message") or {}).get("chat") or {}).get("id") or "")
    escolha = str(callback.get("data") or "")
    if not (chat and escolha):
        return
    recado = tratar_mensagem({"chat": {"id": chat}, "text": escolha})
    if recado:
        enviar(chat, recado, botoes_do_chat(chat))


def primeira_vez(update_id) -> bool:
    """O Telegram repete o update quando a resposta demora: atende uma vez só."""
    chave = str(update_id or "").strip()
    if not chave:
        return True
    with _TRAVA:
        vistos = posts._ler_de(VISTOS_OBJETO, VISTOS_ARQUIVO)
        if any(str(v.get("id")) == chave for v in vistos):
            return False
        vistos.append({"id": chave, "quando": zap._agora()})
        posts._gravar_em(VISTOS_OBJETO, VISTOS_ARQUIVO, vistos[-400:])
        return True


def token() -> str:
    return (os.environ.get("TELEGRAM_TOKEN") or "").strip()


def segredo() -> str:
    return (os.environ.get("TELEGRAM_SECRET") or "").strip()


def autorizado(chat_id: str) -> bool:
    dono = (os.environ.get("TELEGRAM_DONO") or "").strip()
    if not dono:
        return True
    return str(chat_id).strip() == dono


def botoes_do_chat(chat_id: str) -> list[list[dict]]:
    guardado = zap.passo_de(str(chat_id))
    if not guardado:
        return []
    passo, dados = guardado[0], guardado[1]
    return zap.botoes_do_passo(passo, dados)


def enviar(chat_id: str, texto: str, botoes: list[list[dict]] | None = None) -> bool:
    if not token():
        print("[telegram] sem TELEGRAM_TOKEN: não consegui responder", flush=True)
        return False
    corpo = {"chat_id": chat_id, "text": texto[:4000], "disable_web_page_preview": True}
    if botoes:
        corpo["reply_markup"] = {"inline_keyboard": botoes}
    try:
        resposta = httpx.post(
            f"{API}/bot{token()}/sendMessage",
            json=corpo,
            timeout=20,
        )
    except Exception as exc:
        print(f"[telegram] falha ao responder: {exc}", flush=True)
        return False
    if resposta.status_code >= 300:
        print(f"[telegram] resposta recusada: {resposta.status_code} {resposta.text[:200]}", flush=True)
        return False
    return True


def baixar(file_id: str) -> bytes | None:
    """getFile devolve o caminho; o arquivo vem de outra URL."""
    if not token() or not file_id:
        return None
    try:
        meta = httpx.get(
            f"{API}/bot{token()}/getFile", params={"file_id": file_id}, timeout=20
        )
        if meta.status_code >= 300:
            print(f"[telegram] arquivo não encontrado: {meta.status_code}", flush=True)
            return None
        caminho = ((meta.json() or {}).get("result") or {}).get("file_path") or ""
        if not caminho:
            return None
        arquivo = httpx.get(f"{API}/file/bot{token()}/{caminho}", timeout=180)
        if arquivo.status_code >= 300:
            print(f"[telegram] download recusado: {arquivo.status_code}", flush=True)
            return None
        return arquivo.content
    except Exception as exc:
        print(f"[telegram] falha no download: {exc}", flush=True)
        return None


def tratar_mensagem(mensagem: dict) -> str | None:
    """Texto vira menu; vídeo vira entrada na fila de corte."""
    chat = str((mensagem.get("chat") or {}).get("id") or "")
    if not chat or not autorizado(chat):
        return None
    video = mensagem.get("video") or {}
    documento = mensagem.get("document") or {}
    if not video and str(documento.get("mime_type") or "").startswith("video"):
        video = documento
    if video.get("file_id"):
        return zap.receber_video(
            chat, str(video["file_id"]), str(mensagem.get("caption") or ""), baixar=baixar
        )
    fotos = mensagem.get("photo") or []
    if fotos:
        maior = fotos[-1] if isinstance(fotos, list) else fotos
        if maior.get("file_id"):
            return zap.receber_foto(chat, str(maior["file_id"]), baixar=baixar)
    if str(documento.get("mime_type") or "").startswith("image") and documento.get("file_id"):
        return zap.receber_foto(chat, str(documento["file_id"]), baixar=baixar)

    texto = str(mensagem.get("text") or "").strip()
    if texto:
        return zap.tratar(chat, texto)
    return "Manda texto ou vídeo."


def configurar(url_base: str) -> dict:
    """Aponta o webhook do bot para este serviço."""
    if not token():
        return {"ok": False, "erro": "sem TELEGRAM_TOKEN"}
    corpo = {"url": f"{url_base.rstrip('/')}/telegram", "allowed_updates": ["message"]}
    if segredo():
        corpo["secret_token"] = segredo()
    try:
        resposta = httpx.post(f"{API}/bot{token()}/setWebhook", json=corpo, timeout=20)
        return resposta.json()
    except Exception as exc:
        return {"ok": False, "erro": str(exc)}


if __name__ == "__main__":
    import sys

    base = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("PUBLIC_URL", "")
    print(configurar(base))
