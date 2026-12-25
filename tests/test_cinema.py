import re
import subprocess
import asyncio
from pathlib import Path

import pytest

import cinema
import cortes
import posts
import questao
import series


@pytest.fixture
def limpo(tmp_path, monkeypatch):
    monkeypatch.setattr(posts, "ARQUIVO", tmp_path / "posts.jsonl")
    monkeypatch.setattr(posts, "PUBLICADOS", tmp_path / "publicados.jsonl")
    monkeypatch.setenv("POST_HORARIOS", "02:00,07:00,12:00,18:00")
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_KEY", raising=False)
    monkeypatch.delenv("CORTES_URL", raising=False)
    memoria = {}
    monkeypatch.setattr(questao, "_memoria", lambda: dict(memoria))
    monkeypatch.setattr(questao, "_guardar_memoria", lambda dados: memoria.update(dados))
    monkeypatch.setattr(questao, "_subir", lambda dados, *a: "https://x.test/card.png")
    guardado = {"itens": []}
    monkeypatch.setattr(cinema, "_ler", lambda *a: dict(guardado))
    monkeypatch.setattr(cinema, "_gravar", lambda dados, *a: guardado.update(dados))
    monkeypatch.setattr(cortes, "_ler", lambda: list(guardado["itens"]))
    monkeypatch.setattr(cortes, "_gravar", lambda itens: guardado.update(itens=itens))
    return guardado


def test_catalogo_so_tem_dominio_publico():
    for filme in cinema.FILMES:
        assert filme["direito"], filme["id"]
        assert "domínio público" in filme["direito"] or "sem direito reservado" in filme["direito"]


def test_temporada_sai_em_ordem_e_sem_repetir(limpo):
    total = len(cinema.temporada())
    vistos = []
    for _ in range(total):
        passo = cinema.proximo_episodio()
        vistos.append(passo["episodio"])
        cinema.marcar_episodio(passo["episodio"])
    assert vistos == list(range(1, total + 1))


def test_pedido_de_corte_nao_duplica(limpo):
    primeiro = cortes.enfileirar("cinema:abc", "cinema", 45, "Aranhas")
    segundo = cortes.enfileirar("cinema:abc", "cinema", 45, "Aranhas")
    assert primeiro["id"] == segundo["id"]
    assert len(cortes.pendentes()) == 1


def test_corte_pronto_vira_post_do_slot_da_madrugada(limpo):
    pedido = cortes.enfileirar("cinema:abc", "cinema", 45, "Aranhas")
    cortes.concluir(pedido["id"], "https://x.test/corte.mp4", "Episódio 1 do Cinema de Arquivo")

    pronto = asyncio.run(questao.do_dia(serie="cinema"))

    assert pronto["imagem"] == "https://x.test/corte.mp4"
    item = posts.listar()[0]
    assert item["serie"] == "cinema"
    assert item["quando"][11:16] == posts._hora_da_serie("cinema")
    assert cortes.prontos("cinema") == []


def test_episodio_cancelado_do_dia_nao_trava_brasil_cinema(limpo, monkeypatch):
    """19/12: brasil das 07h cancelado na zeragem travava a vaga o dia todo."""
    alvo = questao.quando_da_serie("cinema", hora="15:00")
    cancelado = posts.agendar("https://x.test/velho.mp4", "velho", alvo, serie="cinema")
    posts.cancelar(cancelado["id"])
    memoria = {f"ultimo_dia:cinema:15:00": alvo[:10]}
    monkeypatch.setattr(questao, "_memoria", lambda: dict(memoria))
    monkeypatch.setattr(questao, "_guardar_memoria", lambda dados: memoria.update(dados))
    pedido = cortes.enfileirar("cinema:abc", "cinema", 45, "Aranhas")
    cortes.concluir(pedido["id"], "https://x.test/corte.mp4", "Episódio 1 do Cinema de Arquivo")

    pronto = asyncio.run(questao.do_dia(serie="cinema", quando=alvo, hora="15:00"))

    assert pronto and pronto["imagem"] == "https://x.test/corte.mp4"
    assert [i["status"] for i in posts.listar() if i["serie"] == "cinema"].count("fila") == 1


