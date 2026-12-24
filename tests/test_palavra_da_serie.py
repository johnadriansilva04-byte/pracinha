"""Cada série pede uma palavra no post, e a palavra abre o fluxo que termina em venda."""

import palavras
import posts
import series


def test_toda_serie_tem_palavra_propria():
    vistas = [series.palavra(nome) for nome in series.SERIES]

    assert all(vistas), vistas
    assert len(vistas) == len(set(vistas)), vistas


def test_legenda_de_qualquer_serie_pede_a_palavra():
    legenda = posts._com_rodape("Episódio 3 do arquivo.", "cinema")

    assert "Comenta a palavra ARQUIVO" in legenda
    assert legenda.startswith("Episódio 3 do arquivo.")


def test_palavra_no_comentario_abre_o_fluxo_da_serie():
    assert palavras.fluxo("TRINCHEIRA") == "serie:guerra"
    assert palavras.fluxo("quero ver o arquivo") == "serie:cinema"
    assert palavras.fluxo("bom dia, tudo bem?") is None





def test_cta_em_outra_redacao_nao_duplica_na_legenda():
    legenda = posts._com_rodape(
        "Ataques cibernéticos custam caro.\n\n"
        "Comenta a palavra MAQUINAS que eu te mando o método no direct.",
        "maquinas",
    )
    assert legenda.lower().count("comenta a palavra") == 1


def test_frase_repetida_sai_da_legenda():
    legenda = posts._com_rodape("O fato é este. O fato é este.", "cinema")
    assert legenda.count("O fato é este.") == 1
