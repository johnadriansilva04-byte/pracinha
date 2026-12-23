"""YouTube como canal de publicação: OAuth do dono + upload.

A YOUTUBE_KEY (API key) só lê dados públicos — buscar vídeo é com ela.
Publicar exige OAuth 2.0: o dono autoriza uma vez em /youtube/auth,
o Google devolve o código em /youtube/callback, e o refresh token
fica no cofre (docs/youtube-token.json). Dali em diante o publicador
sobe os mesmos vídeos da grade, nos mesmos horários do Instagram
e da Página — sem ninguém tocar em nada.
"""
import hashlib
import hmac
import json
import os
import time
import urllib.parse
import urllib.request

import cofre

ESCOPO = "https://www.googleapis.com/auth/youtube.upload"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://upload.googleapis.com/upload/youtube/v3/videos"
COFRE, OBJETO = "docs", "youtube-token.json"


def _client_id() -> str:
    return (os.environ.get("YOUTUBE_CLIENT_ID") or "").strip()


def _client_secret() -> str:
    return (os.environ.get("YOUTUBE_CLIENT_SECRET") or "").strip()


def _redirect_uri() -> str:
    base = (os.environ.get("PUBLIC_URL") or "").rstrip("/")
    return f"{base}/youtube/callback"


def _state_segredo() -> str:
    return (os.environ.get("APP_SECRET") or os.environ.get("KIT_SEGREDO")
            or "pracinha").strip()


def configurado() -> bool:
    return bool(_client_id() and _client_secret())


def _tokens() -> dict:
    dados = cofre.ler(COFRE, OBJETO, dict, padrao={})
    return dados if isinstance(dados, dict) else {}


def _gravar_tokens(dados: dict) -> None:
    cofre.gravar(COFRE, OBJETO, dados)


def autorizado() -> bool:
    """Tem refresh token guardado? Sem ele o canal não entra na grade."""
    return bool(_tokens().get("refresh_token"))


# --- OAuth: o dono autoriza uma vez, o resto é máquina ---

def url_de_autorizacao() -> str:
    """Link que o dono abre logado na conta dona do canal."""
    estado = f"{int(time.time())}:{hashlib.sha256(_state_segredo().encode()).hexdigest()[:12]}"
    q = urllib.parse.urlencode({
        "client_id": _client_id(),
        "redirect_uri": _redirect_uri(),
        "response_type": "code",
        "scope": ESCOPO,
        "access_type": "offline",
        "prompt": "consent",
        "state": estado,
    })
    return f"{AUTH_URL}?{q}"


def _state_valido(state: str) -> bool:
    try:
        quando = int(str(state).split(":", 1)[0])
    except Exception:
        return False
    # janela de 15 min: o dono clica, autoriza e volta
    return 0 <= time.time() - quando <= 900


def trocar_codigo(code: str) -> bool:
    """Troca o code por tokens e guarda o refresh no cofre."""
    corpo = urllib.parse.urlencode({
        "code": code,
        "client_id": _client_id(),
        "client_secret": _client_secret(),
        "redirect_uri": _redirect_uri(),
        "grant_type": "authorization_code",
    }).encode()
    req = urllib.request.Request(TOKEN_URL, data=corpo, method="POST",
                                 headers={"Content-Type":
                                          "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=30) as r:
        dados = json.loads(r.read().decode() or "{}")
    if not dados.get("refresh_token"):
        return False
    dados["obtido_em"] = time.time()
    _gravar_tokens(dados)
    return True


def _access_token() -> str:
    """Access token válido; renova com o refresh quando vence."""
    dados = _tokens()
    if not dados.get("refresh_token"):
        raise RuntimeError("youtube: sem autorização do dono "
                           "(faça /youtube/auth primeiro)")
    if dados.get("access_token") and \
            float(dados.get("expira_em") or 0) > time.time() + 60:
        return dados["access_token"]
    corpo = urllib.parse.urlencode({
        "refresh_token": dados["refresh_token"],
        "client_id": _client_id(),
        "client_secret": _client_secret(),
        "grant_type": "refresh_token",
    }).encode()
    req = urllib.request.Request(TOKEN_URL, data=corpo, method="POST",
                                 headers={"Content-Type":
                                          "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=30) as r:
        novo = json.loads(r.read().decode() or "{}")
    if not novo.get("access_token"):
        raise RuntimeError("youtube: refresh recusado "
                           f"({novo.get('error') or 'sem token'})")
    dados.update({
        "access_token": novo["access_token"],
        "expira_em": time.time() + float(novo.get("expires_in") or 3600),
    })
    _gravar_tokens(dados)
    return dados["access_token"]


# --- upload: os mesmos vídeos da grade, como se fosse Shorts ---

def _baixar_video(url: str, teto_mb: int = 400) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Pracinha/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        dados = r.read(teto_mb * 1024 * 1024 + 1)
    if len(dados) > teto_mb * 1024 * 1024:
        raise RuntimeError("youtube: vídeo maior que o teto")
    return dados


def publicar(video_url: str, titulo: str, descricao: str) -> str:
    """Sobe o vídeo pro canal e devolve o id do YouTube.

    uploadType=multipart: metadados + bytes num POST só — suficiente
    pros reels de ~10-25 MB da grade. YouTube exige os campos
    madeForKids e privacyStatus explícitos.
    """
    token = _access_token()
    video = _baixar_video(video_url)
    metadados = {
        "snippet": {
            "title": (titulo or "Pracinha")[:100],
            "description": (descricao or "")[:5000],
            "categoryId": "27",  # Educação
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False,
        },
    }
    limite = "pracinha" + hashlib.sha1(video[:64]).hexdigest()[:12]
    json_meta = json.dumps(metadados).encode()
    corpo = (
        f"--{limite}\r\n"
        "Content-Type: application/json; charset=UTF-8\r\n\r\n"
    ).encode() + json_meta + (
        f"\r\n--{limite}\r\n"
        "Content-Type: video/mp4\r\n\r\n"
    ).encode() + video + f"\r\n--{limite}--\r\n".encode()
    req = urllib.request.Request(
        f"{UPLOAD_URL}?uploadType=multipart&part=snippet,status",
        data=corpo, method="POST",
        headers={"Authorization": f"Bearer {token}",
                 "Content-Type": f"multipart/related; boundary={limite}"})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            dados = json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as exc:
        detalhe = exc.read().decode("utf-8", "replace")[:400]
        raise RuntimeError(f"youtube upload HTTP {exc.code}: {detalhe}")
    vid = dados.get("id")
    if not vid:
        raise RuntimeError(f"youtube upload sem id: {str(dados)[:300]}")
    return f"https://www.youtube.com/watch?v={vid}"
