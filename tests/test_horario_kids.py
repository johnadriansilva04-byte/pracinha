"""Horário Kids (ordem do dono 28/12/2026): nostalgia, desenho
antigo de patrimônio aberto, corte com fala original, sem narração.

A série entra na rotação em 06/01/2027 sem mexer em nenhuma vaga
já programada (cobertura até 05/01 18h) e sem quebrar a grade
3 curtos + 1 longo.
"""
from datetime import datetime

from novo import grade, ofertas, roteiros


def _dia(ano, mes, dia):
    return {s: h for s, _n, h in grade.grade_do_dia(
        datetime(ano, mes, dia, 0, 0, tzinfo=grade.FUSO))}


def test_antes_da_estreia_rotacao_antiga_intacta():
    assert _dia(2026, 12, 27) == {"comercial": "08:00",
                                  "maquinas": "15:00",
                                  "brasil": "18:00"}
    assert _dia(2027, 1, 5) == {"ciencia": "08:00",
                                "personagens": "15:00",
                                "guerra": "18:00"}
    assert "kids" not in _dia(2027, 1, 5)


def test_kids_estreia_06_01_as_8h_e_grade_segue_3_por_dia():
    estreia = _dia(2027, 1, 6)
    assert estreia["kids"] == "08:00"
    assert len(estreia) == 3
    assert grade.VAGAS_HORAS == ("06:30", "11:30", "19:30")
    # 7 séries em 3 vagas: em 7 dias todas passam, kids volta.
    semana = set()
    for d in range(6, 13):
        semana |= set(_dia(2027, 1, d))
    assert semana == set(grade.FILA)


def test_palavra_kids_tem_funil_da_serie():
    assert ofertas.palavra_da_serie("KIDS", "kids")
    assert ofertas.palavras_da_serie("kids")
    assert ofertas.da_serie("kids")


def test_conceito_kids_sem_narracao_e_sem_mascote():
    conceito = roteiros.CONCEITO["kids"]
    assert "SEM narração" in conceito
    assert "patrimônio aberto" in conceito
    assert "mascote" in conceito
    assert roteiros.TEMAS["kids"]
