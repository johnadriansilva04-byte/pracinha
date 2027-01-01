"""Kids cancelado da grade (dono, 01/01/2027): meio-dia é
Mundo alternando Comercial. App Pracinha Kids é produto separado;
palavra KIDS antiga segue reconhecida no funil legado."""
from datetime import datetime, timedelta

import pytest

from novo import grade, ofertas, roteiros


def _dia(ano, mes, dia):
    return {s: h for s, _n, h in grade.grade_do_dia(
        datetime(ano, mes, dia, 0, 0, tzinfo=grade.FUSO))}


def test_kids_fora_mundo_alterna_comercial_no_meio_dia():
    assert _dia(2026, 12, 29)["comercial"] == "11:30"
    assert _dia(2026, 12, 30)["mundo"] == "11:30"
    for d in range(14):
        dia = datetime(2026, 12, 29, tzinfo=grade.FUSO) + timedelta(days=d)
        series = [s for s, _n, _h in grade.grade_do_dia(dia)]
        assert "kids" not in series
        assert series[1] in ("mundo", "comercial")
    assert "kids" not in grade.FILA
    assert grade.VAGAS_HORAS == ("06:30", "11:30", "19:30")


def test_roteiro_kids_rejeitado_e_legado_reconhecido():
    with pytest.raises(RuntimeError, match="Kids cancelado"):
        roteiros.aprovar({"tema": "desenho", "roteiro": "oi"}, "kids")
    assert "kids" not in roteiros.TEMAS
    assert "kids" not in roteiros.CONCEITO
    # Comentário antigo KIDS ainda cai no app separado.
    assert ofertas.CTA_PALAVRA["KIDS"] == "KIDS"
    assert ofertas.FUNIL_OFERTA["KIDS"] == "kidsapp"
