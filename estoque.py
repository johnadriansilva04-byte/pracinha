"""A esteira de produção: um vídeo sai, outro entra, com folga para não forçar a máquina.

O estoque é a fila de posts com mp4 e horário no futuro, já categorizada por série.
A esteira só produz quando o estoque está abaixo do teto e quando a última produção
já esfriou — um episódio por vez, até o limite que o plano aguenta.
"""

import os
import time
from datetime import datetime

import cofre
import posts

TETO = int(os.environ.get("ESTOQUE_EPISODIOS", "10"))
REPOR_EM = int(os.environ.get("ESTOQUE_MINIMO", "2"))
FOLGA = int(os.environ.get("ESTEIRA_FOLGA_MIN", "12")) * 60

COFRE, OBJETO = "docs", "esteira.json"


def _e_video(item: dict) -> bool:
    endereco = (item.get("imagem") or "").split("?")[0].lower()
    return endereco.endswith((".mp4", ".mov", ".m4v"))


def prontos(serie: str = "") -> list[dict]:
    itens = [i for i in posts.fila() if _e_video(i)]
    if serie:
        itens = [i for i in itens if i.get("serie") == serie]
    return itens


def alvo(serie: str = "") -> int:
    """Teto do estoque: a temporada manda — dez episódios por série, depois troca o tema."""
    import series

    if serie:
        return min(TETO, series.EPISODIOS)
    return sum(alvo(nome) for nome in _series_de_video()) or TETO


def _series_de_video() -> list[str]:
    import series

    return [nome for nome in series.ORDEM if series.dados(nome).get("video")]


def nivel(serie: str = "") -> dict:
    quantidade = len(prontos(serie))
    teto = alvo(serie)
    if quantidade >= teto:
        estado = "cheio"
    elif quantidade >= max(1, teto // 2):
        estado = "medio"
    elif quantidade:
        estado = "baixo"
    else:
        estado = "vazio"
    proximo = posts.proximo() or {}
    return {
        "serie": serie,
        "prontos": quantidade,
        "alvo": teto,
        "faltam": max(0, teto - quantidade),
        "estado": estado,
        "proximo": {
            "quando": str(proximo.get("quando") or ""),
            "serie": str(proximo.get("serie") or ""),
            "video": str(proximo.get("imagem") or ""),
        },
    }


def precisa_repor(serie: str = "") -> bool:
    """Falta uma rodada para acabar a temporada: hora de programar a próxima."""
    return len(prontos(serie)) <= REPOR_EM


def _marca() -> dict:
    dados = cofre.ler(COFRE, OBJETO, dict, padrao={})
    return dados if isinstance(dados, dict) else {}


def _quando() -> float:
    try:
        return float(_marca().get("ultimo") or 0)
    except Exception:
        return 0.0


def esfriou(serie: str = "") -> bool:
    """A última produção já tem folga suficiente para a máquina respirar.

    A folga é da máquina, não da série: o motor e o modelo são os mesmos para todas.
    """
    return time.time() - _quando() >= FOLGA


def _anotar(serie: str) -> None:
    dados = _marca()
    agora = str(time.time())
    dados["ultimo"] = agora
    dados[serie] = agora
    try:
        cofre.gravar(COFRE, OBJETO, dados)
    except Exception:
        pass


def _aberta(serie: str) -> bool:
    """A Voz das Máquinas não acaba: fecha a temporada e abre outra, mesmo programa."""
    import series
    import temporada

    if not series.dados(serie).get("eterna"):
        return not temporada.acabou(serie)
    if temporada.acabou(serie):
        try:
            temporada.definir_total(serie, 0)
        except Exception:
            return False
    return True


def _candidatas() -> list[str]:
    """A série com o estoque mais curto (em fração da temporada) vai primeiro."""
    fila = [
        (len(prontos(nome)) / max(1, alvo(nome)), ordem, nome)
        for ordem, nome in enumerate(_series_de_video())
    ]
    return [nome for _, _, nome in sorted(fila)]


def proxima_serie() -> str:
    candidatas = _candidatas()
    return candidatas[0] if candidatas else ""


async def puxar() -> dict:
    """Produz no máximo um episódio por chamada, se o estoque pedir e a folga deixar."""
    import questao

    if not esfriou():
        return {"ok": True, "produzidos": 0, "motivo": "folga da esteira"}
    if getattr(questao, "em_espera", None) and questao.em_espera():
        return {"ok": True, "produzidos": 0, "motivo": "cota do modelo estourada"}
    forja = getattr(questao, "_UM_POR_VEZ", None)
    if forja is not None and forja.locked():
        return {"ok": True, "produzidos": 0, "motivo": "já tem episódio na forja"}
    for serie in _candidatas():
        if len(prontos(serie)) >= alvo(serie):
            continue
        if not _aberta(serie):
            continue
        try:
            pronto = await questao.do_dia(serie=serie)
        except Exception as exc:
            print(f"[esteira] {serie} não saiu: {exc}", flush=True)
            continue
        if not pronto:
            continue
        _anotar(serie)
        return {"ok": True, "produzidos": 1, "serie": serie, "nivel": nivel(serie)}
    return {"ok": True, "produzidos": 0, "motivo": "temporadas cheias ou encerradas"}


def producao_do_dia() -> int:
    """Quantos episódios a esteira já produziu hoje (para o painel)."""
    hoje = datetime.now().strftime("%Y-%m-%d")
    total = 0
    for nome, valor in _marca().items():
        if nome == "ultimo":
            continue
        try:
            if datetime.fromtimestamp(float(valor)).strftime("%Y-%m-%d") == hoje:
                total += 1
        except Exception:
            continue
    return total
