"""Grade por vaga predestinada (ordem do dono 28/12/2026).

3 curtos/dia às 6h30, 11h30 e 19h30 + 1 longo às 22h. Cada série
disputa só a sua vaga: manhã Personagens/Brasil/Ciência, meio-dia
Mundo alternando Comercial (Kids cancelado 01/01/2027), noite Guerra/Voz/Brasil.
"""
from datetime import datetime, timedelta

from novo import grade


def _dia(ano, mes, dia):
    return {s: h for s, _n, h in grade.grade_do_dia(
        datetime(ano, mes, dia, 0, 0, tzinfo=grade.FUSO))}


def test_vagas_nos_horarios_novos():
    assert grade.VAGAS_HORAS == ("06:30", "11:30", "19:30")


def test_transicao_28_e_29():
    assert _dia(2026, 12, 28)["guerra"] == "19:30"
    assert _dia(2026, 12, 29) == {"personagens": "06:30",
                                  "comercial": "11:30",
                                  "maquinas": "19:30"}
    assert _dia(2026, 12, 30) == {"metamorfose": "06:30",
                                  "mundo": "11:30",
                                  "brasil": "19:30"}


def test_cada_serie_so_na_sua_vaga_sem_orfa():
    vistas = {}
    for d in range(14):
        dia = datetime(2026, 12, 29, tzinfo=grade.FUSO) \
            + timedelta(days=d)
        for serie, _nome, hora in grade.grade_do_dia(dia):
            vistas.setdefault(serie, set()).add(hora)
    assert vistas == {
        "personagens": {"06:30"}, "metamorfose": {"06:30"},
        "ciencia": {"06:30"}, "mundo": {"11:30"},
        "comercial": {"11:30"}, "guerra": {"19:30"},
        "brasil": {"19:30"}, "maquinas": {"19:30"}}


def test_remapear_grade_velha_sem_duplicar():
    agora = datetime(2026, 12, 28, 13, 40, tzinfo=grade.FUSO)
    itens = [
        {"id": "personagens-2026-12-28-1500", "serie": "personagens",
         "quando": "2026-12-28T15:00:00-03:00", "status": "pronto"},
        {"id": "guerra-2026-12-28-1800", "serie": "guerra",
         "quando": "2026-12-28T18:00:00-03:00", "status": "pronto"},
        {"id": "comercial-2026-12-29-0800", "serie": "comercial",
         "quando": "2026-12-29T08:00:00-03:00", "status": "fila",
         "chave_idempotencia": "comercial-2026-12-29-0800"},
        {"id": "kids-2027-01-06-0800", "serie": "kids",
         "quando": "2027-01-06T08:00:00-03:00", "status": "pronto"},
        {"id": "kids-2027-01-08-1500", "serie": "kids",
         "quando": "2027-01-08T15:00:00-03:00", "status": "pronto"},
    ]
    # Kids futuro sai da fila (cancelado), sem ganhar vaga nova.
    assert grade.remapear(itens, agora, ("pronto", "fila")) == 5
    assert [i["quando"] for i in itens] == [
        "2026-12-29T06:30:00-03:00", "2026-12-28T19:30:00-03:00",
        "2026-12-29T11:30:00-03:00"]
    assert all(i["serie"] != "kids" for i in itens)
    assert len({i["quando"] for i in itens}) == 3
    assert itens[2]["chave_original"] == "comercial-2026-12-29-0800"
    # Idempotente: segunda passada não mexe em nada.
    assert grade.remapear(itens, agora, ("pronto", "fila")) == 0
