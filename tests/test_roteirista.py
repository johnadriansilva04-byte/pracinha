"""O roteirista: o dossiê do pesquisador vira fala completa, e o worker entrega o dossiê."""

from pathlib import Path

import cinema
import roteirista


BOM = (
    "Em 1938 o caminhão do INCE parava na porta da escola com o projetor. "
    "A criançada via a aranha na tela antes de ver a aranha de verdade. "
    "O filme era a aula que o Estado não tinha dinheiro para dar. "
    "Se o país filmava a própria ciência, quem decide hoje o que o povo aprende?"
)


def test_texto_completo_passa():
    assert roteirista.validar(BOM, 30) == []


def test_curto_demais_nao_passa():
    problemas = roteirista.validar("Em 1938 o INCE levava filmes.", 45)
    assert any("curto demais" in p for p in problemas)


def test_sem_numero_nao_passa():
    texto = (
        "O caminhão do INCE parava na porta da escola com o projetor e a criançada "
        "via a aranha na tela antes de ver a aranha de verdade. O filme era a aula "
        "que o Estado não dava. Quem decide o que o país aprende? Responde aqui embaixo."
    )
    problemas = roteirista.validar(texto, 30)
    assert any("sem número" in p for p in problemas)


def test_sem_documento_nao_passa():
    texto = (
        "Em 1938 o caminhão parava na porta da escola com o projetor e a criançada "
        "via a aranha na tela antes de ver a aranha de verdade. Era a aula que o "
        "Estado não dava. Quem decide o que o país aprende? Responde aqui embaixo."
    )
    problemas = roteirista.validar(texto, 30)
    assert any("sem documento" in p for p in problemas)


def test_fecho_fraco_nao_passa():
    texto = BOM.replace("Se o país filmava a própria ciência, quem decide hoje o que o povo aprende?", "Acabou.")
    problemas = roteirista.validar(texto, 30)
    assert any("fecho" in p for p in problemas)


def test_sem_modelo_monta_com_os_fatos_do_dossie():
    dossie = cinema.dossie(cinema.FILMES[0], "cinema")
    pronto = roteirista.escrever(dossie, serie="cinema", segundos=45)

    assert pronto["origem"] == "reserva"
    assert pronto["fala"]
    assert "1938" in pronto["fala"]
    assert "INCE" in pronto["fala"]
    assert pronto["legenda"]


def test_dossie_do_cinema_leva_ano_e_instituicao():
    dossie = cinema.dossie(cinema.FILMES[0], "cinema")

    assert dossie["tema"].startswith("Aranhas")
    assert dossie["serie"] == "cinema"
    assert any("1938" in fato["fato"] for fato in dossie["fatos"])
    assert all(fato["fonte"] for fato in dossie["fatos"])


