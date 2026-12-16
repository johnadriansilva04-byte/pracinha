

def test_numero_torto_cai_no_padrao(monkeypatch):
    import alerta

    monkeypatch.setenv("ALERTA_WHATSAPP", "4899988")  # sem o 55: número não serve
    assert alerta.numero() == "554899880030"


def test_numero_bom_e_respeitado(monkeypatch):
    import alerta

    monkeypatch.setenv("ALERTA_WHATSAPP", "+55 48 99123-4567")
    assert alerta.numero() == "5548991234567"
