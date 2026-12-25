import inscricao


def test_oferta_mostra_valor_cheio_e_antecipado(monkeypatch):
    # preço é fixo no código (decisão do dono 25/12): .env não manda valor
    monkeypatch.setenv("INCRI_PRECO", "19,99")
    monkeypatch.setenv("INCRI_PRECO_NORMAL", "287,99")
    texto = inscricao.oferta_beta()
    assert "97,99" in texto and "19,99" not in texto
    assert "uma vez" in texto
    assert "Sem mensalidade" in texto


def test_email_valido():
    assert inscricao.email_valido("joao@exemplo.com")
    assert not inscricao.email_valido("joao@exemplo")
    assert not inscricao.email_valido("joao exemplo.com")


def test_fila_guarda_e_aprova(monkeypatch, tmp_path):
    memoria: list[dict] = []
    monkeypatch.setattr(inscricao, "_ler_inscritos", lambda: memoria)
    def gravar(itens):
        memoria[:] = [dict(item) for item in itens]

    monkeypatch.setattr(inscricao, "_gravar_inscritos", gravar)
    monkeypatch.setenv("INCRI_PRECO", "19,99")

    inscricao.abrir_beta("123", "Joao da Silva", "joao@exemplo.com")
    assert inscricao.fila_beta() == {"total": 1, "aprovados": 0, "esperando": 1}

    aprovado = inscricao.aprovar_beta("inscricao:instagram:123")
    assert aprovado["nome"] == "Joao da Silva"
    assert inscricao.fila_beta()["aprovados"] == 1


def test_aviso_fala_do_computador():
    texto = inscricao.aviso_pc("Joao")
    assert "computador simples" in texto
    assert "WhatsApp" in texto
    assert texto.startswith("Joao,")


def test_passo_da_conversa_expira(monkeypatch):
    inscricao.guardar_passo("ig:9", "nome")
    assert inscricao.passo_de("ig:9")[0] == "nome"
    inscricao.limpar_passo("ig:9")
    assert inscricao.passo_de("ig:9") is None
