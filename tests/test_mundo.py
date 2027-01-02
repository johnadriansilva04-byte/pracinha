"""Pauta única mesmo mundo: adaptação idempotente, funil MUNDO,
longo e trava exigindo vinheta."""
from novo import legenda, mundo, ofertas, trava, webhook

VELHO = ("Ada Lovelace escreveu o primeiro programa da história e "
         "quase ninguém acreditou nela na época. O papel guardou a "
         "prova por mais de cem anos, até o mundo perceber o tamanho "
         "daquilo. Comenta a palavra PERSONAGENS que eu te mando o "
         "resto no direct.")


def test_adaptar_texto_idempotente_um_cta():
    novo = mundo.adaptar_texto(VELHO)
    assert mundo.padrao_ok(novo)
    assert novo.startswith("Você sabe o que aconteceu?")
    assert "PERSONAGENS" not in novo
    assert mundo.adaptar_texto(novo) == novo


def test_adaptar_roteiro_e_longo():
    r = mundo.adaptar_roteiro({"tema": "Ada", "roteiro": VELHO,
                               "sem_narracao": True})
    assert r["cta"] == "MUNDO" and "sem_narracao" not in r
    longo = mundo.adaptar_longo({"titulo": "Ada", "cenas": [
        {"fala": "Ela escreveu o programa."},
        {"fala": "O papel guardou a prova. Comenta a palavra CIENCIA."}]})
    assert longo["cenas"][0]["fala"].startswith("Você sabe o que aconteceu?")
    assert "Estamos no mesmo mundo?" in longo["cenas"][-1]["fala"]
    assert "palavra MUNDO" in longo["descricao"]
    assert mundo.adaptar_longo(longo) == longo


def test_funil_mundo_publico_seguir_direct_sem_vender():
    legenda_txt = legenda.montar("Ada Lovelace", VELHO, "personagens")
    assert "palavra MUNDO" in legenda_txt
    publico, direct = webhook.montar_funil(
        {"id": "m1", "autor": "fulana"}, "MUNDO", legenda_txt)
    assert "Segue aqui" in publico and "direct" in publico
    assert "http" not in publico and "R$" not in publico
    assert "mesmo mundo" in direct.lower()
    assert ofertas.palavra_da_serie("MUNDO", "guerra")
    assert ofertas.palavras_da_serie("brasil")[0] == "MUNDO"


def test_funil_mundo_achadinho_entrega_vitrine():
    publico, direct = webhook.montar_funil(
        {"id": "m2", "autor": "fulana"}, "MUNDO",
        "🔥 Achadinho do dia\n\nCopo térmico\n\nSegue aqui e comenta "
        "a palavra MUNDO que eu te mando o resto no direct.")
    assert "http" not in publico
    assert "vitrine" in direct.lower()
    assert "collshp.com" in direct


def test_trava_exige_vinheta_e_mundo():
    item = {"serie": "mundo", "tema": "Ada Lovelace",
            "legenda": "Ada Lovelace\n\nSegue aqui e comenta a palavra MUNDO",
            "formato": "curto",
            "conferencia": {"itens": {k: True for k in trava.ITENS_OBRIGATORIOS}}}
    assert trava.conferir(item, [], []) == []
    item["conferencia"]["itens"]["vinheta_mundo"] = False
    assert any("vinheta_mundo" in m for m in trava.conferir(item, [], []))
    item["serie"] = "kids"
    assert any("Kids cancelado" in m for m in trava.conferir(item, [], []))


def test_fecho_16_variacoes_ordem_cta_retorno():
    assert len(mundo.FECHOS) == 16
    assert len(set(mundo.FECHOS)) == 16
    novo = mundo.adaptar_texto(VELHO)
    assert novo.endswith("Estamos no mesmo mundo?")
    assert novo.index(mundo.fecho_de(novo)) < novo.index("palavra MUNDO")
    assert novo.index("palavra MUNDO") < novo.rindex("Estamos no mesmo mundo?")
