"""Apaga o acervo antigo (fila, histórico e vídeos) com cópia antes.

O vídeo mudou de qualidade: post velho na fila é defeito esperando a
hora de publicar. A cópia da fila fica no mesmo cofre, com carimbo de
hora, e o comando sem `--confirmar` só mostra o que sairia. Vídeo no
Storage não tem lixeira: sai de vez, e por isso o padrão é só mostrar.
"""
from __future__ import annotations

import os
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import httpx

import posts

LOTE = 100
TETO_LISTA = 5000


def _marca() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def _sai(item: dict, ate: str | None) -> bool:
    if not ate:
        return True
    return str(item.get("quando") or "")[:10] <= ate


def _resumo(itens: list[dict], sair: list[dict]) -> dict:
    return {"total": len(itens), "sai": len(sair),
            "fica": len(itens) - len(sair),
            "exemplos": [i.get("id") for i in sair[:5]]}


def plano(ate: str | None = None, fila: bool = True,
          publicados: bool = False) -> dict:
    """O que sairia e o que ficaria — sem tocar em nada."""
    da_fila = posts._ler() if fila else []
    do_historico = posts._ler_publicados() if publicados else []
    return {"fila": _resumo(da_fila, [i for i in da_fila if _sai(i, ate)]),
            "publicados": _resumo(do_historico,
                                  [i for i in do_historico if _sai(i, ate)])}


def limpar(ate: str | None = None, fila: bool = True, publicados: bool = False,
           confirmar: bool = False) -> dict:
    resumo = plano(ate=ate, fila=fila, publicados=publicados)
    if not confirmar:
        return dict(resumo, apagado=False, confirmado=False)
    marca = _marca()
    if fila:
        itens = posts._ler()
        posts._gravar_em(f"fila-posts.bak-{marca}.json",
                         posts.DATA_DIR / f"posts.bak-{marca}.jsonl", itens)
        posts._gravar([i for i in itens if not _sai(i, ate)])
    if publicados:
        itens = posts._ler_publicados()
        posts._gravar_em(f"posts-publicados.bak-{marca}.json",
                         posts.DATA_DIR / f"publicados.bak-{marca}.jsonl", itens)
        posts._gravar_publicados([i for i in itens if not _sai(i, ate)])
    return dict(resumo, apagado=True, confirmado=True, copia=marca)


def _cofre() -> tuple[str, str, str]:
    url, chave = posts._cofre()
    if not url or not chave:
        raise RuntimeError("Supabase não configurado (SUPABASE_URL/SUPABASE_KEY)")
    # POSTS_BUCKET é o balde dos JSONs do cofre (docs), nunca o dos
    # vídeos: cair nele aqui apagaria acervo, não vídeo velho.
    balde = (os.environ.get("POSTS_BUCKET_PUBLICO") or "posts").strip()
    return url, chave, balde


def _listar(url: str, chave: str, balde: str) -> list[dict]:
    """Todos os objetos do balde, paginados: a API devolve 1000 por vez."""
    cabecalho = {"apikey": chave, "Authorization": f"Bearer {chave}"}
    itens, salto = [], 0
    while salto < TETO_LISTA:
        resposta = httpx.post(
            f"{url}/storage/v1/object/list/{balde}",
            headers=cabecalho,
            json={"prefix": "", "limit": 1000, "offset": salto,
                  "sortBy": {"column": "name", "order": "asc"}},
            timeout=30,
        )
        resposta.raise_for_status()
        lote = [i for i in resposta.json() if isinstance(i, dict) and i.get("name")]
        itens += lote
        if len(lote) < 1000:
            break
        salto += 1000
    return itens


def _apagar(url: str, chave: str, balde: str, nomes: list[str]) -> int:
    cabecalho = {"apikey": chave, "Authorization": f"Bearer {chave}"}
    apagados = 0
    for inicio in range(0, len(nomes), LOTE):
        resposta = httpx.request(
            "DELETE", f"{url}/storage/v1/object/{balde}",
            headers=cabecalho, json={"prefixes": nomes[inicio:inicio + LOTE]},
            timeout=60,
        )
        resposta.raise_for_status()
        apagados += len(nomes[inicio:inicio + LOTE])
    return apagados


