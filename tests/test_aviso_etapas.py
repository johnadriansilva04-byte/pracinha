"""Cada etapa fala com o dono no Telegram, uma vez por episódio/erro."""
import pytest

from novo import aviso


def _telegram(monkeypatch):
    enviados = []
    monkeypatch.setenv("TELEGRAM_TOKEN", "t")
    monkeypatch.setenv("TELEGRAM_DONO", "1")
    monkeypatch.setattr(aviso, "_FALHAS", {})
    return enviados


def test_video_pronto_avisa_com_serie_tema_e_duracao(monkeypatch):
    enviados = _telegram(monkeypatch)

    recibo, erro = aviso.avisar_produzido(
        {"serie": "guerra", "tema": "A ponte de 1944", "quando": "2026-12-25T18:00",
         "duracao_s": 38.4, "palavras": 104},
        enviar=lambda texto: enviados.append(texto) or "1")

    assert (recibo, erro) == ("1", "")
    texto = enviados[0]
    assert "guerra" in texto
    assert "A ponte de 1944" in texto
    assert "38s" in texto
    assert "104" in texto


def test_falha_avisa_etapa_chave_e_motivo(monkeypatch):
    enviados = _telegram(monkeypatch)

    recibo, erro = aviso.avisar_falha(
        "produzir", "guerra-2026-12-25T18:00",
        RuntimeError("motor recusou: HTTP 500 voz reprovada"),
        enviar=lambda texto: enviados.append(texto) or "7", agora=1000.0)

    assert (recibo, erro) == ("7", "")
    texto = enviados[0]
    assert "produzir" in texto
    assert "guerra-2026-12-25T18:00" in texto
    assert "voz reprovada" in texto


def test_mesma_falha_nao_avisa_de_novo_na_janela(monkeypatch):
    enviados = _telegram(monkeypatch)
    enviar = lambda texto: enviados.append(texto) or "1"

    aviso.avisar_falha("produzir", "k", "deu ruim", enviar=enviar, agora=1000.0)
    recibo, erro = aviso.avisar_falha("produzir", "k", "deu ruim",
                                      enviar=enviar, agora=1060.0)

    assert (recibo, erro) == ("", "")
    assert len(enviados) == 1


def test_falha_volta_a_avisar_depois_da_janela(monkeypatch):
    enviados = _telegram(monkeypatch)
    enviar = lambda texto: enviados.append(texto) or "1"

    aviso.avisar_falha("produzir", "k", "deu ruim", enviar=enviar, agora=1000.0)
    aviso.avisar_falha("produzir", "k", "deu ruim", enviar=enviar,
                       agora=1000.0 + aviso._JANELA_S + 1)

    assert len(enviados) == 2


def test_falha_diferente_avisa_na_hora(monkeypatch):
    enviados = _telegram(monkeypatch)
    enviar = lambda texto: enviados.append(texto) or "1"

    aviso.avisar_falha("produzir", "k", "sem roteiro", enviar=enviar, agora=1000.0)
    aviso.avisar_falha("produzir", "k", "voz reprovada", enviar=enviar, agora=1001.0)

    assert len(enviados) == 2


def test_falha_sem_telegram_devolve_erro_sem_explodir(monkeypatch):
    monkeypatch.delenv("TELEGRAM_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_DONO", raising=False)

    recibo, erro = aviso.avisar_falha("produzir", "k", "x", agora=1.0)

    assert recibo == ""
    assert "TELEGRAM_TOKEN" in erro


def test_telegram_fora_do_ar_nao_marca_como_avisado(monkeypatch):
    _telegram(monkeypatch)

    def explode(_texto):
        raise OSError("sem rede")

    _, erro = aviso.avisar_falha("produzir", "k", "x", enviar=explode, agora=1000.0)
    assert "sem rede" in erro

    enviados = []
    recibo, _ = aviso.avisar_falha("produzir", "k", "x",
                                   enviar=lambda t: enviados.append(t) or "1",
                                   agora=1001.0)
    assert recibo == "1", "depois de falhar, precisa tentar de novo"


def test_conexao_caida_e_transitorio_zero_envios(monkeypatch):
    enviados = _telegram(monkeypatch)
    for motivo in (
            "Remote end closed connection without response",
            "Connection reset by peer", "Connection aborted.",
            "[Errno 111] Connection refused", "Broken pipe"):
        recibo, erro = aviso.avisar_falha(
            "produzir", "comercial-2026-12-27-0900", motivo,
            enviar=lambda texto: enviados.append(texto) or "1",
            agora=1000.0)
        assert (recibo, erro) == ("", "")
        assert aviso.eh_transitorio(motivo)
    assert enviados == []
