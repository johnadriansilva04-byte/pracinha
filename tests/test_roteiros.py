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
    conta = roteiros.resumo()["cinema"]
    assert conta["total"] == 2 and conta["restam"] == 1


def test_serie_sem_roteiro_devolve_nada(arquivo):
    assert roteiros.sortear("inexistente") is None


def test_previsao_conta_dias_e_data(arquivo, monkeypatch):
    monkeypatch.setattr(roteiros, "CORTES_POR_ROTEIRO", 10)
    monkeypatch.setattr(roteiros, "POSTS_POR_DIA", 1)
    roteiros.acrescentar([{"serie": "cinema", "titulo": "A", "fala": "a"}])
    previsao = roteiros.previsao("cinema")
    assert previsao["restam"] == 1
    assert previsao["dias"] == 10
    assert len(previsao["ate"]) == 10


def test_repor_so_as_series_curtas(arquivo, monkeypatch):
    roteiros.acrescentar([
        {"serie": "cinema", "titulo": f"CHEIO {n}", "fala": "a"} for n in range(5)
    ])
    pedidos = []

    def falso(serie, quantos):
        pedidos.append(serie)
        return [{"serie": serie, "titulo": f"NOVO {serie}", "fala": "x" * 60}]

    monkeypatch.setattr(roteiros, "_pedir_a_ia", falso)
    entraram = roteiros.repor_o_que_falta(minimo=3, quantos=1)
    assert "cinema" not in entraram
    assert entraram.get("guerra") == 1
    assert "cinema" not in pedidos


FALA_BOA = (
    "Um nome errado pode apagar uma pessoa do sistema? "
    "O cadastro diz uma coisa, o documento diz outra, e quem paga a diferença é sempre o cidadão. "
    "A virada é simples: o dado certo já estava no arquivo do próprio Estado, esperando alguém conferir. "
    "Enquanto ninguém confere, a pessoa perde prazo, benefício e anos de vida em fila de balcão. "
    "Documento guardado sem conferência não protege ninguém, só ocupa prateleira. "
    "Na sua cidade, qual papel já te fez voltar outro dia? Comenta a palavra PAIS."
)


def test_maquinas_entra_na_reposicao_automatica():
    # Série eterna das 21h não pode ficar fora da reserva: era a única com 1 roteiro.
    assert "maquinas" in roteiros.TEMAS


def test_fala_curta_demais_nao_entra_na_reserva():
    assert roteiros.problemas_da_fala("Fala curta. Comenta aí?")
    assert roteiros.problemas_da_fala(FALA_BOA) == []


def test_fala_com_frase_pronta_e_dois_cta_reprova():
    ruim = FALA_BOA + " Comenta de novo: sim ou não?"
    problemas = roteiros.problemas_da_fala(ruim)
    assert any("CTA" in p for p in problemas)
    assert any("frase pronta" in p for p in problemas)