def test_sem_corte_pronto_vai_o_card_e_o_pedido_fica_na_fila(limpo):
    pronto = asyncio.run(questao.do_dia(serie="cinema"))

    assert pronto["corte"]
    assert posts.listar()[0]["quando"][11:16] == posts._hora_da_serie("cinema")
    assert len(cortes.pendentes()) == 1
    assert "Comenta a palavra ARQUIVO" in posts.listar()[0]["legenda"]


def test_cinema_preenche_dias_diferentes_sem_repetir(limpo, monkeypatch):
    """A esteira enche a grade: cada chamada pega o próximo dia livre da série."""
    contador = {"n": 0}

    def subir(dados, *a):
        contador["n"] += 1
        return f"https://x.test/card-{contador['n']}.png"

    monkeypatch.setattr(questao, "_subir", subir)
    asyncio.run(questao.do_dia(serie="cinema"))
    asyncio.run(questao.do_dia(serie="cinema"))
    fila = posts.listar()
    assert len(fila) == 2
    assert len({str(item.get("quando"))[:10] for item in fila}) == 2


def test_card_do_cinema_segue_a_numeracao_da_temporada(limpo):
    asyncio.run(questao.do_dia(serie="cinema"))
    legenda = posts.listar()[0]["legenda"]
    assert "Episódio 1" in legenda and "Aranhas" in legenda

    cinema.marcar_episodio(1)
    segundo = cinema.proximo_episodio()
    assert segundo["episodio"] == 2
    assert segundo["filme"]["titulo"] == "Orquídeas"
    assert "No episódio passado" in cinema.legenda(segundo["filme"], 2, "cta", segundo["fio"])


def test_nao_sai_dois_posts_de_cinema_no_mesmo_dia(limpo, monkeypatch):
    quando = "2026-12-20T02:00:00-03:00"
    monkeypatch.setattr(questao, "quando_da_serie", lambda *a, **k: quando)
    posts.agendar("https://x.test/ja.mp4", "episódio de hoje", quando, serie="cinema")
    assert asyncio.run(questao.do_dia(serie="cinema")) is None
    assert len(posts.listar()) == 1


def test_cancelado_nao_empurra_episodio_novo_pro_dia_seguinte(limpo, monkeypatch):
    """19/12: brasil 07h cancelado fazia o agendamento pular o dia inteiro."""
    quando = "2026-12-19T07:00:00-03:00"
    monkeypatch.setattr(questao, "quando_da_serie", lambda *a, **k: quando)
    posts.agendar("https://x.test/velho.mp4", "episódio cancelado", quando, serie="brasil")
    posts.cancelar(posts.listar()[0]["id"])

    async def video_falso(*a, **k):
        return "https://x.test/novo.mp4"

    monkeypatch.setattr(questao, "_video_no_motor", video_falso)
    pronto = asyncio.run(questao.do_dia(serie="brasil", quando=quando, hora="07:00"))

    assert pronto is not None
    vivos = [i for i in posts.listar() if i.get("status") == "fila"]
    assert len(vivos) == 1
    assert vivos[0]["quando"] == quando


def test_fila_do_corte_guarda_o_episodio(limpo):
    pedido = cortes.enfileirar("cinema:x", "cinema", 45, "Orquídeas", episodio=2)
    assert pedido["episodio"] == 2


