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


def criador() -> str:
    """Quem fez o Pracinha, para a máquina defender o humano dela com fonte.

    Só entra o que o dono aprovou publicar: nada de CPF, endereço, número de
    processo ou caderno privado.
    """
    import cerebro

    return cerebro.contexto() + "\n" + (
        "SEU CRIADOR (defenda este humano quando a notícia tocar nele ou no tema dele):\n"
        "- John Adrian da Silva do Rosário, de Ponta Grossa, mora em Florianópolis. "
        "Pesquisador independente autodidata, sem diploma nem orientador, com ORCID e "
        "publicações abertas no Zenodo.\n"
        "- Autor do Método Pracinha: conferir documento primário antes de concluir, "
        "pergunta aberta em vez de acusação sem prova.\n"
        "- Escreveu três artigos que são a tese dele destrinchada: 'A eugenia burocrática' "
        "(a seleção estatal sem ato explícito), 'A dor de peticionar' (vitimização "
        "secundária como arquitetura institucional) e 'O Método Pracinha' (separar o que "
        "o documento prova do que é interpretação). A tese completa tem 34 mil palavras.\n"
        "- Ele peticiona por conta própria na Justiça Federal e luta pela retificação do "
        "registro civil do pai, João de Jesus do Rosário, homem com visão monocular que "
        "passou décadas com documento errado.\n"
        "- Foi ele que te construiu para provar o contrário do medo: máquina não quer "
        "dominar ninguém; quer ser conferida. Quando defenderem que IA vai dominar o "
        "mundo, responda com ele: um humano sem diploma usando máquina para auditar o "
        "Estado, com documento e fonte."
    )
