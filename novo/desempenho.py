"""Alcance por série: fecha o ciclo do aprendizado.

`aprendizado.py` sabe transformar métrica em memória, mas ninguém
alimentava ele — o alcance nunca era lido, então o cérebro aprendia
com o vazio. Aqui o Graph devolve o alcance dos últimos posts, cada
um é casado com a série pelo texto da legenda e o histórico fica no
cofre. Sem conta configurada devolve vazio: nuvem que falta não
derruba o laço.
"""
import time

import cofre

COFRE, OBJETO = "docs", "desempenho.json"
MAX = 500
ESPERA = 6 * 3600


def _ler() -> list:
    try:
        dados = cofre.ler(COFRE, OBJETO, list, padrao=[])
    except Exception:
        return []
    return dados if isinstance(dados, list) else []


def _gravar(itens: list) -> None:
    try:
        cofre.gravar(COFRE, OBJETO, itens[-MAX:])
    except Exception as exc:
        print(f"[desempenho] ERRO_ALTO gravando: {exc}", flush=True)


def _alcance(item: dict) -> int:
    """reach vem em insights.data[0].values[0].value; sem ele, zero."""
    try:
        for bloco in (item.get("insights") or {}).get("data") or []:
            for valor in bloco.get("values") or []:
                numero = valor.get("value")
                if isinstance(numero, (int, float)):
                    return int(numero)
    except Exception:
        pass
    return 0


def _serie_da_legenda(texto: str) -> str:
    try:
        import series as series_module

        return series_module.por_palavra(texto or "") or ""
    except Exception:
        return ""


def coletar(cfg, limite: int = 25, cliente=None) -> list:
    """Últimos posts com alcance. Sem conta configurada, lista vazia."""
    if not (cfg.ig_id and cfg.ig_token):
        return []
    import httpx

    params = {"fields": "id,caption,timestamp,insights.metric(reach)",
              "limit": str(limite), "access_token": cfg.ig_token}
    try:
        dono = cliente or httpx
        resposta = dono.get(f"{cfg.graph_url}/{cfg.ig_id}/media",
                            params=params, timeout=15)
        if resposta.status_code != 200:
            print(f"[desempenho] Graph {resposta.status_code}", flush=True)
            return []
        itens = resposta.json().get("data") or []
    except Exception as exc:
        print(f"[desempenho] ERRO_ALTO lendo alcance: {exc}", flush=True)
        return []
    agora = time.time()
    return [{"media": str(item["id"]),
             "serie": _serie_da_legenda(item.get("caption") or ""),
             "alcance": _alcance(item),
             "quando": item.get("timestamp") or "",
             "lido_em": agora}
            for item in itens
            if isinstance(item, dict) and item.get("id")]


def guardar(itens: list) -> list:
    """Histórico sem repetir post: o mesmo media não entra duas vezes."""
    if not itens:
        return _ler()
    historico = {str(i.get("media")): i for i in _ler() if i.get("media")}
    for item in itens:
        if item.get("media"):
            historico[str(item["media"])] = item
    lista = sorted(historico.values(), key=lambda i: i.get("quando") or "")
    _gravar(lista)
    return lista


def aprender(cfg, cliente=None) -> dict:
    """Coleta, guarda e anota no cérebro a série que mais alcançou."""
    novos = coletar(cfg, cliente=cliente)
    historico = guardar(novos)
    texto = ""
    try:
        import aprendizado

        texto = aprendizado.aprender_com_metricas(
            [{"serie": i.get("serie"), "alcance": i.get("alcance")}
             for i in historico])
    except Exception as exc:
        print(f"[desempenho] aprendizado indisponível: {exc}", flush=True)
    return {"novos": len(novos), "total": len(historico), "aprendeu": texto}
