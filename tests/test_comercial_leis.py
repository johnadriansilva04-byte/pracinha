"""Comercial das Leis da Programação: mescla no rodízio sem substituir ninguém."""

import comercial


def test_peca_das_leis_no_padrao():
    item = comercial.peca_das_leis()
    palavras = len(item["texto"].split())
    assert 85 <= palavras <= 125
    assert item["texto"].count("Comenta LEI") == 1
    assert "sim ou não" not in item["texto"].lower()
    texto = comercial.legenda(item)
    assert "Leis da Programação" in texto
    assert "R$" not in texto  # sem preço inventado


def test_leis_mescla_sem_tirar_codigo_nem_rodizio(monkeypatch):
    monkeypatch.setattr(comercial.campanha, "ativa", lambda: False)
    chaves = [comercial.peca_do_dia(e)["chave"] for e in range(8)]
    assert "OFFER_CODIGO" in chaves  # fila do código segue nas edições pares
    assert "LEIS" in chaves  # anúncio das Leis entra no rodízio
    assert any(c not in ("OFFER_CODIGO", "LEIS") for c in chaves)  # rodízio segue
