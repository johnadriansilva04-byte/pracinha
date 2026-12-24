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


# ---------- console: XSS, sessão por cookie e teto de escrita ----------

def test_console_escapa_o_que_o_atacante_manda():
    """User-Agent e cidade são do atacante: entram no log escapados."""
    from novo import sentinela

    pagina = sentinela.PAGINA_OBSERVADOR
    assert "function esc(" in pagina
    for campo in ("esc(e.pais)", "esc(e.cidade)", "esc(e.isp)",
                  "esc(e.navegador)", "esc(e.tz)", "esc(e.ip"):
        assert campo in pagina, campo
    assert "det.push(e.cidade)" not in pagina
    assert "+e.quando+" not in pagina


def test_console_nao_leva_a_senha_na_url():
    from novo import sentinela

    assert "chave=" not in sentinela.PAGINA_OBSERVADOR
    assert 'fetch("/auth/console/dados"' in sentinela.PAGINA_OBSERVADOR


def test_sessao_do_console_e_hash_e_nao_a_senha(monkeypatch):
    from novo import sentinela

    monkeypatch.setenv("SENTINELA_CHAVE", "segredo-do-dono")
    token = sentinela.sessao("segredo-do-dono")
    assert token and token != "segredo-do-dono"
    assert sentinela.sessao_ok(token)
    assert not sentinela.sessao_ok("segredo-do-dono")
    assert not sentinela.sessao_ok("")
    assert sentinela.sessao("senha-errada") == ""


def test_sessao_aceita_a_senha_do_painel(monkeypatch):
    from novo import sentinela

    monkeypatch.delenv("SENTINELA_CHAVE", raising=False)
    monkeypatch.setenv("PAINEL_SENHA", "senha-do-painel")
    assert sentinela.sessao_ok(sentinela.sessao("senha-do-painel"))


def test_isca_escreve_no_maximo_uma_vez_por_minuto(monkeypatch):
    from novo import servidor

    monkeypatch.setattr(servidor, "_BEAT_ULTIMO", {})
    assert servidor._beat_liberado("203.0.113.9", "visita")
    assert not servidor._beat_liberado("203.0.113.9", "visita")
    # login é outro tipo: a página manda visita e login quase juntos
    assert servidor._beat_liberado("203.0.113.9", "login")


def test_teto_de_ips_nao_cresce_para_sempre(monkeypatch):
    from novo import servidor

    monkeypatch.setattr(servidor, "_BEAT_ULTIMO", {})
    for i in range(servidor.INTERVALO_BEAT * 0 + 2100):
        servidor._BEAT_ULTIMO[f"ip-{i}|visita"] = 0.0
        servidor._BEAT_ULTIMO[f"x{i}"] = 0.0
        servidor._beat_liberado(f"novo-{i}", "visita")
    assert len(servidor._BEAT_ULTIMO) <= 2001


def test_gravacao_de_eventos_nao_perde_linha(monkeypatch):
    """Dois eventos ao mesmo tempo não podem se sobrescrever."""
    from novo import sentinela

    guardado = {"lista": []}
    monkeypatch.setattr(sentinela.cofre, "ler",
                        lambda *a, **k: list(guardado["lista"]))
    monkeypatch.setattr(sentinela.cofre, "gravar",
                        lambda c, o, dados, **k: guardado.update(lista=dados))
    monkeypatch.setattr(sentinela, "_podar", lambda evs: evs)

    sentinela.registrar_evento({"ip": "1.1.1.1"})
    sentinela.registrar_evento({"ip": "2.2.2.2"})

    assert [e["ip"] for e in guardado["lista"]] == ["1.1.1.1", "2.2.2.2"]


def test_console_nao_inventa_telemetria():
    """CPU/MEM sorteados no navegador pareciam medição real do PC."""
    from novo import sentinela

    pagina = sentinela.PAGINA_OBSERVADOR
    assert "CPU " not in pagina
    assert "UPLINK " not in pagina


def test_console_tem_pausa_para_ler():
    from novo import sentinela

    assert 'id="pausar"' in sentinela.PAGINA_OBSERVADOR


def test_console_respeita_movimento_reduzido():
    from novo import sentinela

    assert "prefers-reduced-motion" in sentinela.PAGINA_OBSERVADOR


def test_console_nao_rola_a_pagina_inteira_sozinha():
    from novo import sentinela

    assert "window.scrollTo(0,document.body.scrollHeight)" not in \
        sentinela.PAGINA_OBSERVADOR


def test_console_mostra_o_pulso_e_nao_so_o_cofre():
    """Eventos do cofre podem faltar; o que aconteceu agora está na RAM."""
    from novo import sentinela

    assert "d.vivo" in sentinela.PAGINA_OBSERVADOR


def test_console_explica_quando_esta_vazio_ou_sem_sessao():
    from novo import sentinela

    pagina = sentinela.PAGINA_OBSERVADOR
    assert 'id="aviso"' in pagina
    assert "NADA REGISTRADO" in pagina
    assert "403" in pagina


def test_console_ocupa_a_tela_do_celular():
    """Zona rola por dentro: no celular a página não pode rolar duas vezes."""
    from novo import sentinela

    pagina = sentinela.PAGINA_OBSERVADOR
    assert "flex-direction:column" in pagina
    assert "min-height:0" in pagina


def _js_da_pagina(html: str) -> str:
    import re

    blocos = re.findall(r"<script>(.*?)</script>", html, re.S)
    return "\n".join(blocos)


