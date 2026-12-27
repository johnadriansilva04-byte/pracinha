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


def test_nome_bonito_tira_palavra_solta_de_anuncio():
    cru = ("Boa criança carrinho de criança assento extensão placa "
           "voando pena carrinho estendido apoio para os")
    assert ach.nome_bonito(cru) == \
        "Carrinho de criança com assento estendido"
    assert ach.nome_bonito("Fone Bluetooth TWS") == "Fone Bluetooth TWS"
    assert ach.nome_bonito(
        "Kit camisetas masculinas algodão promoção frete grátis novo"
    ) == "Kit camisetas masculinas algodão"


def test_sem_desconto_nao_mostra_de_por():
    p = {"nome": "Carrinho de criança", "preco": "R$ 54,63",
         "preco_antigo": "R$ 54,63", "desconto": 0, "vendidos": ""}
    assert ach.oferta_texto(p) == "Por R$ 54,63"
    assert "-0%" not in ach.oferta_texto(p)
    assert "desconto" not in ach._narracao(p, "VITRINE")
    assert "OFF" not in ach._legenda(p, "VITRINE")


def test_com_desconto_real_mostra_de_por():
    p = {"nome": "Fone TWS", "preco": "R$ 39,90",
         "preco_antigo": "R$ 74,90", "desconto": 47, "vendidos": ""}
    assert ach.oferta_texto(p) == "De R$ 74,90 por R$ 39,90 (-47%)"


def test_produto_bruto_limpa_desconto_falso():
    item = _item()
    item["itemCard"]["itemData"]["itemCardDisplayPrice"] = {
        "price": "5463000", "strikethroughPrice": "5463000",
        "discount": 0}
    p = ach._produto_bruto(item)
    assert p["preco"] == "R$ 54,63"
    assert p["preco_antigo"] == "" and p["desconto"] == 0


def test_aviso_limpo_sem_id_cru():
    p = {"nome": "Boa criança carrinho de criança assento extensão "
                 "placa voando pena carrinho estendido apoio para os"}
    texto = ach.aviso_texto(p, "Por R$ 54,63", {
        "instagram": "18116123402272852",
        "pagina": "1030353099621424",
        "youtube": "https://www.youtube.com/watch?v=fvOvS9C0g-A"})
    assert "Carrinho de criança com assento estendido" in texto
    assert "18116123402272852" not in texto
    assert "1030353099621424" not in texto
    assert "https://www.youtube.com/watch?v=fvOvS9C0g-A" in texto
    assert "Instagram ✓" in texto
