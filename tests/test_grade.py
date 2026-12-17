"""A grade do dia: seis publicações, cada série no seu horário, vaga decidida por voto."""

import pytest

import eugenia
import grade
import posts
import temporada
import votos


def test_seis_publicacoes_por_dia():
    """Seis posts, cada um na hora fixa da sua série: o horário não muda nunca."""
    itens = grade.do_dia()
    assert len(itens) == grade.POSTS_POR_DIA == 6
    for item in itens:
        assert item["hora"] == posts._hora_da_serie(item["serie"])
    assert len({i["hora"] for i in itens}) == 6


def test_horarios_sao_os_seis_combinados():
    assert [i["hora"] for i in grade.do_dia()] == ["07:00", "12:00", "15:00", "18:00", "00:00", "02:00"]


def test_um_comercial_so_e_em_horario_bom():
    comerciais = [i for i in grade.do_dia() if i["serie"] == "comercial"]
    assert len(comerciais) == 1
    assert comerciais[0]["hora"] == "12:00"


def test_estudo_de_caso_fecha_o_dia_e_fica_dez_horas_no_ar():
    estudo = [i for i in grade.do_dia() if i["serie"] == eugenia.SERIE]
    assert len(estudo) == 1
    assert estudo[0]["hora"] == "00:00"


def test_quatro_series_de_tema_sem_repetir():
    de_tema = [i["serie"] for i in grade.do_dia() if i["serie"] not in ("comercial", eugenia.SERIE)]
    assert len(de_tema) == 4
    assert len(set(de_tema)) == 4


def test_serie_que_acabou_sai_e_outra_entra(monkeypatch):
    monkeypatch.setattr(temporada, "total", lambda nome: 10)
    monkeypatch.setattr(temporada, "acabou", lambda nome: nome == "cinema")
    escolhidas = grade.series_do_dia()
    assert "cinema" not in escolhidas
    assert len(escolhidas) == 4


def test_voto_do_publico_puxa_a_serie_para_a_vaga(monkeypatch):
    monkeypatch.setattr(temporada, "total", lambda nome: 10 if nome == "cinema" else 0)
    monkeypatch.setattr(temporada, "acabou", lambda nome: nome == "cinema")
    monkeypatch.setattr(
        votos, "placar", lambda: [{"serie": "reversa", "votos": 90}, {"serie": "social", "votos": 40}]
    )
    escolhidas = grade.series_do_dia()
    assert "reversa" in escolhidas
    assert "social" not in escolhidas  # só uma vaga abriu


def test_grade_nao_acha_problema():
    assert grade.confere() == []
