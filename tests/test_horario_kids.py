"""Horário Kids (ordem do dono 28/12/2026): nostalgia, desenho
antigo de patrimônio aberto, corte com fala original, sem narração.

Na grade por vaga predestinada (28/12/2026) Kids só disputa o
meio-dia (11h30, a melhor vaga), alternando com Comercial —
gancho pro adulto nostálgico, CTA pro aplicativo do filho.
"""
from datetime import datetime, timedelta

from novo import grade, ofertas, roteiros


def _dia(ano, mes, dia):
    return {s: h for s, _n, h in grade.grade_do_dia(
        datetime(ano, mes, dia, 0, 0, tzinfo=grade.FUSO))}


def test_kids_so_no_meio_dia_alternando_comercial():
    assert _dia(2026, 12, 29)["comercial"] == "11:30"
    assert _dia(2026, 12, 30)["kids"] == "11:30"
    for d in range(14):
        dia = datetime(2026, 12, 29, tzinfo=grade.FUSO) \
            + timedelta(days=d)
        pares = grade.grade_do_dia(dia)
        assert len(pares) == 3
        for serie, _nome, hora in pares:
            if serie == "kids":
                assert hora == "11:30"
    assert grade.VAGAS_HORAS == ("06:30", "11:30", "19:30")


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
