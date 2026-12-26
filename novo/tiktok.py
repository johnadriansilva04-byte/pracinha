"""TikTok: OAuth do dono + postagem via Content Posting API.

Mesmo desenho do youtube.py: /tiktok/auth manda o dono autorizar uma
vez, o token (access + refresh) fica no cofre, e o publicador chama
publicar() como mais um canal. O vídeo sobe por PULL_FROM_URL — a URL
pública do bucket posts serve direto, sem multipart.
"""

import os
import time
import urllib.parse

import httpx

import cofre

AUTH_URL = "https://www.tiktok.com/v2/auth/authorize/"
TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
API = "https://open.tiktokapis.com/v2"
ESCOPO = "video.publish,video.upload,user.info.basic"
COFRE, OBJETO = "docs", "tiktok-token.json"


def _client_key() -> str:
    return (os.environ.get("TIKTOK_CLIENT_KEY") or "").strip()


def _client_secret() -> str:
    return (os.environ.get("TIKTOK_CLIENT_SECRET") or "").strip()


def _redirect_uri() -> str:
    base = (os.environ.get("PUBLIC_URL") or "").rstrip("/")
    return f"{base}/tiktok/callback"


def _state_segredo() -> str:
    return (os.environ.get("APP_SECRET") or os.environ.get("KIT_SEGREDO")
            or "pracinha").strip()


def configurado() -> bool:
    return bool(_client_key() and _client_secret())


def url_de_autorizacao() -> str:
    """Link que o dono abre logado na conta dona do canal."""
    import hashlib
    estado = (f"{int(time.time())}:"
              f"{hashlib.sha256(_state_segredo().encode()).hexdigest()[:12]}")
    q = urllib.parse.urlencode({
        "client_key": _client_key(),
        "redirect_uri": _redirect_uri(),
        "response_type": "code",
        "scope": ESCOPO,
        "state": estado,
    })
    return f"{AUTH_URL}?{q}"


def _tokens() -> dict:
    return cofre.ler(COFRE, OBJETO, dict, padrao={})


def _gravar(dados: dict) -> None:
    cofre.gravar(COFRE, OBJETO, dados)


def _state_valido(state: str) -> bool:
    try:
        quando = int(str(state).split(":", 1)[0])
    except Exception:
        return False
    # janela de 15 min: o dono clica, autoriza e volta
    return 0 <= time.time() - quando <= 900


def _pede_token(campos: dict) -> dict:
    corpo = {
        "client_key": _client_key(),
        "client_secret": _client_secret(),
        "grant_type": "authorization_code",
        **campos,
    }
    r = httpx.post(TOKEN_URL, data=corpo, timeout=30)
    dados = r.json()
    if r.status_code != 200 or dados.get("error"):
        raise RuntimeError(f"tiktok token HTTP {r.status_code}: {str(dados)[:200]}")
    return dados


def trocar_codigo(code: str) -> bool:
    dados = _pede_token({"code": code, "redirect_uri": _redirect_uri()})
    if not dados.get("access_token"):
        return False
    _gravar({**_tokens(), **dados, "_ts": time.time()})
    return True


def _access_token() -> str:
    dados = _tokens()
    if not dados.get("access_token"):
        raise RuntimeError("tiktok sem token: falta /tiktok/auth")
    # access dura ~24h; renova com refresh quando vencido
    if dados.get("expires_in") and time.time() > float(dados.get("_ts") or 0) + float(dados["expires_in"]) - 300:
        if not dados.get("refresh_token"):
            raise RuntimeError("tiktok: access vencido e sem refresh")
        novo = _pede_token({"grant_type": "refresh_token",
                            "refresh_token": dados["refresh_token"]})
        if not novo.get("access_token"):
            raise RuntimeError(f"tiktok refresh falhou: {str(novo)[:200]}")
        dados = {**dados, **novo, "_ts": time.time()}
        _gravar(dados)
    return dados["access_token"]


def autorizado() -> bool:
    return bool(_tokens().get("refresh_token") or _tokens().get("access_token"))


def _opcoes_privacidade(token: str) -> list:
    """Query Creator Info: a API só aceita privacy_level que o criador listou."""
    r = httpx.post(f"{API}/post/publish/creator_info/query/",
                   headers={"Authorization": f"Bearer {token}"},
                   timeout=30)
    dados = r.json()
    if r.status_code != 200 or dados.get("error", {}).get("code") not in (None, "ok"):
        raise RuntimeError(f"tiktok creator_info HTTP {r.status_code}: {str(dados)[:300]}")
    return ((dados.get("data") or {}).get("privacy_level_options") or [])


def _privacidade(token: str) -> str:
    """App não auditado só posta privado: prefere SELF_ONLY; se o
    criador não oferecer, cai na primeira opção ou SELF_ONLY."""
    opcoes = _opcoes_privacidade(token)
    lista = []
    for op in opcoes:
        if isinstance(op, str) and op:
            lista.append(op)
        elif isinstance(op, dict):
            lista.extend(str(x) for x in (op.get("options") or []))
            if op.get("privacy_level"):
                lista.append(str(op["privacy_level"]))
    if "SELF_ONLY" in lista:
        return "SELF_ONLY"
    return lista[0] if lista else "SELF_ONLY"


