"""Acervo do autor: pasta separada, upload pelo painel e contexto para os agentes."""

import pytest
import autor


@pytest.fixture
def acervo(monkeypatch, tmp_path):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_KEY", raising=False)
    monkeypatch.setattr(autor, "ARQUIVO", str(tmp_path / "videos.jsonl"))
    return tmp_path


def test_enviar_sem_banco_guarda_na_lista(acervo):
    video = acervo / "dia.mp4"
    video.write_bytes(b"conteudo")
    item = autor.enviar(str(video), "meu dia", "rotina de pesquisa", tags="rotina, bastidor")
    assert item["titulo"] == "meu dia"
    assert item["tags"] == ["rotina", "bastidor"]
    assert autor.listar()[0]["titulo"] == "meu dia"


def test_busca_por_tag_e_contexto(acervo):
    video = acervo / "bastidor.mp4"
    video.write_bytes(b"x")
    autor.enviar(str(video), "bastidor de gravação", "como eu gravo", tags="bastidor")
    assert autor.buscar("bastidor")
    texto = autor.contexto("bastidor")
    assert "VÍDEOS GRAVADOS PELO PRÓPRIO AUTOR" in texto
    assert "bastidor de gravação" in texto


def test_extensao_recusada(acervo):
    arquivo = acervo / "nota.txt"
    arquivo.write_text("x")
    with pytest.raises(ValueError):
        autor.enviar(str(arquivo), "x")



def test_aba_de_videos_no_painel():
    import painel

    assert "Meus vídeos" in painel.pagina()
