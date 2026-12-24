"""Sentinela nova: presença no Telegram e emergência com vídeos."""
from datetime import datetime, timedelta

import pytest

import cofre
import novo.emergencia as emergencia
import novo.presenca as presenca


@pytest.fixture
def cofre_falso(monkeypatch):
    """Cofre em memória: ler/gravar sem Supabase de verdade."""
    store = {}

    def ler(bucket, objeto, tipo=dict, padrao=None, timeout=15):
        if (bucket, objeto) in store:
            return store[(bucket, objeto)]
        return padrao if padrao is not None else tipo()

    def gravar(bucket, objeto, dados, timeout=15):
        store[(bucket, objeto)] = dados
        return True

    monkeypatch.setattr(cofre, "ler", ler)
    monkeypatch.setattr(cofre, "gravar", gravar)
    return store


@pytest.fixture
def telegram_falso(monkeypatch):
    """Bot API de mentira: guarda o que sairia pro Telegram."""
    enviados = []

    def api(metodo, dados):
        enviados.append((metodo, dados))
        if metodo == "sendMessage":
            return {"ok": True, "result": {"message_id": 77}}
        return {"ok": True, "result": {}}

    monkeypatch.setattr(presenca, "_api", api)
    monkeypatch.setattr(presenca, "_enviar",
                        lambda texto, com_botoes=True, chat=None:
                        api("sendMessage",
                            {"chat_id": chat or "123", "text": texto}))
    monkeypatch.setenv("TELEGRAM_TOKEN", "fake")
    monkeypatch.setenv("PRESENCA_CHAT", "123")
    monkeypatch.setenv("TELEGRAM_DONO", "456")
    return enviados


def _horas_a_frente(h):
    return datetime.now(presenca.FUSO) + timedelta(hours=h)


def test_primeira_verificacao_sai_ja(cofre_falso, telegram_falso):
    resumo = presenca.tick()
    assert resumo["acao"] == "verificacao"
    est = presenca.estado()
    assert est["estado"] == presenca.PENDENTE
    assert est["ciclo"]["envios"] == 1
    # segunda volta no mesmo ciclo: não repete
    assert presenca.tick()["acao"] == ""


def test_prazo_estoura_lembrete_e_depois_ausencia(
        cofre_falso, telegram_falso):
    presenca.tick()
    assert presenca.tick(_horas_a_frente(25))["acao"] == "lembrete"
    assert presenca.estado()["ciclo"]["envios"] == 2
    assert presenca.tick(_horas_a_frente(50))["acao"] == "ausente"
    est = presenca.estado()
    assert est["estado"] == presenca.AUSENTE
    assert presenca.ativa() is True
    # a sentinela enxerga a ausência
    assert emergencia.ativo() is True


def test_botao_sim_volta_presente(cofre_falso, telegram_falso):
    presenca.tick()
    resp = presenca.responder({
        "id": "cb1", "data": "pres:sim",
        "message": {"chat": {"id": "123"}, "message_id": 77}})
    assert resp["ok"] is True
    assert presenca.estado()["estado"] == presenca.PRESENTE
    assert presenca.estado()["ultima_confirmacao"]


def test_botao_nao_pede_atencao_e_guarda_detalhe(
        cofre_falso, telegram_falso):
    presenca.tick()
    presenca.responder({
        "id": "cb2", "data": "pres:nao",
        "message": {"chat": {"id": "123"}, "message_id": 77}})
    est = presenca.estado()
    assert est["estado"] == presenca.ATENCAO
    assert est["ciclo"]["aguardando_detalhe"] is True
    assert presenca.mensagem_texto(
        {"chat": {"id": "123"}, "text": "tô bem, só viajando"})["ok"]
    historico = presenca.estado()["historico"]
    assert any(h["tipo"] == "detalhe" for h in historico)


def test_chat_errado_nao_responde(cofre_falso, telegram_falso):
    presenca.tick()
    resp = presenca.responder({
        "id": "cb3", "data": "pres:sim",
        "message": {"chat": {"id": "999"}, "message_id": 77}})
    assert resp["ok"] is False
    assert presenca.estado()["estado"] == presenca.PENDENTE


