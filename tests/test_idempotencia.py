"""Lei 1: timeout não prova que a ação falhou — chave única por episódio."""

import posts


def _item(**kw):
    base = {"serie": "guerra", "quando": "2026-12-19T18:00:00-03:00",
            "imagem": "https://x.test/motor-abc.mp4"}
    return {**base, **kw}


def test_chave_estavel():
    assert posts.chave_idempotencia(_item()) == posts.chave_idempotencia(_item())
    assert posts.chave_idempotencia(_item()) != posts.chave_idempotencia(_item(serie="brasil"))


def test_crash_no_meio_conta_como_tentativa(tmp_path, monkeypatch):
    monkeypatch.setattr(posts, "ARQUIVO", tmp_path / "posts.jsonl")
    monkeypatch.setattr(posts, "PUBLICADOS", tmp_path / "publicados.jsonl")
    item = posts.agendar("https://x.test/v.mp4", "legenda", "2027-01-01T18:00:00-03:00", "guerra")
    assert not posts.ja_tentou(item)
    assert posts.reservar(item["id"])
    voltou = posts.por_id(item["id"])  # processo morreu publicando e voltou
    assert voltou["vezes_reservado"] == 1 and posts.ja_tentou(voltou)
    assert voltou["chave_idempotencia"] == item["chave_idempotencia"]


def test_recibo_por_canal(tmp_path, monkeypatch):
    monkeypatch.setattr(posts, "ARQUIVO", tmp_path / "posts.jsonl")
    monkeypatch.setattr(posts, "PUBLICADOS", tmp_path / "publicados.jsonl")
    item = posts.agendar("https://x.test/v2.mp4", "legenda", "2027-01-02T18:00:00-03:00", "guerra")
    posts.marcar_canal(item["id"], ["instagram"], {"instagram": "media-123"})
    salvo = posts.por_id(item["id"])
    assert salvo["canais_ok"] == ["instagram"]
    assert salvo["recibos"]["instagram"] == "media-123"


def test_mesmo_episodio_nao_entra_duas_vezes(tmp_path, monkeypatch):
    monkeypatch.setattr(posts, "ARQUIVO", tmp_path / "posts.jsonl")
    monkeypatch.setattr(posts, "PUBLICADOS", tmp_path / "publicados.jsonl")
    posts.agendar("https://x.test/v3.mp4", "legenda um", "2027-01-03T18:00:00-03:00", "guerra")
    try:
        posts.agendar("https://x.test/v3.mp4", "legenda dois", "2027-01-03T18:00:00-03:00", "guerra")
        raise AssertionError("duplicou")
    except ValueError:
        pass
