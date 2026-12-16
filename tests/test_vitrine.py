import vitrine


def test_plano_cobre_o_video_inteiro_em_cortes_curtos():
    plano = vitrine.plano(225)
    assert sum(c["segundos"] for c in plano) == 225
    assert all(c["segundos"] in (15, 30) for c in plano)
    assert [c["segundos"] for c in plano[:4]] == [30, 15, 30, 15]


def test_video_curto_nao_gera_corte_de_menos_de_15s():
    assert vitrine.plano(40) == [{"inicio": 0.0, "segundos": 30}]
    assert vitrine.plano(10) == []


def test_chamada_entrega_a_palavra(monkeypatch):
    monkeypatch.setenv("VITRINE_PALAVRA", "achadinho")
    assert "ACHADINHO" in vitrine.chamada()


def test_roteiro_de_30s_tem_a_apresentacao_inteira():
    texto = vitrine.roteiro(30)
    assert "gerente da loja de afiliados do Dr. John" in texto
    assert "melhores preços do mercado" in texto
    assert vitrine.palavra() in texto
    assert "Shopee" in texto


def test_roteiro_de_15s_e_curto_mas_entrega_a_palavra():
    texto = vitrine.roteiro(15)
    assert len(texto) < len(vitrine.roteiro(30))
    assert vitrine.palavra() in texto
    assert "loja de afiliados" in texto


def test_capa_e_png_de_retrato():
    dados = vitrine.capa("BLUSA")
    assert dados.startswith(b"\x89PNG")
    from PIL import Image
    import io

    assert Image.open(io.BytesIO(dados)).size == (720, 1280)


def test_legenda_avisa_que_e_link_de_afiliado_e_nao_cita_preco(monkeypatch):
    monkeypatch.setenv("VITRINE_LINK", "https://s.shopee.com.br/exemplo")
    texto = vitrine.legenda("blusa")
    assert "afiliado" in texto.lower()
    assert "https://s.shopee.com.br/exemplo" in texto
    assert "R$" not in texto


def test_varias_vitrines_escolhem_pela_categoria(monkeypatch):
    import json

    monkeypatch.setenv(
        "VITRINE_JSON",
        json.dumps(
            [
                {"nome": "moda", "palavra": "blusa", "link": "https://s.shopee.com.br/moda",
                 "categorias": ["blusa", "vestido"]},
                {"nome": "casa", "palavra": "casa", "link": "https://s.shopee.com.br/casa",
                 "categorias": ["casa", "cozinha"]},
            ]
        ),
    )
    assert vitrine.link("blusa") == "https://s.shopee.com.br/moda"
    assert vitrine.palavra("cozinha") == "CASA"
    assert "CASA" in vitrine.chamada(0, "casa")
    assert vitrine.escolher("bicicleta")["nome"] == "moda"
    assert "https://s.shopee.com.br/casa" in vitrine.legenda("casa")


def test_vitrine_json_quebrado_nao_derruba_o_bot(monkeypatch):
    monkeypatch.setenv("VITRINE_JSON", "{isso não é json")
    monkeypatch.setenv("VITRINE_PALAVRA", "achadinho")
    assert len(vitrine.vitrines()) == 1
    assert vitrine.palavra() == "ACHADINHO"
