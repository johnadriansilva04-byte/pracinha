"""Aprendizado do Pracinha: métrica vira memória, comentário vira pauta.

Fecha o ciclo que faltava: o que bombou entra no cérebro, o que o público
pediu vira tema, e o dono recebe o relatório da semana em texto simples.
"""

from collections import Counter

import similaridade


def serie_que_bombou(metricas: list[dict]) -> str:
    """Série com maior alcance somado; vazio se não houver métrica."""
    soma: Counter = Counter()
    for item in metricas:
        serie = str(item.get("serie") or "").strip()
        if serie:
            soma[serie] += int(item.get("alcance") or 0)
    return soma.most_common(1)[0][0] if soma else ""


def aprender_com_metricas(metricas: list[dict]) -> str:
    """Anota no cérebro a série que bombou e devolve a anotação."""
    serie = serie_que_bombou(metricas)
    if not serie:
        return ""
    texto = f"A série {serie} foi a que mais alcançou gente; fazer mais dela."
    try:
        import cerebro
        cerebro.anotar("aprendeu", texto)
    except Exception as exc:
        print(f"[aprendizado] cérebro indisponível: {exc}", flush=True)
    return texto


def pauta_dos_comentarios(comentarios: list[dict], limite: int = 5) -> list[str]:
    """Pedidos e perguntas do público viram pauta, sem repetir tema."""
    pautas: list[str] = []
    vistos: set[str] = set()
    for item in comentarios:
        texto = str(item.get("texto") or "").strip()
        chave = texto.lower()[:60]
        # mesmo pedido com outra redação não vira pauta duas vezes
        if len(texto) < 12 or chave in vistos:
            continue
        if any(similaridade.mesmo_assunto(texto, pauta) for pauta in pautas):
            continue
        if "?" in texto or any(p in texto.lower() for p in ("fala sobre", "explica", "quero saber", "faz um video", "faz um vídeo")):
            vistos.add(chave)
            pautas.append(texto)
        if len(pautas) >= limite:
            break
    return pautas


def relatorio_semanal(publicados: int, metricas: list[dict], comentarios: list[dict]) -> str:
    """Texto curto pro dono: o que saiu, o que bombou, o que pediram."""
    serie = serie_que_bombou(metricas) or "sem métrica ainda"
    pautas = pauta_dos_comentarios(comentarios, limite=3)
    linhas = [
        "Relatório da semana do Pracinha",
        f"Publicados: {publicados}",
        f"Série que mais alcançou: {serie}",
        f"Comentários recebidos: {len(comentarios)}",
    ]
    if pautas:
        linhas.append("O público pediu:")
        linhas.extend(f"- {p}" for p in pautas)
    return "\n".join(linhas)
