"""Reel de teste pelo caminho normal, nunca manual/normal fingido."""
import json
import types

import pytest

from novo import fila as fila_mod
from novo import manual, programados, publicador, trial


class Cfg:
    ig_id = "ig1"
    ig_token = "token"
    graph_url = "https://graph.example/v27.0"
    fb_page_id = "pagina1"
    page_token = "token-pagina"
    dry_run = False
    posts_bucket = "docs"
    posts_objeto = "fila.json"
    publicados_objeto = "publicados.json"
    data_dir = None
    cofre_ligado = False
    supabase_url = ""
    supabase_key = ""


class Registro:
    def __init__(self):
        self.linhas = []

    def gravar(self, *args):
        self.linhas.append(args)


class FilaFake:
    def __init__(self):
        self.atualizacoes = []

    def atualizar(self, item_id, **campos):
        self.atualizacoes.append((item_id, campos))
        return {"id": item_id, **campos}

    def publicados(self):
        return []

    def banidos(self):
        return []


def _pub(monkeypatch, shared=False):
    fila = FilaFake()
    pub = publicador.Publicador(Cfg(), fila, Registro())
    chamadas = []

    def post(url, dados, cabecalhos=None, teto=180):
        chamadas.append((url, dict(dados)))
        if url.endswith("/media"):
            return 200, {"id": "container1"}
        return 200, {"id": "media1"}

    monkeypatch.setattr(publicador, "_post", post)
    monkeypatch.setattr(pub, "_esperar_container", lambda *a: None)
    monkeypatch.setattr(
        publicador, "_get",
        lambda url, params, teto=30: {
            "id": "media1", "permalink": "https://instagram.example/r/1",
            "is_shared_to_feed": shared})
    return pub, fila, chamadas


def _item(**extra):
    return {"id": "mundo-2027-01-03-1130", "serie": "mundo",
            "quando": "2027-01-03T11:30:00-03:00",
            "imagem": "https://cdn.example/video.mp4",
            "capa": "https://cdn.example/capa.jpg",
            "legenda": "Estamos no mesmo mundo? Comenta MUNDO",
            "trial_reel": True, **extra}


def test_trial_container_sem_share_to_feed_e_com_rotulo_ia(monkeypatch):
    pub, _fila, chamadas = _pub(monkeypatch, shared=False)
    assert pub._instagram(_item()) == "media1"
    container = chamadas[0][1]
    assert container["media_type"] == "REELS"
    assert "share_to_feed" not in container
    assert json.loads(container["trial_params"]) == {
        "graduation_strategy": "SS_PERFORMANCE"}
    assert container["is_ai_generated"] == "true"
    assert container["cover_url"].endswith("capa.jpg")


def test_trial_ignorado_sai_normal_com_flag_sem_republicar(monkeypatch):
    pub, fila, chamadas = _pub(monkeypatch, shared=True)
    avisos = []
    monkeypatch.setattr(publicador.aviso, "avisar_trial_saiu_normal",
                        lambda *a: avisos.append(a) or ("ok", ""))
    # Saiu normal: aceita o recibo com flag honesta, nunca chama
    # de teste e não trava a grade nem republica.
    assert pub._instagram(_item()) == "media1"
    assert fila.atualizacoes[0][1]["recibos"] == {"instagram": "media1"}
    assert fila.atualizacoes[0][1]["trial_status"] == \
        "nao_confirmado_saiu_normal"
    assert len(avisos) == 1


def test_trial_leitura_inconclusiva_retry_mesmo_recibo(monkeypatch):
    pub, fila, chamadas = _pub(monkeypatch, shared=None)
    with pytest.raises(RuntimeError, match="nao confirmado"):
        pub._instagram(_item())
    assert fila.atualizacoes[0][1]["trial_status"] == "nao_confirmado"
    chamadas.clear()
    with pytest.raises(RuntimeError, match="nao confirmado"):
        pub._instagram(_item(recibos={"instagram": "media1"}))
    assert chamadas == []  # nenhum container novo no retry


def test_trial_instagram_e_outros_canais_normais(monkeypatch):
    pub, _fila, _chamadas = _pub(monkeypatch, shared=False)
    monkeypatch.setattr(pub, "canais",
                        lambda: ["instagram", "pagina", "youtube"])
    monkeypatch.setattr(publicador.trava, "conferir", lambda *a: [])
    monkeypatch.setattr(publicador.grade, "pode_publicar", lambda item: True)
    monkeypatch.setattr(publicador.aviso, "avisar_publicado",
                        lambda item: ("ok", ""))
    monkeypatch.setattr(pub, "_pagina", lambda item: "fb1")
    monkeypatch.setattr(pub, "_youtube", lambda item: "yt1")
    item = _item()
    publicados = []
    pub.fila.marcar_publicado = publicados.append
    assert pub.publicar_item(item) is True
    assert publicados[0]["canais_ok"] == ["instagram", "pagina",
                                           "youtube"]
    assert publicados[0]["recibos"] == {"instagram": "media1",
                                         "pagina": "fb1",
                                         "youtube": "yt1"}


