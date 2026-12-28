from novo import telegram_venda


def _api_fake(enviados):
    def api(metodo, dados):
        enviados.append((metodo, dados))
        return {"ok": True}
    return api


def test_estranho_start_recebe_menu_de_venda():
    enviados = []
    ok = telegram_venda.atender(
        {"chat": {"id": 999, "type": "private"}, "text": "/start"},
        chats_reservados={"42"}, api=_api_fake(enviados))
    assert ok is True
    metodo, dados = enviados[0]
    assert metodo == "sendMessage"
    assert dados["chat_id"] == "999"
    assert "Pracinha" in dados["text"]
    assert "autonomia intelectual" in dados["text"].lower()
    assert "soberania" in dados["text"].lower()
    botoes = [b for linha in dados["reply_markup"]["inline_keyboard"]
              for b in linha]
    assert [b.get("url") for b in botoes] == [
        "https://pracinha.online/codigo",
        "https://pracinha.online/metodo",
        "https://collshp.com/pracinhafeb?view=storefront",
        "https://sciencechat.pracinha.online",
        None,
        "https://pracinha.online/links",
    ]
    kids = [b for b in botoes if "Kids" in b["text"]][0]
    assert kids["callback_data"] == "venda:kids"
    assert "R$" not in kids["text"]
    assert "filho" in dados["text"] and "século XXI" in dados["text"]
    assert "R$ 97,99" in botoes[0]["text"]
    assert "R$ 49,99" in botoes[1]["text"]


def test_estranho_oi_e_ola_recebem_menu():
    for texto in ("oi", "Olá!", "/start pracinha21_bot"):
        enviados = []
        assert telegram_venda.atender(
            {"chat": {"id": 7, "type": "private"}, "text": texto},
            api=_api_fake(enviados)) is True
        assert len(enviados) == 1


def test_dono_presenca_grupo_e_outro_texto_nao_recebem_menu():
    enviados = []
    api = _api_fake(enviados)
    assert telegram_venda.atender(
        {"chat": {"id": 42, "type": "private"}, "text": "/start"},
        chats_reservados={"42"}, api=api) is False
    assert telegram_venda.atender(
        {"chat": {"id": -100, "type": "supergroup"}, "text": "/start"},
        api=api) is False
    assert telegram_venda.atender(
        {"chat": {"id": 7, "type": "private"}, "text": "presença"},
        api=api) is False
    assert enviados == []


def test_botao_kids_registra_interesse_e_leva_ao_hub():
    enviados, registrados = [], []
    ok = telegram_venda.atender_callback(
        {"id": "cb1", "data": "venda:kids",
         "from": {"username": "mae", "first_name": "Mãe"},
         "message": {"chat": {"id": 999, "type": "private"}}},
        chats_reservados={"42"}, api=_api_fake(enviados),
        registrar=lambda chat, usuario: registrados.append((chat, usuario)))
    assert ok is True
    assert registrados[0][0] == "999"
    metodo, dados = enviados[-1]
    assert metodo == "sendMessage"
    assert "Pracinha em Ação" in dados["text"]
    assert "filho" in dados["text"] and "século XXI" in dados["text"]
    assert "R$" not in dados["text"]
    botao = dados["reply_markup"]["inline_keyboard"][0][0]
    assert botao["url"] == "https://pracinha.online/links"
