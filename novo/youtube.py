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
import urllib.error
import urllib.parse
import urllib.request

import cofre

# upload publica; force-ssl lê e responde comentários (o funil do
# YouTube). O dono autoriza os dois de uma vez em /youtube/auth.
ESCOPO = ("https://www.googleapis.com/auth/youtube.upload "
          "https://www.googleapis.com/auth/youtube.force-ssl")
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
COFRE, OBJETO = "docs", "youtube-token.json"


def _limpar_env(valor) -> str:
    # .env com aspas (YOUTUBE_CLIENT_ID="123...apps...") nao pode
    # mandar as aspas pro Google: client_id com aspas nao existe
    # la e o refresh volta invalid_client.
    texto = (valor or "").strip()
    while len(texto) >= 2 and texto[0] == texto[-1] \
            and texto[0] in ("'", '"'):
        texto = texto[1:-1].strip()
    return texto


def _client_id() -> str:
    return _limpar_env(os.environ.get("YOUTUBE_CLIENT_ID"))


def _client_secret() -> str:
    return _limpar_env(os.environ.get("YOUTUBE_CLIENT_SECRET"))


def _erro_token(exc) -> RuntimeError:
    """Falha no endpoint de token, com a causa acionavel.

    invalid_client (01/01/2027): o Google nao reconhece o
    client_id do .env -- cliente apagado/trocado no Google Cloud
    ou valor errado na maquina. Reautorizar com o mesmo cliente
    nao resolve; corrige o cliente primeiro. invalid_grant e o
    refresh token caido: ai sim /youtube/auth resolve. Nunca
    inclui segredo nem token na mensagem, so o formato do id.
    """
    bruto = exc.read().decode("utf-8", "replace")[:400]
    try:
        dados = json.loads(bruto or "{}")
    except Exception:
        dados = {}
    erro = str(dados.get("error") or "").strip()
    detalhe = str(dados.get("error_description") or "").strip()
    if erro == "invalid_client":
        cid = _client_id()
        formato = ("ok" if cid.endswith(".apps.googleusercontent.com")
                   else "estranho")
        return RuntimeError(
            "youtube: cliente OAuth recusado pelo Google "
            f"(invalid_client: {detalhe or 'client_id nao encontrado'}; "
            f"formato do YOUTUBE_CLIENT_ID {formato}, "
            f"{len(cid)} caracteres). Confira no Google Cloud se o "
            "cliente existe e se YOUTUBE_CLIENT_ID/SECRET do .env da "
            "maquina sao dele (sem aspas), reinicie o bot; "
            "reautorizar nao resolve ate corrigir o cliente. "
            "Trocou o cliente, faca /youtube/auth de novo.")
    if erro == "invalid_grant":
        return RuntimeError(
            "youtube: refresh token recusado pelo Google "
            f"(invalid_grant: {detalhe or 'revogado ou expirado'}); "
            "faca /youtube/auth de novo.")
    return RuntimeError(
        f"youtube: token recusado HTTP {exc.code}: "
        f"{erro or bruto[:200] or 'sem detalhe'}")


def _redirect_uri() -> str:
    base = (os.environ.get("PUBLIC_URL") or "").rstrip("/")
    return f"{base}/youtube/callback"


def _state_segredo() -> str:
    return (os.environ.get("APP_SECRET") or os.environ.get("KIT_SEGREDO")
            or "pracinha").strip()


def configurado() -> bool:
    return bool(_client_id() and _client_secret())


def _tokens() -> dict:
    # Estrito: token ilegível não é "sem autorização" (26/12/2026 o
    # DNS do cofre caiu e o healthz acusou o YouTube). Quem chama
    # autorizado() já trata exceção; o motivo vira o erro real.
    dados = cofre.ler(COFRE, OBJETO, dict, padrao={}, estrito=True)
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
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            dados = json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as exc:
        raise _erro_token(exc) from None
    if not dados.get("refresh_token"):
        return False
    dados["obtido_em"] = time.time()
    _gravar_tokens(dados)
    return True


def _access_token(forcar=False) -> str:
    """Access token válido; renova quando vence ou, com
    forcar, mesmo com cache válido (401 = cache invalidado)."""
    dados = _tokens()
    if not dados.get("refresh_token"):
        raise RuntimeError("youtube: sem autorização do dono "
                           "(faça /youtube/auth primeiro)")
    if not forcar and dados.get("access_token") and \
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
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            novo = json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as exc:
        raise _erro_token(exc) from None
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


BLOCO_UPLOAD = 8 * 1024 * 1024   # PUT retomável em blocos de 8 MB