def test_javascript_do_console_tem_sintaxe_valida():
    """Um `}` faltando na chuva matou o script inteiro: console em branco.

    Sintoma real: painel normal, console sem nenhuma linha, sem aviso e
    sem erro — porque o navegador descarta o <script> que não compila.
    """
    import os
    import shutil
    import subprocess
    import tempfile

    node = shutil.which("node")
    if not node:
        pytest.skip("node não instalado nesta máquina")
    from novo import painel, sentinela

    for html in (sentinela.PAGINA_OBSERVADOR, sentinela.PAGINA_LOGIN,
                 painel.pagina({}, [], [], [])):
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False,
                                         encoding="utf-8") as arquivo:
            arquivo.write(_js_da_pagina(html))
            caminho = arquivo.name
        try:
            r = subprocess.run([node, "--check", caminho],
                               capture_output=True, text=True, timeout=60)
        finally:
            os.unlink(caminho)
        assert r.returncode == 0, r.stderr


def test_bloqueio_vale_por_padrao(monkeypatch):
    """Clique do dono é soberano: invasor roda como python, não dá pra
    recusar por nome sem abrir buraco."""
    from novo import sentinela

    monkeypatch.delenv("SENTINELA_CONFIAVEIS", raising=False)
    assert not sentinela._confiavel("devin")
    assert not sentinela._confiavel("C:\\Python\\python.exe")
    assert not sentinela._confiavel("")


def test_lista_de_confiaveis_e_opcional(monkeypatch):
    from novo import sentinela

    monkeypatch.setenv("SENTINELA_CONFIAVEIS", "devin, python")
    assert sentinela._confiavel("devin")
    assert sentinela._confiavel("C:\\Python\\python.exe")
    assert not sentinela._confiavel("intruso")


@pytest.fixture
def cofre_memoria(monkeypatch):
    """Sem nuvem, cofre.gravar não guarda nada; aqui guarda em memória."""
    from novo import sentinela

    guardado = {}

    def gravar(_cofre, objeto, valor):
        guardado[objeto] = valor

    def ler(_cofre, objeto, tipo, padrao=None):
        return guardado.get(objeto, padrao if padrao is not None else tipo())

    monkeypatch.setattr(sentinela.cofre, "gravar", gravar)
    monkeypatch.setattr(sentinela.cofre, "ler", ler)
    return guardado


def test_pedido_de_bloqueio_da_casa_nao_vira_comando(monkeypatch,
                                                     cofre_memoria):
    from novo import sentinela

    monkeypatch.setenv("SENTINELA_CHAVE", "k")
    monkeypatch.setenv("SENTINELA_CONFIAVEIS", "devin")
    resposta = sentinela.pedir("bloquear", {"proc": "devin.exe",
                                            "arquivo": "dados/x.json"})
    assert resposta["ok"] is False
    assert "confiança" in resposta["erro"]
    assert sentinela.comando_pendente("k") == {}


def test_bloqueio_de_desconhecido_leva_o_alvo(monkeypatch,
                                              cofre_memoria):
    """Sem o alvo, o PC mata o que estiver flagrado na hora da busca."""
    from novo import sentinela

    monkeypatch.setenv("SENTINELA_CHAVE", "k")
    assert sentinela.pedir("bloquear", {"proc": "mimikatz.exe",
                                        "arquivo": "a.txt"})["ok"] is True
    pendente = sentinela.comando_pendente("k")
    assert pendente["acao"] == "bloquear"
    assert pendente["alvo"]["proc"] == "mimikatz.exe"
    assert sentinela.comando_pendente("k") == {}


def test_trancar_continua_sem_alvo(monkeypatch, cofre_memoria):
    from novo import sentinela

    monkeypatch.setenv("SENTINELA_CHAVE", "k")
    assert sentinela.pedir("trancar")["ok"] is True
    assert sentinela.comando_pendente("k")["acao"] == "trancar"


def test_modo_teste_nao_mexe_no_firewall(monkeypatch, cofre_memoria):
    """Simulação do dono não pode fechar a rede de verdade."""
    from novo import sentinela

    monkeypatch.setenv("SENTINELA_CHAVE", "k")
    monkeypatch.setenv("SENTINELA_SIMULACAO", "1")
    resposta = sentinela.pedir("bloquear", {"proc": "intruso.exe"})
    assert resposta["ok"] is True
    assert resposta["simulacao"] is True
    assert sentinela.comando_pendente("k")["simulacao"] is True


def test_alvo_simulado_marca_o_comando(monkeypatch, cofre_memoria):
    from novo import sentinela

    monkeypatch.setenv("SENTINELA_CHAVE", "k")
    monkeypatch.delenv("SENTINELA_SIMULACAO", raising=False)
    resposta = sentinela.pedir("bloquear", {"proc": "intruso.exe",
                                            "simulacao": True})
    assert resposta["simulacao"] is True
    assert sentinela.comando_pendente("k")["simulacao"] is True


def test_bloqueio_de_verdade_nao_e_simulacao(monkeypatch, cofre_memoria):
    from novo import sentinela

    monkeypatch.setenv("SENTINELA_CHAVE", "k")
    monkeypatch.delenv("SENTINELA_SIMULACAO", raising=False)
    resposta = sentinela.pedir("bloquear", {"proc": "intruso.exe"})
    assert resposta["simulacao"] is False
    assert sentinela.comando_pendente("k")["simulacao"] is False