def test_normal_continua_share_to_feed(monkeypatch):
    pub, _fila, chamadas = _pub(monkeypatch, shared=True)
    item = _item(trial_reel=False)
    assert pub._instagram(item) == "media1"
    assert chamadas[0][1]["share_to_feed"] == "true"
    assert "trial_params" not in chamadas[0][1]


def test_estrategia_invalida_barra():
    with pytest.raises(ValueError):
        trial.normalizar({"trial_reel": True,
                          "trial_graduation_strategy": "AUTO"})


def test_fila_preserva_marca_trial(tmp_path):
    cfg = Cfg()
    cfg.data_dir = tmp_path
    fila = fila_mod.Fila(cfg, Registro())
    assert fila.enfileirar({
        "chave": "mundo-2099-01-03-1130", "serie": "mundo",
        "quando": "2099-01-03T11:30:00-03:00",
        "video": "https://cdn.example/v.mp4", "legenda": "MUNDO",
        "trial_reel": True,
        "trial_graduation_strategy": "SS_PERFORMANCE",
        "conferencia": {"itens": {"vinheta_mundo": True,
                                  "subtitulo_vinheta_narrado": True,
                                  "brasao_pracinha": True}}}) is True
    item = fila.itens()[0]
    assert item["trial_reel"] is True
    assert item["trial_graduation_strategy"] == "SS_PERFORMANCE"


def test_programado_marca_trial_chega_ao_produtor(monkeypatch):
    recebido = {}

    def produzir(serie, quando, roteiro, cfg=None, chave=None,
                 urgente=False, trial_reel=False,
                 trial_graduation_strategy="MANUAL"):
        recebido.update(trial_reel=trial_reel,
                        estrategia=trial_graduation_strategy)
        return {"video": "https://cdn.example/v.mp4"}

    prog = programados.Programados(
        types.SimpleNamespace(posts_bucket="docs"), Registro(),
        produzir=produzir)
    monkeypatch.setattr(prog, "_ler", lambda: prog._itens)
    monkeypatch.setattr(prog, "_gravar", lambda itens: None)
    prog._itens = []
    roteiro = {
        "tema": "Quem manda no mundo?",
        "roteiro": ("Você sabe o que aconteceu? " + "palavra " * 90 +
                    "Comenta a palavra MUNDO. Estamos no mesmo mundo?"),
        "busca": ["mundo"], "termos": ["mundo"],
        "cenas": [{"visual": "rosto"}], "cta": "MUNDO"}
    item, novo = prog.adicionar(
        "mundo", "2099-01-03T11:30:00-03:00", roteiro,
        trial_reel=True, trial_graduation_strategy="SS_PERFORMANCE")
    assert novo is True and item["trial_reel"] is True
    prog._itens = [item]
    from datetime import datetime
    from novo import grade
    prog.tick(datetime(2099, 1, 3, 10, 0, tzinfo=grade.FUSO))
    assert recebido == {"trial_reel": True, "estrategia": "SS_PERFORMANCE"}


def test_manual_manda_marca_pro_motor_e_fila(monkeypatch, tmp_path):
    cfg = Cfg()
    cfg.data_dir = tmp_path
    cfg.cortes_url = "http://motor.example"
    cfg.cortes_chave = "chave"
    cfg.teto_trabalho = 10
    pedido = {}

    class Resposta:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps({
                "chave": "mundo-2099-01-03-1130", "serie": "mundo",
                "quando": "2099-01-03T11:30:00-03:00",
                "video": "https://cdn.example/v.mp4",
                "conferencia": {"itens": {
                    "vinheta_mundo": True,
                    "subtitulo_vinheta_narrado": True,
                    "brasao_pracinha": True}}}).encode()

    def urlopen(req, timeout=0):
        pedido.update(json.loads(req.data.decode()))
        return Resposta()

    monkeypatch.setattr(manual.urllib.request, "urlopen", urlopen)
    roteiro = {
        "tema": "Quem manda no mundo?",
        "roteiro": ("Você sabe o que aconteceu? " + "palavra " * 90 +
                    "Comenta a palavra MUNDO. Estamos no mesmo mundo?"),
        "busca": ["mundo"], "termos": ["mundo"],
        "cenas": [{"visual": "rosto"}], "cta": "MUNDO"}
    episodio = manual.produzir_pedido(
        "mundo", "2099-01-03T11:30:00-03:00", roteiro, cfg=cfg,
        chave="mundo-2099-01-03-1130", trial_reel=True)
    assert pedido["vaga"]["trial_reel"] is True
    assert episodio["trial_reel"] is True


