"""Funil de comentários do YouTube: gatilhos e resposta."""
import novo.funil_youtube as fy


def test_vitrine_pela_palavra():
    tipo, link = fy.classificar("VITRINE")
    assert tipo == "vitrine"
    assert "collshp" in link


def test_vitrine_por_categoria():
    tipo, _ = fy.classificar("quero ver as roupas da vitrine")
    assert tipo == "vitrine"


def test_produto_pelo_catalogo():
    tipo, link = fy.classificar("quanto custa o código?")
    assert tipo == "produto"
    assert link == ""


def test_intencao_de_compra_generica():
    tipo, _ = fy.classificar("quero comprar, como faço?")
    assert tipo == "produto"


def test_comentario_comum_nao_e_funil():
    tipo, link = fy.classificar("que vídeo massa, parabéns!")
    assert tipo == ""
    assert link == ""


def test_resposta_produto_direciona_instagram():
    texto = fy.resposta_para("produto")
    assert "instagram" in texto.lower() or "@" in texto
    assert "http" not in texto  # checkout não sai em comentário


def test_resposta_vitrine_traz_link():
    texto = fy.resposta_para("vitrine", "https://loja.exemplo/x")
    assert "https://loja.exemplo/x" in texto
