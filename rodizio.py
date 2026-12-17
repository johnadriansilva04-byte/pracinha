"""Rodízio dos horários: cada hora tem a sua série até a temporada acabar.

Quando os episódios de uma série terminam, a vaga do horário vai para a mais
votada da fila e o público não vê buraco na grade.
"""

import grade
import temporada

TEMPORADAS = {"cinema": 5, "brasil": 5, "guerra": 15}


def _disponivel(nome: str) -> bool:
    """Nunca começou ou já terminou: pode assumir um horário."""
    return not temporada.total(nome) or temporada.acabou(nome)


def da_vez(horario: str) -> str | None:
    """Série que ocupa o horário agora."""
    if horario == grade.COMERCIAL:
        return "comercial"
    if horario == grade.ESTUDO:
        return grade.serie_do_estudo()
    return grade.atribuir().get(horario)


def proxima(serie: str) -> str | None:
    """Quem já assumiu a vaga de quem saiu: a grade preenche a vaga pela votação."""
    import series

    hora = grade.hora_da_serie(serie) or series.horario_de(serie)
    if not hora or hora not in grade.ROTATIVOS:
        return None
    nome = grade.atribuir().get(hora)
    return nome if nome and nome != serie else None


def assumir(serie: str) -> str | None:
    """Temporada acabou: a próxima da fila assume o horário; sem fila, a mesma série
    volta com temporada nova, e o horário nunca fica vazio."""
    nova = proxima(serie) or serie
    ja_contados = max(temporada.proximo_episodio(nova) - 1, 0)
    temporada.definir_total(nova, ja_contados + TEMPORADAS.get(nova, 5))
    return nova
