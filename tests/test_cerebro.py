from datetime import date

import cerebro


def test_idade_conta_dos_dias_de_vida():
    assert cerebro.idade(date(2026, 12, 18)) == 1
    assert cerebro.idade(date(2026, 12, 17)) == 0


def test_contexto_traz_identidade_e_idade(monkeypatch):
    monkeypatch.setattr(cerebro, "_diario", lambda: [])
    texto = cerebro.contexto()
    assert "Pracinha" in texto and "vivo há" in texto
