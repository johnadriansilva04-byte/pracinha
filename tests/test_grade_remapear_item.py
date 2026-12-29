"""remapear_item: compat dos chamadores any() com a grade predestinada.

Regressão 28/12/2026: fila.itens e programados._ler chamavam
grade.remapear_item, que não existia — toda leitura da fila caía
e o healthz mostrava fila 0 falso.
"""
from datetime import datetime

from novo import grade

AGORA = datetime(2026, 12, 28, 15, 13, tzinfo=grade.FUSO)


def _item(serie, quando, status="pronto"):
    return {"id": grade.chave_episodio(serie, quando), "serie": serie,
            "quando": quando, "status": status}


def test_transicao_28_12():
    itens = [
        _item("personagens", "2026-12-28T15:00:00-03:00"),
        _item("guerra", "2026-12-28T18:00:00-03:00", "fila"),
        _item("comercial", "2026-12-29T08:00:00-03:00", "fila"),
        _item("maquinas", "2026-12-29T15:00:00-03:00"),
    ]
    assert not any(grade.remapear_item(i, AGORA) for i in itens)
    quando = {i["serie"]: i["quando"][:16] for i in itens}
    # 29/12/2026: vaga passada pronta nao remapeia em silencio;
    # fica devida na vaga dela e publica atrasado.
    assert quando == {
        "personagens": "2026-12-28T15:00",
        "guerra": "2026-12-28T19:30",
        "comercial": "2026-12-29T11:30",
        "maquinas": "2026-12-29T19:30",
    }


def test_mesma_serie_nao_duplica_vaga():
    itens = [
        _item("personagens", "2026-12-28T15:00:00-03:00"),
        _item("personagens", "2026-12-30T15:00:00-03:00"),
        _item("personagens", "2027-01-01T15:00:00-03:00"),
    ]
    any(grade.remapear_item(i, AGORA) for i in itens)
    vagas = [i["quando"][:16] for i in itens]
    # O passado fica devido; os futuros migram sem duplicar vaga.
    assert vagas == ["2026-12-28T15:00", "2026-12-29T06:30",
                     "2027-01-01T06:30"]


def test_barrado_e_erro_nao_ocupam_vaga():
    itens = [
        _item("guerra", "2026-12-28T19:30:00-03:00", "barrado"),
        _item("guerra", "2026-12-28T18:00:00-03:00", "fila"),
    ]
    any(grade.remapear_item(i, AGORA) for i in itens)
    assert itens[1]["quando"][:16] == "2026-12-28T19:30"
