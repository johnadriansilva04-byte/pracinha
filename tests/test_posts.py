import asyncio

import json
from datetime import datetime, timedelta

import pytest
import posts


@pytest.fixture
def fila(tmp_path, monkeypatch):
    monkeypatch.setattr(posts, "ARQUIVO", tmp_path / "posts.jsonl")
    monkeypatch.setenv("POST_HORARIOS", "08:00,12:00,19:00")
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_KEY", raising=False)
    return tmp_path / "posts.jsonl"


def test_fila_vive_no_supabase(fila, monkeypatch):
    """O disco do container é apagado a cada deploy: a fila tem que estar no cofre."""
    monkeypatch.setenv("SUPABASE_URL", "https://projeto.supabase.co")
    monkeypatch.setenv("SUPABASE_KEY", "chave")
    guardado = {}

    class Resposta:
        status_code = 200

        @staticmethod
        def json():
            return guardado.get("itens", [])

    def fake_post(url, **kwargs):
        assert url.endswith("/storage/v1/object/docs/fila-posts.json")
        guardado["itens"] = json.loads(kwargs["content"].decode())
        return Resposta()

    def fake_get(url, **kwargs):
        return Resposta()

    monkeypatch.setattr(posts.httpx, "post", fake_post)
    monkeypatch.setattr(posts.httpx, "get", fake_get)

    item = posts.agendar("https://x.test/f.png", "no cofre", "2030-01-01T08:00:00-03:00")
    assert guardado["itens"][0]["id"] == item["id"]
    assert posts.por_id(item["id"])["legenda"] == "no cofre"


def test_agendar_com_horario_explicito(fila):
    item = posts.agendar("https://x.test/f.png", "ola", "2030-01-01T08:00:00-03:00")
    assert item["status"] == "fila"
    assert item["quando"] == "2030-01-01T08:00:00-03:00"
    assert posts.por_id(item["id"])["legenda"] == "ola"


def test_sem_horario_pega_proximo_slot(fila):
    item = posts.agendar("https://x.test/f.png", "ola")
    assert item["quando"] is not None
    quando = datetime.fromisoformat(item["quando"])
    assert quando.hour in {8, 12, 19}
    assert quando.tzinfo is not None


def test_slots_nao_se_repetem(fila):
    primeiro = posts.agendar("https://x.test/1.png", "um")
    segundo = posts.agendar("https://x.test/2.png", "dois")
    assert primeiro["quando"] != segundo["quando"]


def test_pendentes_so_depois_da_hora(fila):
    passado = (datetime.now(posts.FUSO) - timedelta(hours=1)).isoformat(timespec="seconds")
    futuro = (datetime.now(posts.FUSO) + timedelta(days=2)).isoformat(timespec="seconds")
    posts.agendar("https://x.test/a.png", "agora", passado)
    posts.agendar("https://x.test/b.png", "depois", futuro)
    assert len(posts.pendentes()) == 1


def test_status_e_ciclo_de_vida(fila):
    item = posts.agendar("https://x.test/f.png", "ola", "2030-01-01T08:00:00-03:00")
    posts.cancelar(item["id"])
    assert posts.por_id(item["id"])["status"] == "cancelado"
    assert posts.excluir(item["id"]) is True
    assert posts.por_id(item["id"]) is None


def test_publicado_sai_da_fila_e_vai_para_o_historico(fila):
    item = posts.agendar("https://x.test/f.png", "ola", "2030-01-01T08:00:00-03:00")
    posts.marcar_publicado(item["id"])
    assert posts.fila() == []
    assert posts.pendentes() == []
    assert [i["id"] for i in posts.publicados()] == [item["id"]]
    assert posts.por_id(item["id"])["status"] == "publicado"
    assert [i["id"] for i in posts.listar()] == [item["id"]]


def test_publicado_nao_entra_na_fila_de_novo(fila):
    item = posts.agendar("https://x.test/f.png", "ola", "2030-01-01T08:00:00-03:00")
    posts.marcar_publicado(item["id"])
    with pytest.raises(ValueError, match="já foi publicado"):
        posts.agendar("https://x.test/f.png", "de novo", "2030-01-02T08:00:00-03:00")


def test_mesma_imagem_nao_entra_duas_vezes(fila):
    posts.agendar("https://x.test/f.png", "ola", "2030-01-01T08:00:00-03:00")
    with pytest.raises(ValueError, match="já está na fila"):
        posts.agendar("https://x.test/f.png", "de novo", "2030-01-02T08:00:00-03:00")


def test_horario_de_post_publicado_segue_ocupado(fila):
    item = posts.agendar("https://x.test/f.png", "ola", "2030-01-01T08:00:00-03:00")
    posts.marcar_publicado(item["id"])
    assert "2030-01-01T08:00:00-03:00" in posts._ocupados()


def test_reordenar_volta_para_fila(fila):
    item = posts.agendar("https://x.test/f.png", "ola", "2030-01-01T08:00:00-03:00")
    posts.marcar_erro(item["id"], "recusado 400")
    novo = posts.reordenar(item["id"])
    assert novo is not None
    atual = posts.por_id(item["id"])
    assert atual["status"] == "fila"
    assert atual["quando"] == novo
    assert atual["erro"] == ""
