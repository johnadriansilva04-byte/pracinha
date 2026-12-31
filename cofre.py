"""O JSON que mora no Supabase Storage: ler e gravar num lugar só.

Cada módulo repetia a mesma chamada HTTP, com o mesmo timeout e o mesmo
tratamento de erro. Aqui a regra é uma: sem nuvem configurada, o vazio do tipo
pedido (ou o `padrao` que o módulo já tinha em memória).
"""

import json
import os
import time
import threading
import uuid

import httpx

_CLIENTE: httpx.Client | None = None
_TRAVA = threading.Lock()


def _cliente() -> httpx.Client:
    """Cliente único: o painel lê uma dúzia de objetos por visita, e sem
    isto cada leitura abria uma conexão TLS nova."""
    global _CLIENTE
    if _CLIENTE is None:
        with _TRAVA:
            if _CLIENTE is None:
                _CLIENTE = httpx.Client(
                    timeout=15,
                    limits=httpx.Limits(max_connections=16,
                                        max_keepalive_connections=8),
                )
    return _CLIENTE


def chave() -> tuple[str, str]:
    """Endereço e chave do Supabase, quando existem."""
    url = (os.environ.get("SUPABASE_URL") or "").strip().rstrip("/")
    return url, (os.environ.get("SUPABASE_KEY") or "").strip()


def reserva_se_preciso(timeout: float = 8) -> bool:
    """Supabase principal fora do ar e reserva configurada: assume a reserva.

    Troca SUPABASE_URL/SUPABASE_KEY pelo par SUPABASE_RESERVA_* por
    processo, antes de qualquer modulo ler o env. Reserva so entra
    quando o principal nao responde; sem reserva no env, nao faz nada.
    """
    rurl = (os.environ.get("SUPABASE_RESERVA_URL") or "").strip().rstrip("/")
    rkey = (os.environ.get("SUPABASE_RESERVA_KEY") or "").strip()
    if not (rurl and rkey):
        return False
    url, key = chave()
    if not (url and key) or url == rurl:
        return False
    try:
        # Objeto inexistente de proposito: projeto saudavel responde
        # 400/404; projeto restrito por cota responde 402 ate em listagem
        # que passa. O /bucket lista 200 mesmo restrito, entao o ping tem
        # que bater na superficie que o cofre usa de verdade.
        resposta = httpx.get(
            f"{url}/storage/v1/object/docs/__ping__",
            headers={"apikey": key, "Authorization": f"Bearer {key}"},
            timeout=min(timeout, 10),
        )
        if resposta.status_code not in (402,) and resposta.status_code < 500:
            return False
    except Exception:
        pass
    os.environ["SUPABASE_URL"] = rurl
    os.environ["SUPABASE_KEY"] = rkey
    print(f"[cofre] supabase principal fora, assumindo reserva {rurl}", flush=True)
    return True


def _e_nao_existe(resposta) -> bool:
    """O Supabase devolve 400 (não 404) pra objeto inexistente:
    {"statusCode":"404","code":"NoSuchKey"}. Isso é ausência normal,
    não erro — não merece linha de log a cada leitura."""
    if resposta.status_code != 400:
        return False
    try:
        corpo = resposta.json()
    except Exception:
        return False
    return str(corpo.get("code") or "") in ("NoSuchKey", "NoSuchBucket") \
        or corpo.get("statusCode") == 404


_ESPERAS = (0.4, 1.2)


def _pedir(metodo: str, url: str, tentativas: int, timeout: float, **kw):
    """Uma chamada ao cofre, com margem pra soluço de rede.

    28/12/2026: handshake SSL estourando e EOF no meio da leitura
    (`youtube-token.json`, depois `longo-roteiros.json`) derrubavam a
    volta inteira e acordavam o dono, com o cofre íntegro — na volta
    seguinte lia normal. Soluço transitório se resolve aqui, com
    retry curto, em vez de virar erro. Timeout por tentativa limitado
    a 10s pra 3 tentativas não travarem o loop mais que a chamada
    única antiga (30s). HTTP 5xx também repete; 4xx é resposta, não
    soluço. Gravar é upsert do mesmo conteúdo: repetir é idempotente.
    """
    por_tentativa = min(timeout, 10) if tentativas > 1 else timeout
    ultimo = None
    for i in range(tentativas):
        try:
            resposta = getattr(_cliente(), metodo)(
                url, timeout=por_tentativa, **kw)
        except Exception as exc:
            ultimo = exc
        else:
            if resposta.status_code < 500 or i == tentativas - 1:
                return resposta
            ultimo = RuntimeError(f"HTTP {resposta.status_code}")
        if i < tentativas - 1:
            time.sleep(_ESPERAS[min(i, len(_ESPERAS) - 1)])
    raise ultimo


