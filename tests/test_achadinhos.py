"""Achadinhos: produto da vitrine -> comercial narrado."""
import novo.achadinhos as ach


def _item(**kw):
    base = {
        "linkId": "1", "link": "https://s.shopee.com.br/x",
        "linkName": "Fone Bluetooth TWS", "image": "br-abc",
        "itemCard": {"itemCardDisplayedAsset": {
            "images": ["br-abc", "br-def"],
            "displayPrice": {"price": "3990000"}},
            "itemData": {
                "isSoldOut": False,
                "itemCardDisplayPrice": {
                    "price": "3990000", "strikethroughPrice": "7490000",
                    "discount": 47},
                "itemCardDisplaySoldCount": {
                    "historicalSoldCountText": "100mil+ Vendido(s)"}}},
    }
    base.update(kw)
    return base


def test_produto_bruto_normaliza():
    p = ach._produto_bruto(_item())
    assert p["nome"] == "Fone Bluetooth TWS"
    assert p["preco"] == "R$ 39,90"
    assert p["preco_antigo"] == "R$ 74,90"
    assert p["desconto"] == 47
    assert p["imagens"][0].endswith("/br-abc")
    assert len(p["imagens"]) == 2


def test_produto_bruto_pula_esgotado_e_sem_foto():
    assert ach._produto_bruto(_item(
        itemCard={"itemCardDisplayedAsset": {"images": []},
                  "itemData": {"isSoldOut": True}})) is None
    assert ach._produto_bruto(_item(
        image="", itemCard={"itemCardDisplayedAsset": {"images": []},
                            "itemData": {}})) is None


def test_brl():
    assert ach._brl("3990000") == "R$ 39,90"
    assert ach._brl("0") == ""
    assert ach._brl("abc") == ""


def test_narracao_tem_gatilho():
    p = {"nome": "Fone TWS", "preco": "R$ 39,90",
         "preco_antigo": "R$ 74,90", "desconto": 47,
         "vendidos": "100mil+ Vendido(s)"}
    texto = ach._narracao(p, "VITRINE")
    assert "Fone TWS" in texto and "VITRINE" in texto
    assert "39,90" in texto and "74,90" in texto


def test_legenda_tem_oferta_e_hashtag():
    p = {"nome": "Fone TWS", "preco": "R$ 39,90",
         "preco_antigo": "", "desconto": 0, "vendidos": ""}
    leg = ach._legenda(p, "VITRINE")
    assert "VITRINE" in leg and "#achadinhos" in leg


def test_catalogo_proprio_so_com_preco(monkeypatch):
    monkeypatch.setenv("KIT_PRECO_VALOR", "49,99")
    monkeypatch.setenv("INCRI_PRECO", "97,49")
    monkeypatch.setenv("INCRI_PRECO_NORMAL", "287,99")
    cat = ach._catalogo_proprio()
    ids = {p["id"] for p in cat}
    assert "proprio-metodo" in ids and "proprio-beta" in ids
    for p in cat:
        assert p["produto_proprio"] and p["imagens"] and p["palavra"]


def test_narracao_propria_aponta_gatilho():
    p = {"nome": "Método Pracinha — ebook completo",
         "descricao": "análise de disputas", "preco": "R$ 49,99",
         "produto_proprio": True}
    texto = ach._narracao(p, "METODO")
    assert "Método Pracinha" in texto and "METODO" in texto
    assert "49,99" in texto and "Achadinho" not in texto
