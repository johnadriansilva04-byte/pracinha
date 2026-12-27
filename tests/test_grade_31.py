"""Regressão da grade 3+1 (ordem do dono 26/12/2026 23:13).

5 curtos/dia saturavam; vigente é 3 curtos (12h/15h/18h) + 1 longo
às 22h, 6 séries alternando 3+3 dia sim dia não.
"""
from datetime import datetime

from novo import grade


def test_vagas_sao_tres_nos_horarios_fortes():
    assert grade.VAGAS_HORAS == ("12:00", "15:00", "18:00")


def test_grade_do_dia_tem_tres_vagas_sem_repetir_serie():
    agora = datetime(2026, 12, 27, 0, 0, tzinfo=grade.FUSO)
    pares = grade.grade_do_dia(agora)
    assert [hora for _s, _n, hora in pares] == ["12:00", "15:00", "18:00"]
    assert len({serie for serie, _n, _h in pares}) == 3


def test_series_alternam_tres_mais_tres():
    dia_a = {s for s, _n, _h in grade.grade_do_dia(
        datetime(2026, 12, 27, 0, 0, tzinfo=grade.FUSO))}
    dia_b = {s for s, _n, _h in grade.grade_do_dia(
        datetime(2026, 12, 28, 0, 0, tzinfo=grade.FUSO))}
    assert dia_a == {"comercial", "maquinas", "brasil"}
    assert dia_b == {"ciencia", "personagens", "guerra"}
    assert dia_a | dia_b == set(grade.FILA)
    assert not dia_a & dia_b
