"""Regressão da grade 3+1 (ordem do dono 26/12/2026 23:13).

5 curtos/dia saturavam; vigente é 3 curtos (8h/15h/18h) + 1 longo
às 22h, 6 séries alternando 3+3 dia sim dia não.
"""
from datetime import datetime

from novo import grade


def test_vagas_sao_tres_nos_horarios_fortes():
    assert grade.VAGAS_HORAS == ("06:30", "11:30", "19:30")


def test_grade_do_dia_tem_tres_vagas_sem_repetir_serie():
    agora = datetime(2026, 12, 27, 0, 0, tzinfo=grade.FUSO)
    pares = grade.grade_do_dia(agora)
    assert [hora for _s, _n, hora in pares] == ["08:00", "15:00", "18:00"]
    assert len({serie for serie, _n, _h in pares}) == 3


def test_series_alternam_tres_mais_tres():
    dia_a = {s for s, _n, _h in grade.grade_do_dia(
        datetime(2026, 12, 27, 0, 0, tzinfo=grade.FUSO))}
    dia_b = {s for s, _n, _h in grade.grade_do_dia(
        datetime(2026, 12, 28, 0, 0, tzinfo=grade.FUSO))}
    assert dia_a == {"comercial", "maquinas", "brasil"}
    assert dia_b == {"ciencia", "personagens", "guerra"}
    assert dia_a | dia_b == set(grade.FILA_ANTIGA)
    assert not dia_a & dia_b


def test_grade_nova_remapeia_preservando_sequencia():
    # Ordem do dono 28/12/2026: 6h30/11h30/19h30 + longo 22h.
    assert grade.remapear_quando("2026-12-28T15:00:00-03:00") == \
        "2026-12-28T19:30:00-03:00"  # Personagens hoje 19h30
    assert grade.remapear_quando("2026-12-28T18:00:00-03:00") == \
        "2026-12-29T06:30:00-03:00"  # Guerra amanhã 6h30
    assert grade.remapear_quando("2026-12-29T08:00:00-03:00") == \
        "2026-12-29T11:30:00-03:00"  # Comercial 11h30
    assert grade.remapear_quando("2026-12-29T15:00:00-03:00") == \
        "2026-12-29T19:30:00-03:00"
    # Idempotente e passado intocado.
    assert grade.remapear_quando("2026-12-28T19:30:00-03:00") is None
    assert grade.remapear_quando("2026-12-28T08:00:00-03:00") is None
    item = {"id": "comercial-2026-12-29-0800", "serie": "comercial",
            "quando": "2026-12-29T08:00:00-03:00",
            "chave_idempotencia": "comercial-2026-12-29-0800",
            "legenda": "COMERCIAL · 29/12 08h"}
    assert grade.remapear_item(item)
    assert item["id"] == "comercial-2026-12-29-1130"
    assert "29/12 11h30" in item["legenda"]
    assert not grade.remapear_item(item)
