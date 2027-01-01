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


def _graca_dias() -> int:
    try:
        return max(0, int(os.environ.get("RETENCAO_PUBLICADO_DIAS") or 2))
    except ValueError:
        return 2


def _teto_mb() -> float:
    try:
        return float(os.environ.get("COFRE_TETO_MB") or 900)
    except ValueError:
        return 900.0


def _nomes_referenciados(item: dict) -> set:
    """Basenames de mídia que um item da fila/publicados aponta."""
    nomes = set()
    for campo in ("imagem", "capa", "video", "filme"):
        valor = str(item.get(campo) or "").split("?")[0].rstrip("/")
        if valor:
            nomes.add(valor.rsplit("/", 1)[-1])
    return nomes


def _data_item(item: dict) -> str:
    return str(item.get("publicado_em") or item.get("quando") or "")[:10]


def _classificar(itens, fila, publicados, hoje, emergencia=False):
    """(alvo, protegidos, motivos) da retenção de mídia publicada.

    Regra (01/01/2027): sai SÓ mídia de episódio publicado/cancelado
    fora da graça (RETENCAO_PUBLICADO_DIAS, padrão 2 — container do
    Instagram e retry parcial ainda buscam a URL depois do recibo) e
    temp sem data com +7 dias sem referência. Mídia de fila viva
    (fila/publicando/barrado/erro), de hoje/futuro, JSON e subpasta
    (comercial/ é material do site) nunca sai. Antes saía tudo com
    data passada no nome — inclusive episódio não publicado que o
    retry ainda precisava — e o publicado de ontem sumia hoje.

    Emergência (402 com controle ilegível/vazio suspeito e bucket
    acima do teto): sem como provar publicado, sai só o datado com
    +7 dias, que já não é retry de vaga nenhuma. Fora da emergência,
    controle ilegível = não apaga nada (fail-closed).
    """
    vivos, encerrados = set(), {}
    for item in fila or []:
        if not isinstance(item, dict):
            continue
        if item.get("status") in ("cancelado", "duplicado"):
            for nome in _nomes_referenciados(item):
                encerrados[nome] = _data_item(item)
        else:
            vivos |= _nomes_referenciados(item)
    for item in publicados or []:
        if isinstance(item, dict):
            for nome in _nomes_referenciados(item):
                encerrados[nome] = _data_item(item)
    limite_publicado = (hoje - timedelta(days=_graca_dias())).isoformat()
    limite_emergencia = (hoje - timedelta(days=7)).isoformat()
    alvo, protegidos, motivos = [], 0, {}
    for item in itens:
        nome = str(item.get("name") or "")
        if (not nome or "/" in nome or nome.lower().endswith(".json")
                or not (item.get("metadata") or {}).get("size")):
            protegidos += 1
            continue
        if nome in vivos:
            protegidos += 1
            motivos["fila-viva"] = motivos.get("fila-viva", 0) + 1
            continue
        achada = _DATA_NOME.search(nome)
        data_nome = achada.group(0) if achada else ""
        if data_nome and data_nome >= hoje.isoformat():
            protegidos += 1
            motivos["hoje-futuro"] = motivos.get("hoje-futuro", 0) + 1
            continue
        if nome in encerrados:
            if encerrados[nome] and encerrados[nome] <= limite_publicado:
                alvo.append(item)
                motivos["publicado-fora-da-graca"] = (
                    motivos.get("publicado-fora-da-graca", 0) + 1)
            else:
                protegidos += 1
                motivos["publicado-na-graca"] = (
                    motivos.get("publicado-na-graca", 0) + 1)
            continue
        if not data_nome:
            criado = _quando(item)
            if criado and criado < limite_emergencia:
                alvo.append(item)
                motivos["temp-velho-sem-referencia"] = (
                    motivos.get("temp-velho-sem-referencia", 0) + 1)
            else:
                protegidos += 1
            continue
        if emergencia and data_nome <= limite_emergencia:
            alvo.append(item)
            motivos["emergencia-datado-velho"] = (
                motivos.get("emergencia-datado-velho", 0) + 1)
        else:
            # Datado, passado, sem prova de publicado: pode ser retry
            # ou estoque cuja fila sumiu. Rotina não apaga.
            protegidos += 1
            motivos["sem-prova-de-publicado"] = (
                motivos.get("sem-prova-de-publicado", 0) + 1)
    return alvo, protegidos, motivos


def desafogar(hoje=None, emergencia: bool = False) -> dict:
    """Retenção da mídia publicada: balde pequeno sempre, sem apagar
    o que a grade ainda precisa.

    30/12/2026: o balde público acumulou 506 mp4 (1,86 GB) porque vídeo
    publicado nunca era apagado; passou de 1 GB do free, o Supabase
    restringiu o projeto e todo JSON do cofre virou 402 — fila, longo e
    token ilegíveis, grade parada. Listar/apagar segue permitido mesmo
    restrito; baixar/subir, não. A restrição em si só cai quando o uso
    volta pra baixo da cota no ciclo — por isso isto roda como rotina
    (1x/hora no servidor), não só no 402, e o resumo traz uso/teto/
    folga pro healthz avisar ANTES de estourar. Egress não se resolve
    apagando: se o 402 for egress, isto libera storage e o resto é
    esperar o ciclo ou separar controle/mídia (cofre.py).
    """
    hoje = hoje or datetime.now(FUSO).date()
    url, chave, balde = _cofre()
    itens = _listar(url, chave, balde)
    total_mb = round(sum(int((i.get("metadata") or {}).get("size") or 0)
                         for i in itens) / 1_048_576, 1)
    try:
        fila = posts._ler()
        publicados = posts._ler_publicados()
        controle_ok = True
    except Exception:
        fila, publicados, controle_ok = [], [], False
    # Controle vazio com bucket cheio é suspeito (402 lê vazio no
    # posts._ler): só vira emergência acima do teto, nunca na rotina.
    suspeito = not fila and not publicados and total_mb > _teto_mb()
    emergencia = emergencia or suspeito or not controle_ok and \
        total_mb > _teto_mb()
    alvo, protegidos, motivos = _classificar(
        itens, fila, publicados, hoje, emergencia=emergencia)
    resumo = {"balde": balde, "total": len(itens), "sai": len(alvo),
              "protegidos": protegidos, "motivos": motivos,
              "mb": round(sum(int((i.get("metadata") or {}).get("size")
                                  or 0) for i in alvo) / 1_048_576, 1),
              "total_mb": total_mb, "teto_mb": _teto_mb(),
              "folga_mb": round(_teto_mb() - total_mb, 1),
              "emergencia": bool(emergencia),
              "truncado": len(itens) >= TETO_LISTA,
              "quando": datetime.now(FUSO).isoformat(timespec="seconds")}
    if not alvo:
        return dict(resumo, apagado=False, apagados=0)
    marca = _marca()
    posts._gravar_em(f"videos-apagados-{marca}.json",
                     posts.DATA_DIR / f"videos-apagados-{marca}.jsonl", alvo)
    apagados = _apagar(url, chave, balde, [i["name"] for i in alvo])
    return dict(resumo, apagado=True, apagados=apagados, lista=marca)
