"""Votação de série: o povo comenta qual série quer na próxima edição.

Cada comentário que cita o nome de uma série conta um voto. O placar decide
qual série ganha espaço extra na programação.
"""

import unicodedata

import cofre

COFRE, OBJETO = "docs", "votos.json"

# ordem importa: nome composto é conferido antes do nome curto
APELIDOS = (
    ("cinema", ("cinema de arquivo", "cinema", "filme antigo", "arquivo")),
    ("brasil", ("brasil que podia ser", "brasil", "pais que podia")),
    ("guerra", ("historia da guerra", "guerra", "guerras")),
    ("questao", ("questao do dia", "questao")),
    ("social", ("engenharia social", "golpe")),
    ("reversa", ("engenharia reversa", "reversa", "abre a caixa")),
)


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", (texto or "").lower()) if unicodedata.category(c) != "Mn")


def serie_do_comentario(texto: str) -> str | None:
    """Qual série o comentário está pedindo, se estiver pedindo alguma."""
    baixo = _sem_acento(texto)
    achados = [nome for nome, chaves in APELIDOS if any(chave in baixo for chave in chaves)]
    return achados[0] if len(achados) == 1 else None


def _ler() -> dict:
    return cofre.ler(COFRE, OBJETO, dict, padrao=dict(_MEMORIA))


def _gravar(dados: dict) -> None:
    _MEMORIA.clear()
    _MEMORIA.update(dados)
    cofre.gravar(COFRE, OBJETO, dados)


_MEMORIA: dict = {}


def registrar(texto: str) -> str | None:
    """Conta o voto se o comentário citar uma série. Devolve a série votada."""
    serie = serie_do_comentario(texto)
    if serie is None:
        return None
    dados = _ler()
    contagem = dict(dados.get("votos") or {})
    contagem[serie] = int(contagem.get(serie) or 0) + 1
    ultimos = list(dados.get("ultimos") or [])
    ultimos.append({"serie": serie, "texto": " ".join((texto or "").split())[:140]})
    _gravar({"votos": contagem, "ultimos": ultimos[-100:]})
    return serie


def placar() -> list[dict]:
    """Ranking: quantos votos cada série tem, do maior para o menor."""
    contagem = _ler().get("votos") or {}
    total = sum(int(v) for v in contagem.values()) or 0
    linhas = [
        {"serie": nome, "votos": int(quantos), "porcento": round(100 * int(quantos) / total) if total else 0}
        for nome, quantos in contagem.items()
    ]
    return sorted(linhas, key=lambda x: -x["votos"])


def resumo() -> dict:
    return {"placar": placar(), "ultimos": list((_ler().get("ultimos") or [])[-10:])}