def ler(cofre: str, objeto: str, tipo: type = dict, padrao=None,
        timeout: float = 30, estrito: bool = False):
    """O JSON do objeto, ou `padrao` quando a nuvem não responde.

    `estrito=True` é pra quem grava de volta o que leu (estoque de
    roteiros, token): cofre configurado mas ilegível levanta
    `cofre ilegivel` em vez de devolver vazio — vazio falso fazia o
    healthz dizer "sem roteiro"/"youtube sem autorização" com o
    estoque intacto no cofre (26/12/2026, DNS do Supabase fora), e
    um adicionar() sobre a leitura vazia apagava o estoque inteiro
    na gravação. Sem nuvem configurada continua vazio, sem exceção.
    Objeto que ainda não existe (404/NoSuchKey) também é vazio."""
    vazio = padrao if padrao is not None else tipo()
    url, chave_ = chave()
    if not (url and chave_):
        return vazio
    try:
        # Retry só no estrito: é quem levanta erro e acorda o dono;
        # leitura comum devolve vazio e a próxima volta relê, e o
        # painel (timeout=3) não pode ficar 3x mais lento.
        resposta = _pedir(
            "get", f"{url}/storage/v1/object/{cofre}/{objeto}",
            tentativas=3 if estrito else 1, timeout=timeout,
            headers={"apikey": chave_, "Authorization": f"Bearer {chave_}"},
            params={"t": uuid.uuid4().hex},
        )
        if resposta.status_code == 200:
            dados = resposta.json()
            if isinstance(dados, tipo):
                return dados
            print(f"[cofre] {objeto}: tipo inesperado, usando vazio", flush=True)
            if estrito:
                raise RuntimeError(
                    f"cofre ilegivel ({objeto}), nao uso copia local: "
                    f"tipo inesperado {type(dados).__name__}")
        elif resposta.status_code == 404 or _e_nao_existe(resposta):
            pass
        else:
            print(f"[cofre] ler {objeto}: HTTP {resposta.status_code}", flush=True)
            if estrito:
                raise RuntimeError(
                    f"cofre ilegivel ({objeto}), nao uso copia local: "
                    f"HTTP {resposta.status_code}")
    except RuntimeError:
        raise
    except Exception as exc:
        print(f"[cofre] ler {objeto} falhou: {type(exc).__name__} {exc}", flush=True)
        if estrito:
            raise RuntimeError(
                f"cofre ilegivel ({objeto}), nao uso copia local: {exc}")
    return vazio


def gravar(cofre: str, objeto: str, dados, timeout: float = 30) -> bool:
    """Sobe o JSON. `True` quando a nuvem aceitou; sem nuvem, `False`."""
    url, chave_ = chave()
    if not (url and chave_):
        return False
    try:
        resposta = _pedir(
            "post", f"{url}/storage/v1/object/{cofre}/{objeto}",
            tentativas=3, timeout=timeout,
            headers={
                "apikey": chave_,
                "Authorization": f"Bearer {chave_}",
                "Content-Type": "application/json",
                "x-upsert": "true",
            },
            content=json.dumps(dados, ensure_ascii=False).encode(),
        )
        if resposta.status_code >= 300:
            print(f"[cofre] gravar {objeto}: HTTP {resposta.status_code}", flush=True)
        return resposta.status_code < 300
    except Exception as exc:
        print(f"[cofre] gravar {objeto} falhou: {type(exc).__name__} {exc}", flush=True)
        return False
