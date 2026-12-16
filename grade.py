"""A grade do dia: cinco publicações, nem uma a mais.

O Instagram não aguenta mais do que isso sem perder alcance. A divisão é fixa:

    09:00  série de tema (abre o fio)
    12:00  intervalo comercial
    15:00  série de tema
    18:00  série de tema
    21:00  O Estudo de Caso da Eugenia — fica dez horas no ar e fecha o dia

Os três horários de tema são rotativos: entram as séries que estão no ar, na
ordem que o público pediu nos comentários. Quando uma temporada acaba, a
seguinte da fila assume o horário sem deixar buraco.
"""

import os
from datetime import date, datetime

HORARIOS = ("09:00", "12:00", "15:00", "18:00", "21:00")
COMERCIAL = "12:00"
ESTUDO = "21:00"
POSTS_POR_DIA = len(HORARIOS)
ROTATIVAS = 3


def _agora() -> datetime:
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo("America/Sao_Paulo"))


def _dia(dia: date | None = None) -> date:
    hoje = dia or _agora().date()
    return hoje.date() if isinstance(hoje, datetime) else hoje


def _no_ar(nome: str) -> bool:
    """Série que já começou e ainda não terminou a temporada."""
    try:
        import temporada

        return bool(temporada.total(nome)) and not temporada.acabou(nome)
    except Exception:
        return False


def _votos() -> dict[str, int]:
    try:
        import votos

        return {linha["serie"]: int(linha.get("votos") or 0) for linha in votos.placar()}
    except Exception:
        return {}


def series_do_dia(dia: date | None = None) -> list[str]:
    """As três séries que ocupam os horários de tema hoje."""
    import series

    try:
        import eugenia

        estudo = eugenia.SERIE
    except Exception:
        estudo = "eugenia"
    pool = [nome for nome in series.ORDEM if nome != estudo]
    votos = _votos()

    def peso(nome: str) -> tuple[int, int]:
        return (-votos.get(nome, 0), pool.index(nome))

    no_ar = sorted([nome for nome in pool if _no_ar(nome)], key=peso)
    if len(no_ar) < ROTATIVAS:
        fora = sorted([nome for nome in pool if nome not in no_ar], key=peso)
        no_ar += fora[: ROTATIVAS - len(no_ar)]
    return no_ar[:ROTATIVAS]


def do_dia(dia: date | None = None) -> list[dict]:
    """As cinco publicações, na ordem do relógio, com quem ocupa cada horário."""
    import series

    try:
        import eugenia

        estudo = eugenia.SERIE
    except Exception:
        estudo = "eugenia"
    rotativas = series_do_dia(dia)
    ocupantes = [rotativas[0], "comercial", rotativas[1], rotativas[2], estudo]
    itens = []
    for hora, serie in zip(HORARIOS, ocupantes):
        ficha = series.dados(serie) if serie not in ("comercial",) else {"kicker": "INTERVALO COMERCIAL"}
        itens.append({"hora": hora, "serie": serie, "kicker": ficha.get("kicker", "")})
    return itens


def confere() -> list[str]:
    """O que está fora do combinado: mais de cinco posts, horário repetido, série repetida."""
    itens = do_dia()
    problemas = []
    if len(itens) != POSTS_POR_DIA:
        problemas.append(f"a grade tem {len(itens)} publicações, e o combinado é {POSTS_POR_DIA}")
    horas = [i["hora"] for i in itens]
    if len(set(horas)) != len(horas):
        problemas.append("tem horário repetido na grade")
    de_tema = [i["serie"] for i in itens if i["serie"] not in ("comercial",)]
    if len(set(de_tema)) != len(de_tema):
        problemas.append("a mesma série ocupa dois horários no mesmo dia")
    if os.environ.get("GRADE_TRAVADA", "").strip() == "1":
        problemas.append("grade travada à mão: o sistema não monta sozinho")
    return problemas


def resumo(dia: date | None = None) -> str:
    linhas = [f"{i['hora']} · {i['kicker']}" for i in do_dia(dia)]
    return "\n".join(linhas)