def _sessao_resumivel(token: str, tamanho: int, metadados: dict) -> str:
    """Abre a sessão retomável e devolve a URI de upload."""
    corpo = json.dumps(metadados).encode()
    req = urllib.request.Request(
        f"{UPLOAD_URL}?uploadType=resumable&part=snippet,status",
        data=corpo, method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": "video/mp4",
            "X-Upload-Content-Length": str(tamanho),
        })
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.headers.get("Location") or ""
    except urllib.error.HTTPError as exc:
        detalhe = exc.read().decode("utf-8", "replace")[:400]
        raise RuntimeError(f"youtube sessão HTTP {exc.code}: {detalhe}")


def _retomar_em(uri: str, token: str, tamanho: int):
    """Até onde o YouTube recebeu: (próximo byte, resposta final ou None).

    A resposta final vem preenchida quando o servidor já tem o arquivo
    inteiro — o PUT chegou e só a resposta se perdeu no caminho.
    """
    req = urllib.request.Request(
        uri, data=b"", method="PUT",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Length": "0",
            "Content-Range": f"bytes */{tamanho}",
        })
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return tamanho, json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as exc:
        if exc.code == 308:
            faixa = (exc.headers.get("Range") or "").strip()
            if faixa.startswith("bytes=0-"):
                return int(faixa.split("-")[-1]) + 1, None
            return 0, None
        raise


def _enviar_blocos(uri: str, video: bytes, token: str,
                   quedas: int = 5) -> dict:
    """PUT em blocos com Content-Range; o último devolve o vídeo.

    Broken pipe no meio do envio não perde o upload: pergunta ao
    servidor quanto ele tem e continua dali. Sem isso um reel grande
    falhava inteiro no primeiro tranco da conexão.
    """
    tamanho = len(video)
    inicio = 0
    falhas = 0
    while inicio < tamanho:
        bloco = video[inicio:inicio + BLOCO_UPLOAD]
        fim = inicio + len(bloco) - 1
        req = urllib.request.Request(
            uri, data=bloco, method="PUT",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "video/mp4",
                "Content-Length": str(len(bloco)),
                "Content-Range": f"bytes {inicio}-{fim}/{tamanho}",
            })
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                if fim == tamanho - 1:
                    return json.loads(r.read().decode() or "{}")
                inicio = fim + 1
                falhas = 0
        except urllib.error.HTTPError as exc:
            if exc.code == 308:
                faixa = (exc.headers.get("Range") or "").strip()
                if faixa.startswith("bytes=0-"):
                    inicio = int(faixa.split("-")[-1]) + 1
                    continue
                inicio = 0
                continue
            detalhe = exc.read().decode("utf-8", "replace")[:400]
            raise RuntimeError(f"youtube upload HTTP {exc.code}: {detalhe}")
        except Exception as exc:
            falhas += 1
            if falhas > quedas:
                raise RuntimeError(
                    f"youtube upload caiu {falhas}x no mesmo envio: {exc}")
            time.sleep(min(2 ** falhas, 20))
            inicio, pronto = _retomar_em(uri, token, tamanho)
            if pronto is not None:
                return pronto
    raise RuntimeError("youtube upload: arquivo vazio")


