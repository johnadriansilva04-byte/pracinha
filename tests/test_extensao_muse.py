"""Extensão do Muse: contrato, chave, trava e trabalhos longos."""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest


def _conferencia():
    return {
        "itens": {
            "duracao_35_50": True,
            "resolucao_720x1280": True,
            "audio_presente": True,
            "uma_trilha_audio_mixada": True,
            "sem_silencio_inicial": True,
            "trechos_melhores_aprovados": True,
            "filme_do_tema": True,
            "sem_cartao_texto": True,
            "abertura_filme_movimento": True,
            "musica_audivel_stem": True,
            "audio_lufs_-14_aprox": True,
            "pico_sem_clipping": True,
            "sem_silencio_morto": True,
            "roteiro_aprovado": True,
            "filme_com_licenca": True,
            "capa_do_video": True,
            "audio_estereo_48k": True,
            "filme_movimento_real": True,
            "sem_chiado": True,
            "sem_marca_fonte": True,
            "sem_congelamento": True,
        },
        "aprovado": True,
        "fracao_cartao": 0.0,
        "abertura": {"aprovada": True},
    }


def _episodio(chave="brasil-2026-12-21-0700", com_conferencia=True):
    return {
        "chave": chave,
        "serie": "brasil",
        "nome": "Brasil",
        "quando": "2026-12-21T07:00:00-03:00",
        "tema": "Brasil filmado em 1930",
        "video": "https://x.test/video.mp4",
        "capa": "https://x.test/capa.jpg",
        "duracao_s": 41.0,
        "filme": "filme-1",
        "licenca_filme": "dominio_publico",
        "conferencia": _conferencia() if com_conferencia else {},
        "legenda": "Brasil filmado em 1930\n\ncorpo\n\n#brasil #pracinha",
    }