class _FilaFalsa:
    def __init__(self, itens=None, publicados=None):
        self._itens = itens or []
        self._publicados = publicados or []
        self.enfileirados = []

    def itens(self):
        return list(self._itens)

    def publicados(self):
        return list(self._publicados)

    def enfileirar(self, episodio):
        self.enfileirados.append(episodio)
        return True


def test_emergencia_enfileira_video_do_supabase(
        cofre_falso, telegram_falso, monkeypatch):
    monkeypatch.setattr(emergencia, "_listar_videos", lambda: [{
        "nome": "aviso-01.mp4",
        "url": "https://x.test/posts/emergencia/aviso-01.mp4"}])
    monkeypatch.setattr(presenca, "ativa", lambda: True)
    fila = _FilaFalsa()
    resumo = emergencia.tick(None, fila, None)
    assert resumo["acao"] == "enfileirou"
    ep = fila.enfileirados[0]
    assert ep["serie"] == "emergencia"
    assert ep["video"].endswith("aviso-01.mp4")
    assert "quando" in ep and "PEDIDO" not in ep["legenda"]
    # já tem um na fila: não enfileira outro
    fila2 = _FilaFalsa(itens=[{"id": "emergencia-x", "serie": "emergencia",
                               "status": "fila"}])
    assert emergencia.tick(None, fila2, None)["acao"] == "ja_na_fila"


def test_emergencia_sem_video_nao_publica(
        cofre_falso, telegram_falso, monkeypatch):
    monkeypatch.setattr(emergencia, "_listar_videos", lambda: [])
    monkeypatch.setattr(emergencia, "ativo", lambda: True)
    fila = _FilaFalsa()
    resumo = emergencia.tick(None, fila, None)
    assert resumo["acao"] == "sem_video"
    assert fila.enfileirados == []


def test_video_ja_publicado_pula(cofre_falso, telegram_falso, monkeypatch):
    url = "https://x.test/posts/emergencia/velho.mp4"
    monkeypatch.setattr(emergencia, "_listar_videos", lambda: [
        {"nome": "velho.mp4", "url": url},
        {"nome": "novo.mp4", "url": "https://x.test/n.mp4"}])
    monkeypatch.setattr(emergencia, "ativo", lambda: True)
    fila = _FilaFalsa(publicados=[{"imagem": url}])
    resumo = emergencia.tick(None, fila, None)
    assert fila.enfileirados[0]["video"] == "https://x.test/n.mp4"


import time

import novo.sentinela as sentinela_mod


def test_evento_antigo_expira(cofre_falso):
    velho = {"tipo": "visita", "ip": "1.2.3.4",
             "quando": time.time() - sentinela_mod.RETENCAO_SEG - 60}
    cofre.gravar(sentinela_mod.COFRE_EV, sentinela_mod.OBJ_EV, [velho])
    sentinela_mod.registrar_evento({"tipo": "visita", "ip": "5.6.7.8"})
    evs = sentinela_mod.eventos(10)
    assert all(e.get("ip") != "1.2.3.4" for e in evs)
    assert any(e.get("ip") == "5.6.7.8" for e in evs)


def test_cor_do_evento():
    assert sentinela_mod.cor_do_evento({"ip": "127.0.0.1"}) == "verde"
    assert sentinela_mod.cor_do_evento({"ip": "8.8.8.8", "tipo": "login"}) == "vermelho"
    assert sentinela_mod.cor_do_evento({"ip": "8.8.8.8", "webrtc_vazou": True}) == "vermelho"
    assert sentinela_mod.cor_do_evento({"ip": "8.8.8.8", "repetido": True}) == "amarelo"
    assert sentinela_mod.cor_do_evento({"ip": "8.8.8.8"}) == "azul"


def test_dono_marca_branco(cofre_falso, monkeypatch):
    monkeypatch.setenv("SENTINELA_MEUS_IPS", "189.4.75.57, 2001:db8::1")
    assert sentinela_mod.cor_do_evento({"ip": "189.4.75.57", "dono": True}) == "dono"
