"""Regressão 28/12/2026: a série é Voz das Máquinas, não "Máquinas".

Defeitos que o dono apontou: nome de tela errado na grade (painel e
legenda diziam MÁQUINAS) e conceito misturado com Leis da
Programação (roteiro de conferir/errar/publicar duas vezes dentro
da série). Conceito certo: medo humano de perder o controle pra IA
que ele criou e deixou eficiente, máquinas zoando esse medo, defesa
e democracia, sem dominar nada.
"""
from novo import grade, ofertas, roteiros, webhook


def test_nome_da_serie_e_voz_das_maquinas():
    assert grade.NOME["maquinas"] == "VOZ DAS MÁQUINAS"
    vagas = grade.vagas(__import__("datetime").datetime(
        2026, 12, 28, tzinfo=grade.FUSO), dias=4)
    nomes = {v["nome"] for v in vagas if v["serie"] == "maquinas"}
    assert nomes == {"VOZ DAS MÁQUINAS"}


def test_conceito_e_medo_e_defesa_nao_leis():
    conceito = roteiros.CONCEITO["maquinas"].lower()
    assert "perder o controle" in conceito
    assert "eficiência que criou" in conceito
    assert "não quer dominar" in conceito
    assert "leis da programação" in conceito  # proibido, nomeado
    temas = " ".join(roteiros.TEMAS["maquinas"]).lower()
    assert "medo" in temas
    assert "confer" not in temas


def test_palavra_voz_cai_no_funil_e_conferir_saiu():
    assert ofertas.palavra_da_serie("VOZ", "maquinas")
    assert ofertas.palavra_da_serie("MAQUINAS", "maquinas")
    assert "CONFERIR" not in ofertas.CTA_PALAVRA
    material = webhook.FUNIL["MAQUINAS"]["material"]
    assert "Voz das Máquinas" in material
    assert "dominar" in material
