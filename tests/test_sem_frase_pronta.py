"""Fecho sem frase pronta: um CTA só, pergunta do episódio."""

import posts
import series


def test_sem_chamada_enlatada_no_codigo():
    assert not hasattr(series, "chamada_do_dia")
    assert not hasattr(series, "CHAMADAS")
    assert not hasattr(series, "pedido_de_voto")


def test_rodape_nao_empilha_cta_nem_frase_pronta():
    legenda = posts._com_rodape(
        "Quem assina embaixo? Comenta a palavra FUTURO que eu te mando o resto no direct.",
        "questao",
    )
    assert legenda.count("Comenta a palavra") == 1
    assert "Você sabia que isso ainda pesa hoje" not in legenda
    assert "sim ou não" not in legenda
