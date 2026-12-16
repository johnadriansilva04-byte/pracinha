import json

import pytest

import roteiros


@pytest.fixture
def arquivo(tmp_path, monkeypatch):
    destino = tmp_path / "roteiros.json"
    monkeypatch.setattr(roteiros, "ARQUIVO", destino)
    monkeypatch.setattr(roteiros.posts, "_cofre", lambda: ("", ""))
    return destino


def test_roteiro_usado_nao_volta(arquivo):
    assert roteiros.acrescentar([
        {"serie": "cinema", "titulo": "UM", "fala": "fala um"},
        {"serie": "cinema", "titulo": "DOIS", "fala": "fala dois"},
    ]) == 2

    primeiro = roteiros.sortear("cinema")
    assert primeiro["titulo"] == "UM"
    roteiros.usar(primeiro["id"], "post-1")

    segundo = roteiros.sortear("cinema")
    assert segundo["titulo"] == "DOIS"
    assert roteiros.restantes("cinema") == 1


def test_titulo_repetido_nao_entra(arquivo):
    roteiros.acrescentar([{"serie": "guerra", "titulo": "O BRASIL FOI", "fala": "a"}])
    assert roteiros.acrescentar([{"serie": "guerra", "titulo": "o brasil foi", "fala": "b"}]) == 0


def test_resumo_conta_o_que_sobra(arquivo):
    roteiros.acrescentar([
        {"serie": "cinema", "titulo": "A", "fala": "a"},
        {"serie": "cinema", "titulo": "B", "fala": "b"},
    ])
    roteiros.usar(roteiros.sortear("cinema")["id"])
    assert roteiros.resumo()["cinema"] == {"total": 2, "restam": 1}


def test_serie_sem_roteiro_devolve_nada(arquivo):
    assert roteiros.sortear("inexistente") is None
