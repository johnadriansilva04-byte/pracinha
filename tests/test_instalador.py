import instalador


def test_gera_chaves_diferentes_e_longas():
    a, b = instalador.gerar_chaves(), instalador.gerar_chaves()
    assert a["CORTES_CHAVE"] != b["CORTES_CHAVE"]
    assert all(len(v) >= 20 for v in a.values())


def test_um_passo_por_vez(monkeypatch):
    for passo in instalador.PASSOS:
        for var in passo["variaveis"]:
            monkeypatch.delenv(var, raising=False)
    assert instalador.proximo()["id"] == "supabase"
