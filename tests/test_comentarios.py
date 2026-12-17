import pytest

import cofre
import comentarios


@pytest.fixture
def caderno(monkeypatch):
    dados: dict = {"comentarios": []}
    monkeypatch.setattr(cofre, "ler", lambda *a, **k: dict(dados))

    def gravar(_cofre, _objeto, conteudo, **k):
        dados.clear()
        dados.update(conteudo)
        return True

    monkeypatch.setattr(cofre, "gravar", gravar)
    return dados


def test_separa_pedido_de_informacao():
    assert comentarios.tipo("me manda o link do método") == "pedido"
    assert comentarios.tipo("saiu a notícia no jornal ontem") == "informacao"
    assert comentarios.tipo("isso está errado, mentira") == "critica"
    assert comentarios.tipo("boa, melhor série") == "elogio"
    assert comentarios.tipo("quando começa?") == "duvida"
    assert comentarios.tipo("legal") == "outro"


def test_guarda_o_comentario_com_tipo(caderno):
    registro = comentarios.registrar("maria", "quero o link", origem="comentario")

    assert registro["tipo"] == "pedido"
    assert registro["autor"] == "maria"
    guardados = comentarios.listar()
    assert len(guardados) == 1
    assert guardados[0]["texto"] == "quero o link"


def test_resumo_conta_por_tipo(caderno):
    comentarios.registrar("a", "me manda o link")
    comentarios.registrar("b", "saiu a notícia")
    comentarios.registrar("c", "isso está errado")

    resumo = comentarios.resumo()
    assert resumo["pedido"] == 1
    assert resumo["informacao"] == 1
    assert resumo["critica"] == 1
    assert resumo["elogio"] == 0


def test_comentario_velho_sai_do_caderno(caderno):
    comentarios.registrar("velho", "quero o link")
    caderno["comentarios"][0]["quando"] = "2020-01-01T00:00:00"
    comentarios.registrar("novo", "saiu a notícia")

    autores = [c["autor"] for c in comentarios.listar()]
    assert autores == ["novo"]


def test_o_mais_novo_vem_primeiro(caderno):
    comentarios.registrar("a", "primeiro")
    comentarios.registrar("b", "segundo")

    assert [c["autor"] for c in comentarios.listar()] == ["b", "a"]