def test_padrao_todo_reel_instagram_e_trial():
    assert trial.normalizar({}) == (True, "SS_PERFORMANCE")
    assert trial.normalizar({"trial_reel": False})[0] is False
    assert trial.limiar_views() == 1000


def test_programado_legado_sem_campo_trial_nasce_trial(monkeypatch):
    """Roteiro programado antes do trial nao tem trial_reel no
    cofre: o tick nao pode converter ausencia em False (reel
    normal). Ausente chega None ao produtor, que normaliza pra
    trial SS_PERFORMANCE; so false explicito sai normal."""
    recebido = {}

    def produzir(serie, quando, roteiro, cfg=None, chave=None,
                 urgente=False, trial_reel=False,
                 trial_graduation_strategy=None):
        recebido.update(trial_reel=trial_reel,
                        estrategia=trial_graduation_strategy)
        return {"video": "https://cdn.example/v.mp4"}

    prog = programados.Programados(
        types.SimpleNamespace(posts_bucket="docs"), Registro(),
        produzir=produzir)
    monkeypatch.setattr(prog, "_ler", lambda: prog._itens)
    monkeypatch.setattr(prog, "_gravar", lambda itens: None)
    prog._itens = [{
        "id": "mundo-2099-01-03-1130", "serie": "mundo",
        "quando": "2099-01-03T11:30:00-03:00", "status": "pronto",
        "tentativas": 0, "roteiro": {"tema": "legado"}}]
    from datetime import datetime
    from novo import grade
    prog.tick(datetime(2099, 1, 3, 3, 0, tzinfo=grade.FUSO))
    assert recebido["trial_reel"] is None
    assert trial.normalizar(
        {"trial_reel": recebido["trial_reel"]}) == (
            True, "SS_PERFORMANCE")


def test_longo_so_depois_dos_tres_curtos_de_hoje_prontos(monkeypatch):
    from datetime import datetime
    from novo import grade, longo

    fila = types.SimpleNamespace(
        _eps=[], itens=lambda: list(fila._eps),
        publicados=lambda: [])
    prog = programados.Programados(
        types.SimpleNamespace(posts_bucket="docs"), Registro(),
        produzir=lambda *a, **k: {}, fila=fila)
    agora = datetime(2099, 1, 3, 3, 3, tzinfo=grade.FUSO)
    # roteiro pronto sozinho nao conta
    assert prog.curtos_hoje_faltantes(agora) == list(grade.VAGAS_HORAS)
    assert prog.tres_curtos_hoje_prontos(agora) is False
    # episodio barrado/reprovado nao e "pronto e bonito": a vaga
    # esta torta e o longo nao pode roubar o motor dela
    fila._eps = [{
        "id": f"x-2099-01-03-{h.replace(':', '')}",
        "quando": f"2099-01-03T{h}:00-03:00", "status": "barrado"}
        for h in grade.VAGAS_HORAS]
    assert prog.tres_curtos_hoje_prontos(agora) is False
    assert prog.curtos_hoje_faltantes(agora) == list(grade.VAGAS_HORAS)
    # tres episodios vivos nas tres vagas de hoje: gate abre
    fila._eps = [{
        "id": f"x-2099-01-03-{h.replace(':', '')}",
        "quando": f"2099-01-03T{h}:00-03:00", "status": status}
        for h, status in zip(grade.VAGAS_HORAS,
                             ("publicado", "fila", "publicando"))]
    assert prog.curtos_hoje_faltantes(agora) == []
    assert prog.tres_curtos_hoje_prontos(agora) is True
    # episodio vivo de ontem nao libera o longo de hoje
    fila._eps[0]["quando"] = "2099-01-02T06:30:00-03:00"
    assert prog.curtos_hoje_faltantes(agora) == ["06:30"]

    mgr = longo.Longo.__new__(longo.Longo)
    mgr.cfg = types.SimpleNamespace(longo_hora="22:00", longo_ativo=True)
    mgr._vivos = set()
    monkeypatch.setattr(longo.youtube, "autorizado", lambda: True)
    monkeypatch.setattr(mgr, "_resgatar_travadas", lambda agora: None)
    monkeypatch.setattr(mgr, "_reviver_erro_de_codigo", lambda: None)
    monkeypatch.setattr(mgr, "_ler", lambda: [{
        "id": "nise-futuro", "status": "pronto", "tentativas": 0}])
    disparou = []
    monkeypatch.setattr(mgr, "_reservar",
                        lambda agora: {"id": "nise-futuro"})
    monkeypatch.setattr(mgr, "_disparar",
                        lambda item, publicar=False: disparou.append(item["id"]))
    estado = mgr.tick(agora, tres_curtos_hoje_prontos=False)
    assert disparou == []
    assert "tres curtos" in estado["motivo"]
    estado = mgr.tick(agora, tres_curtos_hoje_prontos=True)
    assert disparou == ["nise-futuro"]
    assert estado["disparou"] == "nise-futuro"