def publicar(video_url: str, titulo: str, descricao: str) -> str:
    """Sobe o vídeo pro canal e devolve o id do YouTube.

    Upload retomável em blocos de 8 MB: o multipart inteiro num POST
    só caía com broken pipe em arquivo de reel; a sessão retomável
    é o jeito oficial e ainda retoma se a conexão cair no meio.
    YouTube exige os campos madeForKids e privacyStatus explícitos.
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
            # Rótulo de IA ligado também no YouTube (ordem do dono):
            # sem ele a declaração de conteúdo sintético não vai.
            "containsSyntheticMedia": True,
        },
    }
    uri = _sessao_resumivel(token, len(video), metadados)
    if not uri:
        raise RuntimeError("youtube: sessão retomável sem URI")
    dados = _enviar_blocos(uri, video, token)
    vid = dados.get("id")
    if not vid:
        raise RuntimeError(f"youtube upload sem id: {str(dados)[:300]}")
    return f"https://www.youtube.com/watch?v={vid}"


# --- comentários: o funil do YouTube responde público, sem DM ---

API = "https://www.googleapis.com/youtube/v3"


def _com_refresh(fazer):
    """Roda a chamada; 401 força UM refresh e repete uma vez.
    Persistindo, o erro sai com o detalhe real do Google —
    aí é refresh caído e o dono reautoriza em /youtube/auth."""
    # Token fora do try: se quem falha e o refresh (ex.:
    # invalid_client), o erro sobe com a causa real, sem repetir
    # o refresh nem disfarcar de "401 apos refresh".
    token = _access_token()
    try:
        return fazer(token)
    except urllib.error.HTTPError as exc:
        if exc.code != 401:
            raise
        exc.read()
    token = _access_token(forcar=True)
    try:
        return fazer(token)
    except urllib.error.HTTPError as exc:
        detalhe = exc.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(
            f"youtube HTTP {exc.code} após refresh: {detalhe}")


def _get_api(caminho: str, params: dict, teto=30) -> dict:
    url = f"{API}/{caminho}?{urllib.parse.urlencode(params)}"
    def fazer(token):
        req = urllib.request.Request(
            url, headers={"Authorization": f"Bearer {token}"})
        with urllib.request.urlopen(req, timeout=teto) as r:
            return json.loads(r.read().decode() or "{}")
    return _com_refresh(fazer)


def _post_api(caminho: str, dados: dict, teto=30) -> dict:
    # `part` é parâmetro de query, não do corpo: dentro do JSON o
    # YouTube devolve 400 unexpectedPart (bug que calava o funil).
    parte = dados.pop("part", "")
    url = f"{API}/{caminho}"
    if parte:
        url += f"?{urllib.parse.urlencode({'part': parte})}"
    corpo = json.dumps(dados).encode()
    def fazer(token):
        req = urllib.request.Request(
            url, data=corpo, method="POST",
            headers={"Authorization": f"Bearer {token}",
                     "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=teto) as r:
            return json.loads(r.read().decode() or "{}")
    try:
        return _com_refresh(fazer)
    except urllib.error.HTTPError as exc:
        detalhe = exc.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(
            f"youtube POST {caminho} HTTP {exc.code}: {detalhe}")

_CANAL_ID = {"id": "", "em": 0.0}


def canal_id() -> str:
    """Id do canal da conta autorizada (channels.list?mine=true).

    Cache de 1h: o funil chama isso a cada varredura de comentários
    e sem cache seriam ~300 consultas/dia só pra repetir o mesmo id.
    """
    if _CANAL_ID["id"] and time.time() - _CANAL_ID["em"] < 3600:
        return _CANAL_ID["id"]
    dados = _get_api("channels", {"part": "id", "mine": "true"})
    itens = dados.get("items") or []
    if not itens:
        raise RuntimeError("youtube: canal não encontrado pra essa conta")
    _CANAL_ID["id"] = str(itens[0].get("id") or "")
    _CANAL_ID["em"] = time.time()
    return _CANAL_ID["id"]


def comentarios(video_id: str = "", maximo: int = 30) -> list[dict]:
    """Comentários dos vídeos do canal (ou de um vídeo só).

    Devolve threads com texto, autor, ids e flag de resposta nossa —
    o funil decide o que responder sem repetir.
    """
    params = {
        "part": "snippet,replies", "maxResults": maximo,
        "order": "time", "textFormat": "plainText",
    }
    if video_id:
        params["videoId"] = video_id
    else:
        params["allThreadsRelatedToChannelId"] = canal_id()
    dados = _get_api("commentThreads", params)
    saida = []
    for thread in dados.get("items") or []:
        topo = thread.get("snippet", {}).get("topLevelComment", {})
        snip = topo.get("snippet") or {}
        replies = (thread.get("replies") or {}).get("comments") or []
        saida.append({
            "thread_id": thread.get("id"),
            "video_id": ((thread.get("snippet") or {})
                         .get("videoId") or ""),
            "comentario_id": topo.get("id"),
            "autor": snip.get("authorDisplayName") or "",
            "texto": snip.get("textDisplay") or "",
            "quando": snip.get("publishedAt") or "",
            "respondeu": bool(replies),
        })
    return saida


def responder(thread_id: str, texto: str) -> str:
    """Resposta pública no comentário. Devolve o id da resposta."""
    dados = _post_api("comments", {
        "part": "snippet",
        "snippet": {
            "parentId": thread_id,
            "textOriginal": (texto or "")[:10000],
        },
    })
    return str((dados.get("snippet") or {}).get("parentId")
               or dados.get("id") or "")


def curtir(video_id: str) -> None:
    """Like no vídeo (videos.rate é POST sem corpo; grava o like
    pessoal da conta, não conta no placar público do vídeo)."""
    url = (f"{API}/videos/rate?"
           f"{urllib.parse.urlencode({'id': video_id, 'rating': 'like'})}")
    def fazer(token):
        req = urllib.request.Request(
            url, data=b"", method="POST",
            headers={"Authorization": f"Bearer {token}"})
        with urllib.request.urlopen(req, timeout=30) as r:
            r.read()
    try:
        _com_refresh(fazer)
    except urllib.error.HTTPError as exc:
        detalhe = exc.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"youtube rate HTTP {exc.code}: {detalhe}")