@pytest.fixture
def ext(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("MUSE_CHAVE", "segredo")
    monkeypatch.setenv("DRY_RUN", "1")
    monkeypatch.setenv("CORTES_URL", "http://127.0.0.1:1")
    from novo.cerebro import Cerebro
    from novo.config import Config
    from novo.extensao import Extensao
    from novo.publicador import Publicador

    cfg = Config()
    cerebro = Cerebro(cfg)
    publicador = Publicador(cfg, cerebro.fila, cerebro.registro)
    return Extensao(cfg, cerebro, publicador, {})


def test_manifesto_publico_sem_chave(ext):
    status, corpo = ext.responder("GET", "/muse/ferramentas", {}, "")
    assert status == 200
    nomes = {f["nome"] for f in corpo["ferramentas"]}
    assert {"pesquisar", "baixar", "cortar", "editar",
            "enfileirar", "publicar", "reprovar"} <= nomes


def test_acao_sem_chave_ou_com_chave_errada_fecha(ext):
    assert ext.responder("GET", "/muse/estado", {}, "")[0] == 403
    assert ext.responder("GET", "/muse/estado", {}, "errada")[0] == 403
    assert ext.responder("GET", "/muse/estado", {}, "segredo")[0] == 200


def test_estado_mostra_que_o_bot_nao_esta_produzindo(ext):
    status, corpo = ext.responder("GET", "/muse/estado", {}, "segredo")

    assert status == 200
    assert corpo["comandantes"]["producao_auto"] is False
    assert corpo["comandantes"]["aviso"] == ""


def test_estado_acusa_dois_comandantes_gastando_token(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("MUSE_CHAVE", "segredo")
    monkeypatch.setenv("DRY_RUN", "1")
    monkeypatch.setenv("CORTES_URL", "http://127.0.0.1:1")
    monkeypatch.setenv("PRODUCAO_AUTO", "1")
    from novo.cerebro import Cerebro
    from novo.config import Config
    from novo.extensao import Extensao
    from novo.publicador import Publicador

    cfg = Config()
    cerebro = Cerebro(cfg)
    ext = Extensao(cfg, cerebro, Publicador(cfg, cerebro.fila, cerebro.registro), {})

    status, corpo = ext.responder("GET", "/muse/estado", {}, "segredo")

    assert status == 200
    assert corpo["comandantes"]["producao_auto"] is True
    assert "token duas vezes" in corpo["comandantes"]["aviso"]


def test_sem_chave_configurada_responde_503(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    for nome in ("MUSE_CHAVE", "CORTES_CHAVE", "PAINEL_SENHA"):
        monkeypatch.setenv(nome, "")
    from novo.cerebro import Cerebro
    from novo.config import Config
    from novo.extensao import Extensao
    from novo.publicador import Publicador

    cfg = Config()
    cerebro = Cerebro(cfg)
    publicador = Publicador(cfg, cerebro.fila, cerebro.registro)
    ext = Extensao(cfg, cerebro, publicador, {})
    assert ext.responder("GET", "/muse/estado", {}, "")[0] == 503


def test_enfileirar_e_publicar_so_com_aprovacao(ext):
    episodio = _episodio()
    status, corpo = ext.responder(
        "POST", "/muse/enfileirar", {"episodio": episodio}, "segredo")
    assert status == 200 and corpo["entrou"] is True
    assert ext.cerebro.fila.prontos()[0]["id"] == episodio["chave"]

    status, corpo = ext.responder(
        "POST", "/muse/publicar", {"id": episodio["chave"]}, "segredo")
    assert status == 422
    assert "aprovação" in corpo["erro"]

    status, corpo = ext.responder(
        "POST", "/muse/publicar",
        {"id": episodio["chave"], "aprovar": True}, "segredo")
    assert status == 200 and corpo["ok"] is True
    assert ext.cerebro.fila.prontos() == []
    assert ext.cerebro.fila.publicados()[0]["id"] == episodio["chave"]


def test_trava_barra_episodio_do_motor_sem_conferencia(ext):
    episodio = _episodio(com_conferencia=False)
    status, corpo = ext.responder(
        "POST", "/muse/enfileirar", {"episodio": episodio}, "segredo")
    assert status == 422
    assert any("sem conferencia" in m for m in corpo["motivos"])


def test_trabalho_longo_devolve_id_e_termina(ext):
    def falso(ferramenta, dados):
        return {"ok": True, "ferramenta": ferramenta, "dados": dados}

    ext._motor = falso
    status, corpo = ext.responder(
        "POST", "/muse/baixar",
        {"candidato": {"identificador": "x", "licenca": "pd"},
         "roteiro": {"tema": "t"}}, "segredo")
    assert status == 202 and corpo["trabalho"]
    for _ in range(100):
        status, trabalho = ext.responder(
            "GET", corpo["consulta"], {}, "segredo")
        if trabalho["estado"] != "rodando":
            break
        time.sleep(0.01)
    assert status == 200
    assert trabalho["estado"] == "pronto"
    assert trabalho["resultado"]["ferramenta"] == "baixar"


def test_pesquisar_proxy_devolve_candidatos(ext):
    ext._motor = lambda ferramenta, dados: {
        "candidatos": [{"identificador": "x", "licenca": "pd"}]
    }
    status, corpo = ext.responder(
        "POST", "/muse/pesquisar", {"roteiro": {"tema": "t"}}, "segredo")
    assert status == 200
    assert corpo["resultado"]["candidatos"][0]["identificador"] == "x"


def test_reprovar_tira_da_fila_e_guarda_motivo(ext):
    episodio = _episodio(chave="brasil-2026-12-21-1000")
    ext.responder("POST", "/muse/enfileirar", {"episodio": episodio}, "segredo")
    status, corpo = ext.responder(
        "POST", "/muse/reprovar",
        {"id": episodio["chave"], "motivos": ["clipe fora do tema"]},
        "segredo")
    assert status == 200 and corpo["vezes"] == 1
    assert ext.cerebro.fila.prontos() == []


def test_publicar_item_que_nao_esta_na_fila(ext):
    status, corpo = ext.responder(
        "POST", "/muse/publicar",
        {"id": "nao-existe", "aprovar": True}, "segredo")
    assert status == 404
    assert corpo["ok"] is False


def _esperar(ext, consulta, teto=5.0):
    limite = time.time() + teto
    while time.time() < limite:
        status, trabalho = ext.responder("GET", consulta, {}, "segredo")
        if trabalho["estado"] != "rodando":
            return trabalho
        time.sleep(0.01)
    raise AssertionError("trabalho não terminou")


def test_fluxo_completo_com_motor_falso(tmp_path, monkeypatch):
    recebidos = []

    class MotorFalso(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            tamanho = int(self.headers.get("Content-Length") or 0)
            dados = json.loads(self.rfile.read(tamanho) or b"{}")
            recebidos.append(
                (self.path.rstrip("/"),
                 self.headers.get("X-Cortes-Chave"), dados))
            rota = self.path.rstrip("/")
            if rota == "/pesquisar":
                corpo = {"candidatos": [{
                    "identificador": "filme-x", "titulo": "Filme X",
                    "licenca": "pd", "pontos": 5,
                }]}
            elif rota == "/baixar":
                corpo = {"identificador": "filme-x", "licenca": "pd",
                         "duracao_s": 100.0}
            elif rota == "/cortar":
                corpo = {"clipes": [{
                    "indice": 1, "url": "https://x.test/c1.mp4",
                    "inicio_s": 10.0, "duracao_s": 4.0,
                    "visual": "acao",
                }]}
            elif rota == "/editar":
                corpo = _episodio()
            else:
                corpo = {"erro": "rota"}
            bruto = json.dumps(corpo).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(bruto)))
            self.end_headers()
            self.wfile.write(bruto)

    servidor = ThreadingHTTPServer(("127.0.0.1", 0), MotorFalso)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        monkeypatch.setenv("DATA_DIR", str(tmp_path))
        monkeypatch.setenv("MUSE_CHAVE", "segredo")
        monkeypatch.setenv("CORTES_CHAVE", "motor")
        monkeypatch.setenv(
            "CORTES_URL", f"http://127.0.0.1:{servidor.server_port}")
        monkeypatch.setenv("DRY_RUN", "1")
        from novo.cerebro import Cerebro
        from novo.config import Config
        from novo.extensao import Extensao
        from novo.publicador import Publicador

        cfg = Config()
        cerebro = Cerebro(cfg)
        publicador = Publicador(cfg, cerebro.fila, cerebro.registro)
        ext = Extensao(cfg, cerebro, publicador, {})

        status, resposta = ext.responder(
            "POST", "/muse/pesquisar",
            {"roteiro": {"tema": "t"}}, "segredo")
        assert status == 200
        assert resposta["resultado"]["candidatos"][0]["identificador"] == "filme-x"

        status, resposta = ext.responder(
            "POST", "/muse/baixar",
            {"candidato": {"identificador": "filme-x", "licenca": "pd"},
             "roteiro": {"tema": "t"}}, "segredo")
        assert status == 202
        assert _esperar(ext, resposta["consulta"])["estado"] == "pronto"

        status, resposta = ext.responder(
            "POST", "/muse/cortar",
            {"identificador": "filme-x", "roteiro": {"tema": "t"}},
            "segredo")
        assert status == 202
        trabalho = _esperar(ext, resposta["consulta"])
        assert trabalho["resultado"]["clipes"][0]["indice"] == 1

        status, resposta = ext.responder(
            "POST", "/muse/editar",
            {"identificador": "filme-x", "roteiro": {"tema": "t"},
             "clipes": [1], "serie": "brasil",
             "quando": "2026-12-21T07:00:00-03:00",
             "chave": "brasil-2026-12-21-0700"}, "segredo")
        assert status == 202
        episodio = _esperar(ext, resposta["consulta"])["resultado"]
        assert episodio["chave"] == "brasil-2026-12-21-0700"

        status, resposta = ext.responder(
            "POST", "/muse/enfileirar", {"episodio": episodio}, "segredo")
        assert status == 200 and resposta["entrou"] is True

        status, resposta = ext.responder(
            "POST", "/muse/publicar",
            {"id": episodio["chave"], "aprovar": True}, "segredo")
        assert status == 200 and resposta["ok"] is True
        assert cerebro.fila.prontos() == []
        assert cerebro.fila.publicados()[0]["id"] == episodio["chave"]
        assert recebidos
        assert all(chave == "motor" for _, chave, _ in recebidos)
    finally:
        servidor.shutdown()



def test_motor_recusando_pedido_volta_422_com_codigo(tmp_path, monkeypatch):
    recusa = {
        "ok": False, "codigo": "CLIPES_CURTOS", "erro": "faltam 18.5s",
        "campo": "clipes", "acao": "escolha mais 18.5s de clipe",
        "detalhes": ["faltam 18.5s"],
    }

    class MotorTeimoso(BaseHTTPRequestHandler):
        def do_POST(self):
            bruto = json.dumps(recusa).encode()
            self.send_response(422)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(bruto)))
            self.end_headers()
            self.wfile.write(bruto)

        def log_message(self, *argumentos):
            pass

    servidor = ThreadingHTTPServer(("127.0.0.1", 0), MotorTeimoso)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        monkeypatch.setenv("DATA_DIR", str(tmp_path))
        monkeypatch.setenv("MUSE_CHAVE", "segredo")
        monkeypatch.setenv("CORTES_CHAVE", "motor")
        monkeypatch.setenv("CORTES_URL", f"http://127.0.0.1:{servidor.server_port}")
        monkeypatch.setenv("DRY_RUN", "1")
        from novo.cerebro import Cerebro
        from novo.config import Config
        from novo.extensao import Extensao
        from novo.publicador import Publicador

        cfg = Config()
        cerebro = Cerebro(cfg)
        publicador = Publicador(cfg, cerebro.fila, cerebro.registro)
        ext = Extensao(cfg, cerebro, publicador, {})

        status, resposta = ext.responder(
            "POST", "/muse/pesquisar", {"roteiro": {"tema": "t"}}, "segredo")
        assert status == 422
        assert resposta["codigo"] == "CLIPES_CURTOS"
        assert resposta["campo"] == "clipes"
        assert resposta["acao"] == "escolha mais 18.5s de clipe"
        assert resposta["ferramenta"] == "pesquisar"

        status, resposta = ext.responder(
            "POST", "/muse/cortar",
            {"identificador": "filme-x", "roteiro": {"tema": "t"}}, "segredo")
        assert status == 202
        trabalho = _esperar(ext, resposta["consulta"])
        assert trabalho["estado"] == "erro"
        assert trabalho["recusa"]["codigo"] == "CLIPES_CURTOS"
        assert trabalho["recusa"]["acao"] == "escolha mais 18.5s de clipe"
    finally:
        servidor.shutdown()
