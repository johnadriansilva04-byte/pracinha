"""Legenda do episódio: fala, selo da edição e hashtags.

A mesma f-string vivia no cérebro e no manual. Quando o roteiro se
repetia (reserva reusada, reset de fila), as duas geravam legenda
idêntica e a trava barrava o post por descrição repetida. O selo com
série e dia/hora da vaga é o que garante que dois episódios nunca
saem com a mesma legenda.

Hashtags (ordem do dono, 28/12/2026): usar #fyp e semelhantes.
São 3 a 5 por vídeo, misturando alcance com nicho da série, sem
spam: 2 de alcance (rodízio determinístico pela vaga, pra não sair
o mesmo bloco em todo vídeo), 2 de nicho e #pracinha.
"""
import re
from datetime import datetime

from . import grade

# Alcance conferido pelo dono em 28/12/2026.
ALCANCE = ("#fyp", "#foryou", "#foryoupage", "#viral", "#trending",
           "#viralvideo", "#tiktokviral", "#explorepage")

NICHO = {
    "mundo": ("#historia", "#curiosidades", "#seculo20"),
    "ciencia": ("#ciencia", "#curiosidades", "#seculo20"),
    "personagens": ("#historia", "#curiosidades", "#seculo20"),
    "guerra": ("#historia", "#segundaguerra", "#curiosidades"),
    "comercial": ("#automacao", "#inteligenciaartificial", "#tecnologia"),
    "maquinas": ("#inteligenciaartificial", "#tecnologia", "#curiosidades"),
    "brasil": ("#historia", "#brasil", "#curiosidades"),
    "documentario": ("#historia", "#curiosidades", "#seculo20"),
    "metamorfose": ("#historia", "#documentario", "#curiosidades"),
    "achadinhos": ("#achadinhos", "#oferta", "#shopee"),
}
NICHO_PADRAO = ("#historia", "#curiosidades", "#seculo20")


def selo(serie: str, quando: str = "") -> str:
    """Linha curta que identifica a edição: série e dia/hora."""
    serie = (serie or "").strip().lower()
    nome = grade.NOME.get(serie, serie.upper())
    try:
        marca = datetime.fromisoformat(str(quando))
    except (TypeError, ValueError):
        return f"Pracinha · {nome}"
    return f"Pracinha · {nome} · {marca.strftime('%d/%m %Hh')}"


def hashtags(serie: str, quando: str = "") -> tuple[str, ...]:
    """5 etiquetas: 2 de alcance em rodízio, 2 de nicho, #pracinha."""
    serie = (serie or "").strip().lower()
    try:
        marca = datetime.fromisoformat(str(quando))
        giro = (marca.toordinal() * 3 + marca.hour
                + sum(ord(c) for c in serie))
    except (TypeError, ValueError):
        giro = sum(ord(c) for c in serie)
    alcance = (ALCANCE[giro % len(ALCANCE)],
               ALCANCE[(giro + 3) % len(ALCANCE)])
    nicho = NICHO.get(serie, NICHO_PADRAO)[:2]
    return alcance + nicho + ("#pracinha",)


def com_hashtags(texto: str, serie: str, quando: str = "") -> str:
    """Garante o bloco de hashtags no fim, sem duplicar.

    Vale pra legenda já pronta (fila de hoje, achadinho, descrição do
    longo): bloco final só de hashtags sai e entra o bloco novo,
    preservando etiqueta de nicho que já estava lá até o teto de 5.
    Rodar duas vezes devolve o mesmo texto (Lei 1).
    """
    texto = (texto or "").strip()
    desejadas = list(hashtags(serie, quando))
    existentes = [t.lower() for t in re.findall(r"#\w+", texto)]
    if (3 <= len(existentes) <= 5
            and any(t in ALCANCE for t in existentes)
            and "#pracinha" in existentes):
        return texto
    blocos = re.split(r"\n\s*\n", texto)
    while blocos and blocos[-1].strip() and all(
            p.startswith("#") for p in blocos[-1].split()):
        blocos.pop()
    corpo = "\n\n".join(b for b in blocos if b.strip()).strip()
    for tag in existentes:
        if len(desejadas) >= 5:
            break
        if tag not in desejadas and tag not in ALCANCE:
            desejadas.insert(-1, tag)
    bloco = " ".join(desejadas[:5])
    return f"{corpo}\n\n{bloco}" if corpo else bloco


def montar(tema: str, texto: str, serie: str, quando: str = "") -> str:
    """Legenda pronta: tema, fala, selo e hashtags."""
    serie = (serie or "").strip().lower()
    from . import mundo
    texto = mundo.adaptar_texto(texto)
    corpo = f"{(tema or '').strip()}\n\n{(texto or '').strip()}".strip()
    return com_hashtags(f"{corpo}\n\n{selo(serie, quando)}", serie, quando)
