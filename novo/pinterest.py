"""Pinterest como canal de publicação: OAuth do dono + Pin de imagem.

Mesmo desenho do youtube.py: o dono autoriza uma vez em
/pinterest/auth, o Pinterest devolve o código em /pinterest/callback
e o refresh token fica no cofre (docs/pinterest-token.json). Dali em
diante o publicador sobe a capa do episódio como Pin, linkando pro
vídeo completo — o clique no Pin traz gente de volta pro YouTube.

A API do Pinterest não tem comentário nem mensagem: publicar é tudo
que ela permite pra conteúdo orgânico.
"""
import base64
import hashlib
import json
import os
import time
import urllib.parse
import urllib.request

import httpx

import cofre

AUTH_URL = "https://www.pinterest.com/oauth/"
TOKEN_URL = "https://api.pinterest.com/v5/oauth/token"
API = "https://api.pinterest.com/v5"
ESCOPO = "boards:read,boards:write,pins:read,pins:write"  # sem boards:write o POST /pins da 401 (26/12)
ESCOPOS_NECESSARIOS = frozenset(ESCOPO.split(","))
COFRE, OBJETO = "docs", "pinterest-token.json"


def _app_id() -> str:
    return (os.environ.get("PINTEREST_APP_ID") or "").strip()


def _app_secret() -> str:
    return (os.environ.get("PINTEREST_APP_SECRET") or "").strip()


def _redirect_uri() -> str:
    base = (os.environ.get("PUBLIC_URL") or "").rstrip("/")
    return f"{base}/pinterest/callback"


def _state_segredo() -> str:
    return (os.environ.get("APP_SECRET") or os.environ.get("KIT_SEGREDO")
            or "pracinha").strip()


def configurado() -> bool:
    return bool(_app_id() and _app_secret())


def _tokens() -> dict:
    dados = cofre.ler(COFRE, OBJETO, dict, padrao={})
    return dados if isinstance(dados, dict) else {}


def _gravar_tokens(dados: dict) -> None:
    cofre.gravar(COFRE, OBJETO, dados)


def _escopos(dados: dict) -> set:
    """Escopos gravados na autorização; vazio = token antigo, sem registro."""
    bruto = dados.get("scope") or dados.get("escopo") or ""
    if isinstance(bruto, (list, tuple)):
        bruto = ",".join(str(x) for x in bruto)
    return {x.strip() for x in str(bruto).replace(" ", ",").split(",")
            if x.strip()}


def precisa_reautorizar() -> bool:
    """Token existe mas não serve: escopo faltando ou 401 de escopo já visto.

    27/12: o dono reautorizou antes do deploy do escopo novo cair, o
    token ficou sem boards:write e cada episódio tentava de novo,
    preso na fila com 401. Token assim sai da grade até reautorizar
    em /pinterest/auth — refresh nunca adiciona escopo que não foi
    concedido.
    """
    dados = _tokens()
    if not dados.get("refresh_token"):
        return False
    if dados.get("escopo_insuficiente"):
        return True
    escopos = _escopos(dados)
    return bool(escopos) and not ESCOPOS_NECESSARIOS <= escopos


def autorizado() -> bool:
    """Refresh token guardado E com escopo pra publicar Pin."""
    return bool(_tokens().get("refresh_token")) and not precisa_reautorizar()


# --- OAuth: o dono autoriza uma vez, o resto é máquina ---

