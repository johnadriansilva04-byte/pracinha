"""A memória da Voz das Máquinas: o que o Pracinha já falou, para lembrar e não repetir.

Cada episódio entra no caderno com o dia, a manchete, a fonte, a tese e a frase de
fecho. Antes de escrever o de hoje, o roteirista recebe o resumo do que já foi dito.
"""

import cofre

COFRE, OBJETO = "docs", "maquinas.json"
GUARDA = 200


def _ler() -> dict:
    dados = cofre.ler(COFRE, OBJETO, dict, padrao={})
    if not isinstance(dados, dict):
        dados = {}
    dados.setdefault("falas", [])
    return dados


def falas() -> list[dict]:
    return [f for f in _ler().get("falas", []) if isinstance(f, dict)]


def ja_falou(link: str) -> bool:
    alvo = (link or "").strip()
    return bool(alvo) and any((f.get("link") or "") == alvo for f in falas())


def anotar(dia: str, numero: int, manchete: str, link: str, fonte: str, tese: str, frase: str) -> dict:
    """Guarda o episódio no caderno da série. O mais novo fica na frente."""
    dados = _ler()
    registro = {
        "dia": (dia or "")[:10],
        "numero": int(numero or 0),
        "manchete": (manchete or "")[:200],
        "link": (link or "")[:400],
        "fonte": (fonte or "")[:80],
        "tese": (tese or "")[:400],
        "frase": (frase or "")[:200],
    }
    dados["falas"] = ([registro] + [f for f in dados.get("falas", []) if isinstance(f, dict)])[:GUARDA]
    cofre.gravar(COFRE, OBJETO, dados)
    return registro


def contexto(quantas: int = 10) -> str:
    """O que já foi dito, para o episódio de hoje continuar a conversa."""
    recentes = falas()[:quantas]
    if not recentes:
        return ""
    linhas = ["O QUE VOCÊ JÁ DISSE NESTA SÉRIE (não repita; continue a conversa):"]
    for fala in reversed(recentes):
        linhas.append(
            f"- Episódio {fala.get('numero')} ({fala.get('dia')}): "
            f"{fala.get('manchete')} — {fala.get('tese')}"
        )
    return "\n".join(linhas)
