"""Legenda do episódio: fala, selo da edição e hashtags.

A mesma f-string vivia no cérebro e no manual. Quando o roteiro se
repetia (reserva reusada, reset de fila), as duas geravam legenda
idêntica e a trava barrava o post por descrição repetida. O selo com
série e dia/hora da vaga é o que garante que dois episódios nunca
saem com a mesma legenda.
"""
from datetime import datetime

from . import grade


def selo(serie: str, quando: str = "") -> str:
    """Linha curta que identifica a edição: série e dia/hora."""
    serie = (serie or "").strip().lower()
    nome = grade.NOME.get(serie, serie.upper())
    try:
        marca = datetime.fromisoformat(str(quando))
    except (TypeError, ValueError):
        return f"Pracinha · {nome}"
    return f"Pracinha · {nome} · {marca.strftime('%d/%m %Hh')}"


def montar(tema: str, texto: str, serie: str, quando: str = "") -> str:
    """Legenda pronta: tema, fala, selo e hashtags."""
    serie = (serie or "").strip().lower()
    corpo = f"{(tema or '').strip()}\n\n{(texto or '').strip()}".strip()
    return f"{corpo}\n\n{selo(serie, quando)}\n\n#{serie} #pracinha"