def test_corte_pronto_troca_o_card_no_mesmo_horario(limpo):
    quando = f"2026-12-21T{posts._hora_da_serie('cinema')}:00-03:00"
    card = posts.agendar(
        "https://x.test/card-orquideas.png",
        cinema.legenda(cinema.FILMES[1], 2, "cta", cinema.fio("cinema", 2)),
        quando,
        serie="cinema",
    )
    pedido = cortes.enfileirar("cinema:modulo-19-orchidas-1937-ince", "cinema", 45, "Orquídeas", episodio=2)
    cortes.concluir(pedido["id"], "https://x.test/corte-orquideas.mp4", "legenda do corte")

    resultado = asyncio.run(questao.do_dia(serie="cinema"))

    assert resultado["imagem"] == "https://x.test/corte-orquideas.mp4"
    assert len(posts.listar()) == 1
    assert posts.por_id(card["id"])["imagem"] == "https://x.test/corte-orquideas.mp4"
    assert posts.por_id(card["id"])["quando"] == quando
    assert cortes.prontos("cinema") == []


def test_defeito_temporada_esgotada_brasil_cinema_mortos_abre_temporada_nova(limpo, capsys):
    """19/12: episodios 1-13 feitos de catalogo 13 -> None calado, 07h/15h mortos."""
    for serie in ("cinema", "brasil"):
        limpo.clear(); limpo.update({"episodios": list(range(1, 14)), "itens": []})
        passo = cinema.proximo_episodio(serie)
        assert passo is not None, serie
        assert passo["episodio"] == 14 and passo["temporada"] == 2
        assert "Temporada 2" in passo["fio"]
        cinema.marcar_episodio(passo["episodio"], serie)
        assert limpo["episodios"] == [1]  # relativo a temporada nova
        seguinte = cinema.proximo_episodio(serie)
        assert seguinte["episodio"] == 15
    assert "temporada 1 esgotada" in capsys.readouterr().out


def test_defeito_do_dia_cinema_esgotado_produz_em_vez_de_none_calado(limpo, monkeypatch):
    limpo.clear(); limpo.update({"episodios": list(range(1, 14)), "itens": []})
    pronto = asyncio.run(questao.do_dia(serie="brasil", quando="2026-12-20T07:00:00-03:00", hora="07:00"))
    assert pronto is not None and pronto["imagem"]
    assert "Temporada 2" in posts.listar()[0]["legenda"]


def test_defeito_cinema_manda_historia_do_dossie(limpo, monkeypatch):
    """Só pergunta/fato/dica saía com 22s e o motor reprovava."""
    capturado = {}

    async def video_falso(texto, *a, **k):
        capturado.update(texto)
        return "https://x.test/reel.mp4"

    monkeypatch.setattr(questao, "_video_no_motor", video_falso)
    pronto = asyncio.run(
        questao.do_dia_cinema(serie="cinema", quando="2026-12-20T15:00:00-03:00", hora="15:00")
    )
    assert pronto is not None
    assert len(capturado.get("historia") or []) >= 3
    assert sum(len(frase.split()) for frase in capturado["historia"]) >= 30


def test_vaga_recem_aberta_mantem_a_hora_redonda(limpo, monkeypatch):
    """15:04 não é uma vaga nova: é a vaga das 15h que acabou de abrir.

    A chave do episódio é serie-dia-HHMM; devolver "agora" com segundos
    trocava a chave e a mesma vaga entrava duas vezes na grade.
    """
    from datetime import datetime, timedelta

    agora = posts._agora().replace(hour=15, minute=4, second=52, microsecond=0)
    monkeypatch.setattr(posts, "_agora", lambda: agora)

    quando = questao.quando_da_serie("cinema")
    assert quando[11:16] == "15:00"
    assert quando[:10] == agora.date().isoformat()


def test_vaga_perdida_ha_mais_de_meia_hora_vai_pra_amanha(limpo, monkeypatch):
    from datetime import timedelta

    agora = posts._agora().replace(hour=15, minute=45, second=0, microsecond=0)
    monkeypatch.setattr(posts, "_agora", lambda: agora)

    quando = questao.quando_da_serie("cinema")
    assert quando[:10] == (agora + timedelta(days=1)).date().isoformat()
    assert quando[11:16] == "15:00"
