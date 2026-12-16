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
