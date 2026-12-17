import pytest

import cofre
import maquinas


@pytest.fixture
def caderno(monkeypatch):
    dados: dict = {}
    monkeypatch.setattr(cofre, "ler", lambda *a, **k: dict(dados))

    def gravar(_cofre, _objeto, conteudo, **k):
        dados.clear()
        dados.update(conteudo)
        return True

    monkeypatch.setattr(cofre, "gravar", gravar)
    return dados


def test_sem_memoria_o_contexto_e_vazio(caderno):
    assert maquinas.falas() == []
    assert maquinas.contexto() == ""


def test_anotar_guarda_o_episodio_e_o_contexto_lembra(caderno):
    maquinas.anotar(
        "2026-12-17",
        3,
        "Empresa demite equipe e culpa a IA",
        "https://x.test/n",
        "X",
        "A decisão de automatizar foi humana.",
        "Quem assinou a demissão?",
    )

    assert len(maquinas.falas()) == 1
    texto = maquinas.contexto()
    assert "Episódio 3" in texto
    assert "Empresa demite equipe e culpa a IA" in texto
    assert "A decisão de automatizar foi humana." in texto


def test_o_mais_novo_aparece_primeiro_e_nao_se_repete(caderno):
    maquinas.anotar("2026-12-17", 3, "primeira", "https://x.test/a", "X", "tese A", "pergunta A")
    maquinas.anotar("2026-12-18", 4, "segunda", "https://x.test/b", "X", "tese B", "pergunta B")

    assert [f["manchete"] for f in maquinas.falas()] == ["segunda", "primeira"]
    assert maquinas.ja_falou("https://x.test/a") is True
    assert maquinas.ja_falou("https://x.test/zzz") is False
    assert maquinas.ja_falou("") is False


def test_contexto_respeita_o_limite(caderno):
    for numero in range(1, 16):
        maquinas.anotar("2026-12-17", numero, f"manchete {numero}", "", "X", "tese", "frase")

    texto = maquinas.contexto(quantas=5)
    assert texto.count("- Episódio") == 5
    assert "Episódio 15" in texto
