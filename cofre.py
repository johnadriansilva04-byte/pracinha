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
        resposta = _cliente().get(
            f"{url}/storage/v1/object/{cofre}/{objeto}",
            headers={"apikey": chave_, "Authorization": f"Bearer {chave_}"},
            params={"t": uuid.uuid4().hex},
            timeout=timeout,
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
        resposta = _cliente().post(
            f"{url}/storage/v1/object/{cofre}/{objeto}",
            headers={
                "apikey": chave_,
                "Authorization": f"Bearer {chave_}",
                "Content-Type": "application/json",
                "x-upsert": "true",
            },
            content=json.dumps(dados, ensure_ascii=False).encode(),
            timeout=timeout,
        )
        if resposta.status_code >= 300:
            print(f"[cofre] gravar {objeto}: HTTP {resposta.status_code}", flush=True)
        return resposta.status_code < 300
    except Exception as exc:
        print(f"[cofre] gravar {objeto} falhou: {type(exc).__name__} {exc}", flush=True)
        return False