def url_de_autorizacao() -> str:
    """Link que o dono abre logado na conta que vai publicar."""
    estado = (f"{int(time.time())}:"
              f"{hashlib.sha256(_state_segredo().encode()).hexdigest()[:12]}")
    q = urllib.parse.urlencode({
        "client_id": _app_id(),
        "redirect_uri": _redirect_uri(),
        "response_type": "code",
        "scope": ESCOPO,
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


def _b64() -> str:
    return base64.b64encode(
        f"{_app_id()}:{_app_secret()}".encode()).decode()


def _token_request(dados: dict) -> dict:
    corpo = urllib.parse.urlencode(dados).encode()
    req = urllib.request.Request(
        TOKEN_URL, data=corpo, method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded",
                 "Authorization": f"Basic {_b64()}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode() or "{}")


def trocar_codigo(code: str) -> bool:
    """Troca o code por tokens e guarda o refresh no cofre."""
    dados = _token_request({
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": _redirect_uri(),
    })
    if not dados.get("refresh_token"):
        return False
    escopos = _escopos(dados)
    if escopos and not ESCOPOS_NECESSARIOS <= escopos:
        # Autorização voltou sem o escopo pedido: não grava token
        # torto por cima nem finge sucesso — o dono vê a página de
        # erro e reautoriza, em vez de o 401 aparecer no episódio.
        return False
    dados["obtido_em"] = time.time()
    dados["expira_em"] = time.time() + float(dados.get("expires_in")
                                             or 2592000)
    dados.pop("escopo_insuficiente", None)
    _gravar_tokens(dados)
    return True


def _access_token() -> str:
    """Access token válido; renova com o refresh quando vence."""
    dados = _tokens()
    if not dados.get("refresh_token"):
        raise RuntimeError("pinterest: sem autorização do dono "
                           "(faça /pinterest/auth primeiro)")
    if dados.get("access_token") and \
            float(dados.get("expira_em") or 0) > time.time() + 60:
        return dados["access_token"]
    novo = _token_request({
        "grant_type": "refresh_token",
        "refresh_token": dados["refresh_token"],
    })
    if not novo.get("access_token"):
        motivo = novo.get("message") or novo.get("error") or "?"
        raise RuntimeError(f"pinterest: refresh recusado ({motivo})")
    dados.update({
        "access_token": novo["access_token"],
        "refresh_token": novo.get("refresh_token")
        or dados["refresh_token"],
        "expira_em": time.time() + float(novo.get("expires_in") or 2592000),
    })
    _gravar_tokens(dados)
    return dados["access_token"]


# --- API v5: Pin de imagem com link pro vídeo ---

def _api(metodo: str, caminho: str, token: str, dados=None,
         teto=60) -> dict:
    req = httpx.request(
        metodo, f"{API}{caminho}",
        json=dados,
        headers={"Authorization": f"Bearer {token}"},
        timeout=teto)
    if req.status_code >= 300:
        texto = req.text[:300]
        if req.status_code == 401 and (
                "boards:write" in texto or "scope" in texto.lower()
                or '"code": 3' in texto or '"code":3' in texto):
            # 401 de escopo não se cura tentando de novo: marca o
            # token pra sair da grade até o dono reautorizar.
            dados = _tokens()
            dados["escopo_insuficiente"] = True
            _gravar_tokens(dados)
            raise RuntimeError(
                "pinterest sem escopo boards:write no token — "
                "reautorizar em /pinterest/auth")
        raise RuntimeError(
            f"pinterest {metodo} {caminho} HTTP {req.status_code}: "
            f"{texto}")
    return req.json() if req.content else {}


def _board_id(token: str) -> str:
    """Quadro de destino: PINTEREST_BOARD_ID ou o primeiro da conta."""
    fixo = (os.environ.get("PINTEREST_BOARD_ID") or "").strip()
    if fixo:
        return fixo
    dados = _api("GET", "/boards?page_size=100", token)
    itens = dados.get("items") or []
    if not itens:
        raise RuntimeError("pinterest: nenhuma board na conta — "
                           "cria uma no pinterest.com e tenta de novo")
    return str(itens[0].get("id"))


def publicar(capa_url: str, titulo: str, descricao: str,
             link: str = "") -> str:
    """Sobe a capa do episódio como Pin e devolve a URL do Pin.

    O Pin é foto (o formato que performa no Pinterest) e o `link`
    leva pro vídeo completo — normalmente o YouTube que acabou de
    subir no mesmo ciclo da grade.
    """
    if not capa_url:
        raise RuntimeError("pinterest: episódio sem capa pra virar Pin")
    token = _access_token()
    board = _board_id(token)
    pin = _api("POST", "/pins", token, {
        "board_id": board,
        "title": (titulo or "Pracinha")[:100],
        "description": (descricao or "")[:800],
        "link": (link or "")[:2048],
        "media_source": {
            "source_type": "image_url",
            "url": capa_url,
        },
    }, teto=60)
    pin_id = str(pin.get("id") or "")
    if not pin_id:
        raise RuntimeError(f"pinterest: pin sem id: {str(pin)[:300]}")
    return f"https://www.pinterest.com/pin/{pin_id}/"
