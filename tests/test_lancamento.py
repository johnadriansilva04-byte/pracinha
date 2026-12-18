from datetime import date

import lancamento


def test_antes_do_lancamento_e_fila():
    assert not lancamento.liberado(date(2026, 12, 18))
    assert lancamento.liberado(date(2027, 5, 4))
