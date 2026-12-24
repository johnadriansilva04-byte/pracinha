import comercial
import questao


def test_comercial_mescla_codigo_com_rodizio_ate_maio(monkeypatch):
    import lancamento

    monkeypatch.setattr(lancamento, "liberado", lambda: False)
    assert comercial.peca_do_dia(0)["chave"] == "OFFER_CODIGO"
    assert comercial.peca_do_dia(1)["chave"] != "OFFER_CODIGO"
    monkeypatch.setattr(lancamento, "liberado", lambda: True)
    assert comercial.peca_do_dia(0)["chave"] != "OFFER_CODIGO"


def test_legenda_fallback_nao_e_so_a_pergunta():
    legenda = questao._legenda_reserva(
        {"legenda": "", "historia": ["O fato aconteceu."], "pergunta": "E aí?"}
    )
    assert "O fato aconteceu." in legenda and legenda.strip() != "E aí?"


