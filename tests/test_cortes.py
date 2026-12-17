from datetime import timedelta

import pytest

import cinema
import cortes
import posts
import questao


@pytest.fixture
def limpo(tmp_path, monkeypatch):
    monkeypatch.setattr(posts, "ARQUIVO", tmp_path / "posts.jsonl")
    monkeypatch.setattr(posts, "PUBLICADOS", tmp_path / "publicados.jsonl")
    monkeypatch.setenv("POST_HORARIOS", "00:00,02:00,07:00,12:00,15:00,18:00")
    guardado = {"itens": []}
    monkeypatch.setattr(cortes, "_ler", lambda: list(guardado["itens"]))
    monkeypatch.setattr(cortes, "_gravar", lambda itens: guardado.update(itens=list(itens)))
    monkeypatch.setattr(cinema, "_ler", lambda *a: {"episodios": []})
    monkeypatch.setattr(cinema, "_gravar", lambda dados, *a: None)
    return guardado


def _vencer(guardado, minutos=25):
    for item in guardado["itens"]:
        if item.get("status") == "cortando":
            item["reservado_em"] = (posts._agora() - timedelta(minutes=minutos)).isoformat(timespec="seconds")


def test_reserva_vencida_volta_para_a_fila(limpo):
    pedido = cortes.enfileirar("cinema:abc", "cinema", 45, "Aranhas")
    assert cortes.reservar(pedido["id"]) is not None
    assert cortes.pendentes() == []

    _vencer(limpo)

    assert [i["id"] for i in cortes.pendentes()] == [pedido["id"]]
    assert cortes.reservar(pedido["id"]) is not None


def test_pedido_reaproveita_a_reserva_vencida(limpo):
    velho = cortes.enfileirar("cinema:abc", "cinema", 45, "Aranhas")
    cortes.reservar(velho["id"])
    _vencer(limpo)

    novo = cortes.enfileirar("cinema:abc", "cinema", 45, "Aranhas")

    assert novo["id"] == velho["id"]
    assert novo["status"] == "pedido"
    assert "reservado_em" not in novo
    assert len(limpo["itens"]) == 1


def test_reserva_recente_nao_e_roubada(limpo):
    pedido = cortes.enfileirar("cinema:abc", "cinema", 45, "Aranhas")
    cortes.reservar(pedido["id"])

    novo = cortes.enfileirar("cinema:abc", "cinema", 45, "Aranhas")

    assert novo["id"] == pedido["id"]
    assert novo["status"] == "cortando"
    assert cortes.pendentes() == []


def test_descartar_tira_dos_prontos(limpo):
    pedido = cortes.enfileirar("cinema:abc", "cinema", 45, "Aranhas", episodio=2)
    cortes.concluir(pedido["id"], "https://x.test/corte.mp4", "Episódio 2 do Cinema de Arquivo")
    assert cortes.prontos("cinema")

    cortes.descartar(pedido["id"], "episódio já foi ao ar")

    assert cortes.prontos("cinema") == []
    assert limpo["itens"][0]["status"] == "descartado"


def test_video_pronto_assume_o_card_do_mesmo_episodio(limpo):
    pedido = cortes.enfileirar("cinema:abc", "cinema", 45, "Aranhas", episodio=3)
    cortes.concluir(pedido["id"], "https://x.test/corte.mp4", "Episódio 3 do Cinema de Arquivo.\nO vídeo.")
    card = posts.agendar(
        "https://x.test/card.png",
        "Episódio 3 do Cinema de Arquivo.\nO card.",
        (posts._agora() + timedelta(hours=3)).isoformat(timespec="seconds"),
        serie="cinema",
    )

    trocado = questao.trocar_cards_por_cortes()

    assert trocado and trocado["imagem"] == "https://x.test/corte.mp4"
    atual = posts.por_id(card["id"])
    assert atual["imagem"] == "https://x.test/corte.mp4"
    assert "O vídeo." in atual["legenda"]
    assert cortes.prontos("cinema") == []


def test_video_sem_card_nao_mexe_na_fila(limpo):
    pedido = cortes.enfileirar("cinema:abc", "cinema", 45, "Aranhas", episodio=9)
    cortes.concluir(pedido["id"], "https://x.test/corte.mp4", "Episódio 9 do Cinema de Arquivo")
    card = posts.agendar(
        "https://x.test/card.png",
        "Episódio 3 do Cinema de Arquivo.\nO card.",
        (posts._agora() + timedelta(hours=3)).isoformat(timespec="seconds"),
        serie="cinema",
    )

    assert questao.trocar_cards_por_cortes() is None
    assert posts.por_id(card["id"])["imagem"] == "https://x.test/card.png"
    assert len(cortes.prontos("cinema")) == 1