def _quando(item: dict) -> str:
    return str(item.get("updated_at") or item.get("created_at") or "")[:10]


def videos(ate: str | None = None, confirmar: bool = False) -> dict:
    """Apaga os arquivos do balde. Sem lixeira: só com --confirmar."""
    url, chave, balde = _cofre()
    itens = _listar(url, chave, balde)
    alvo = [i for i in itens if not ate or _quando(i) <= ate]
    resumo = {"balde": balde, "total": len(itens), "sai": len(alvo),
              "mb": round(sum(int((i.get("metadata") or {}).get("size") or 0)
                              for i in alvo) / 1_048_576, 1),
              "exemplos": [i["name"] for i in alvo[:5]]}
    if not confirmar or not alvo:
        return dict(resumo, apagado=False)
    marca = _marca()
    posts._gravar_em(f"videos-apagados-{marca}.json",
                     posts.DATA_DIR / f"videos-apagados-{marca}.jsonl", alvo)
    apagados = _apagar(url, chave, balde, [i["name"] for i in alvo])
    return dict(resumo, apagado=True, apagados=apagados, lista=marca)


_DATA_NOME = re.compile(r"20\d{2}-\d{2}-\d{2}")
FUSO = ZoneInfo("America/Sao_Paulo")


def _velho(item: dict, hoje) -> bool:
    """Vídeo que já não publica mais: data da vaga no nome já passou,
    ou arquivo solto sem data com mais de 2 dias (clipe/temp do motor).
    JSON nunca sai; subpasta nunca sai (comercial/ é material do site);
    hoje e futuro ficam, mesmo criados dias antes (estoque)."""
    nome = str(item.get("name") or "")
    if not nome or "/" in nome or nome.lower().endswith(".json"):
        return False
    if not (item.get("metadata") or {}).get("size"):
        return False
    achada = _DATA_NOME.search(nome)
    if achada:
        return achada.group(0) < hoje.isoformat()
    criado = _quando(item)
    return bool(criado) and criado < (hoje - timedelta(days=2)).isoformat()


def desafogar(hoje=None) -> dict:
    """Libera o cofre quando o Supabase devolve 402 (cota do plano free).

    30/12/2026: o balde público acumulou 506 mp4 (1,86 GB) porque vídeo
    publicado nunca era apagado; passou de 1 GB do free, o Supabase
    restringiu o projeto e todo JSON do cofre virou 402 — fila, longo e
    token ilegíveis, grade parada. Listar/apagar segue permitido mesmo
    restrito; baixar/subir, não. Apaga só o velho (ver `_velho`), guarda
    a lista do que saiu e devolve o resumo pro healthz. A restrição em
    si só cai quando o uso volta pra baixo da cota no ciclo — por isso
    isto roda também como rotina, não só no 402: balde pequeno sempre.
    """
    hoje = hoje or datetime.now(FUSO).date()
    url, chave, balde = _cofre()
    itens = _listar(url, chave, balde)
    alvo = [i for i in itens if _velho(i, hoje)]
    resumo = {"balde": balde, "total": len(itens), "sai": len(alvo),
              "mb": round(sum(int((i.get("metadata") or {}).get("size") or 0)
                              for i in alvo) / 1_048_576, 1),
              "quando": datetime.now(FUSO).isoformat(timespec="seconds")}
    if not alvo:
        return dict(resumo, apagado=False, apagados=0)
    marca = _marca()
    posts._gravar_em(f"videos-apagados-{marca}.json",
                     posts.DATA_DIR / f"videos-apagados-{marca}.jsonl", alvo)
    apagados = _apagar(url, chave, balde, [i["name"] for i in alvo])
    return dict(resumo, apagado=True, apagados=apagados, lista=marca)
