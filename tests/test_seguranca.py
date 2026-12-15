import seguranca


def setup_function():
    seguranca._ultima.clear()


def test_reconhece_pedido_de_raio_x():
    assert seguranca.pediu("quero o raio-x de segurança")
    assert seguranca.pediu("me testa aí")
    assert not seguranca.pediu("quanto custa o kit")


def test_resposta_vem_na_mesma_mensagem():
    texto = seguranca.responder("u1")
    pergunta = next(p for p, _ in seguranca.PERGUNTAS if texto.startswith(p))
    assert "Resposta:" in texto
    assert len(texto) < 320


def test_nao_repete_a_mesma_pergunta_em_seguida():
    primeira = seguranca.responder("u1")
    segunda = seguranca.responder("u1")
    assert primeira.split(" Resposta:")[0] != segunda.split(" Resposta:")[0]


def test_convite_do_curso_aparece_quando_configurado(monkeypatch):
    monkeypatch.setenv("HACKERS_LINK", "https://hackersdobem.org.br")
    assert "hackersdobem.org.br" in seguranca.responder("u2")


def test_sem_link_nao_sobra_texto_quebrado(monkeypatch):
    monkeypatch.delenv("HACKERS_LINK", raising=False)
    texto = seguranca.responder("u3")
    assert "{" not in texto and "http" not in texto