def _plano_upload(tamanho: int) -> tuple:
    """(chunk_size, total_chunk_count) nas regras do TikTok:
    até 64MB vai inteiro num chunk só; acima disso o último chunk
    absorve o resto (até 128MB) e o count é floor(size/chunk)."""
    if tamanho <= 64 * 1024 * 1024:
        return tamanho, 1
    maximo = 64 * 1024 * 1024
    count = (tamanho + maximo - 1) // maximo
    return tamanho // count, count


def _enviar_arquivo(upload_url: str, video: bytes,
                    chunk_size: int, count: int) -> None:
    """Sobe o mp4 em blocos pro upload_url que o init devolveu."""
    total = len(video)
    for i in range(count):
        ini = i * chunk_size
        fim = total if i == count - 1 else min(ini + chunk_size, total)
        pedaco = video[ini:fim]
        r = httpx.put(upload_url, content=pedaco, timeout=600,
                      headers={"Content-Type": "video/mp4",
                               "Content-Length": str(len(pedaco)),
                               "Content-Range":
                                   f"bytes {ini}-{fim - 1}/{total}"})
        if r.status_code not in (200, 201, 204, 206):
            raise RuntimeError(
                f"tiktok upload bloco {i} HTTP {r.status_code}: "
                f"{r.text[:200]}")


def publicar(video_url: str, legenda: str) -> str:
    """FILE_UPLOAD: baixa o mp4 do bucket e empurra pro TikTok.

    PULL_FROM_URL exigiria verificar o domínio do Supabase no portal —
    domínio que não é nosso. O upload direto não depende de DNS.
    """
    token = _access_token()
    video = httpx.get(video_url, timeout=300,
                      follow_redirects=True).content
    if not video:
        raise RuntimeError("tiktok: vídeo vazio")
    titulo = (legenda or "Pracinha").replace("\n", " ")[:2200]
    chunk_size, count = _plano_upload(len(video))
    corpo = {
        "post_info": {
            "title": titulo,
            "privacy_level": _privacidade(token),
            "disable_duet": False,
            "disable_comment": False,
            "disable_stitch": False,
            "is_aigc": True,
        },
        "source_info": {
            "source": "FILE_UPLOAD",
            "video_size": len(video),
            "chunk_size": chunk_size,
            "total_chunk_count": count,
        },
    }
    r = httpx.post(f"{API}/post/publish/video/init/",
                   headers={"Authorization": f"Bearer {token}",
                            "Content-Type": "application/json; charset=UTF-8"},
                   json=corpo, timeout=60)
    dados = r.json()
    erro = dados.get("error") or {}
    if (r.status_code == 403
            and erro.get("code") == "unaudited_client_can_only_post_to_private_accounts"):
        # App sem auditoria e conta pública: post direto é barrado.
        # Cai pro rascunho — o vídeo cai na caixa do TikTok e o dono
        # termina de postar pelo app. Mesmo escopo, mesma API.
        return _rascunho(token, video, chunk_size, count)
    if r.status_code != 200 or erro.get("code") not in (None, "ok"):
        raise RuntimeError(f"tiktok init HTTP {r.status_code}: {str(dados)[:300]}")
    info = dados.get("data") or {}
    pid = info.get("publish_id")
    upload_url = info.get("upload_url")
    if not pid or not upload_url:
        raise RuntimeError(f"tiktok init sem publish_id/upload_url: {str(dados)[:300]}")
    _enviar_arquivo(upload_url, video, chunk_size, count)
    return f"tiktok:{pid}"


def _rascunho(token: str, video: bytes, chunk_size: int,
              count: int) -> str:
    """video.upload: manda o mp4 pro inbox do TikTok como rascunho."""
    corpo = {"source_info": {
        "source": "FILE_UPLOAD",
        "video_size": len(video),
        "chunk_size": chunk_size,
        "total_chunk_count": count,
    }}
    r = httpx.post(f"{API}/post/publish/inbox/video/init/",
                   headers={"Authorization": f"Bearer {token}",
                            "Content-Type": "application/json; charset=UTF-8"},
                   json=corpo, timeout=60)
    dados = r.json()
    if r.status_code != 200 or (dados.get("error") or {}).get("code") not in (None, "ok"):
        raise RuntimeError(f"tiktok rascunho HTTP {r.status_code}: {str(dados)[:300]}")
    info = dados.get("data") or {}
    pid = info.get("publish_id")
    upload_url = info.get("upload_url")
    if not pid or not upload_url:
        raise RuntimeError(f"tiktok rascunho sem ids: {str(dados)[:300]}")
    _enviar_arquivo(upload_url, video, chunk_size, count)
    return f"tiktok:rascunho:{pid}"
