"""Estoque de roteiros longos: validação e idempotência."""
import json

import novo.longo as nl


class _Cfg:
    posts_bucket = "docs"
    longo_hora = "22:00"
    longo_ativo = True
    cortes_url = "http://motor:8000"
    cortes_chave = ""


class _Reg:
    def gravar(self, *a, **k):
        pass


def _roteiro():
    return {
        "titulo": "A batalha que mudou o mundo",
        "cenas": [
            {"fala": "Era uma vez " * 60, "busca": ["guerra"]},
            {"fala": "No campo " * 60, "busca": ["batalha"]},
            {"fala": "E o fim " * 60, "busca": ["vitoria"]},
        ],
    }


def test_adicionar_valido(monkeypatch):
    gravado = {}
    monkeypatch.setattr(nl.cofre, "ler", lambda *a, **k: [])
    monkeypatch.setattr(nl.cofre, "gravar",
                        lambda c, o, d: gravado.update(d=d) or True)
    mgr = nl.Longo(_Cfg(), _Reg())
    item, novo = mgr.adicionar(_roteiro())
    assert novo and item["status"] == "pronto"
    assert len(item["roteiro"]["cenas"]) == 3


def test_adicionar_sem_fala_recusa():
    mgr = nl.Longo(_Cfg(), _Reg())
    roteiro = _roteiro()
    roteiro["cenas"][1]["fala"] = ""
    try:
        mgr.adicionar(roteiro)
        raise AssertionError("devia recusar cena sem fala")
    except ValueError:
        pass


def test_adicionar_idempotente(monkeypatch):
    itens = []
    monkeypatch.setattr(nl.cofre, "ler", lambda *a, **k: list(itens))
    monkeypatch.setattr(nl.cofre, "gravar",
                        lambda c, o, d: itens.clear() or itens.extend(d) or True)
    mgr = nl.Longo(_Cfg(), _Reg())
    _, novo1 = mgr.adicionar(_roteiro(), "historia-1")
    _, novo2 = mgr.adicionar(_roteiro(), "historia-1")
    assert novo1 and not novo2


def test_dois_disparos_juntos_levam_um_roteiro_so(monkeypatch):
    """Tick do relógio e Muse clicando junto não produzem duas vezes."""
    itens = [{"id": "historia-1", "titulo": "A batalha", "status": "pronto",
              "tentativas": 0, "ultimo_disparo": "", "roteiro": _roteiro()}]
    monkeypatch.setattr(nl.cofre, "ler", lambda *a, **k: [dict(i) for i in itens])
    monkeypatch.setattr(nl.cofre, "gravar",
                        lambda c, o, d: itens.clear() or itens.extend(d) or True)
    monkeypatch.setattr(nl.youtube, "autorizado", lambda: True)
    subiram = []
    class ThreadFalsa:
        def __init__(self, target=None, args=(), daemon=False):
            subiram.append(args[0])

        def start(self):
            pass

    monkeypatch.setattr(nl.threading, "Thread", ThreadFalsa)
    mgr = nl.Longo(_Cfg(), _Reg())

    primeiro = mgr.disparar_agora(tres_curtos_hoje_prontos=True)
    segundo = mgr.disparar_agora(tres_curtos_hoje_prontos=True)

    assert primeiro["ok"] and not segundo["ok"]
    assert len(subiram) == 1
    assert itens[0]["status"] == "producao"


class _Saude:
    def __init__(self, dados):
        self.dados = dados

    def read(self, *a):
        return json.dumps(self.dados).encode()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _em_producao(minutos):
    from datetime import datetime, timedelta, timezone
    disparo = datetime.now(timezone.utc) - timedelta(minutes=minutos)
    return {"id": "historia-1", "titulo": "A batalha", "status": "producao",
            "tentativas": 0, "roteiro": _roteiro(),
            "disparado_em": disparo.isoformat(timespec="seconds")}


def _preparar(monkeypatch, saude):
    itens = [_em_producao(20)]
    monkeypatch.setattr(nl.cofre, "ler",
                        lambda *a, **k: [dict(i) for i in itens])
    monkeypatch.setattr(nl.cofre, "gravar",
                        lambda c, o, d: itens.clear() or itens.extend(d) or True)
    monkeypatch.setattr(nl.urllib.request, "urlopen",
                        lambda url, timeout=None: _Saude(saude))
    return itens


def test_motor_ainda_rendendo_nao_volta_pra_fila(monkeypatch):
    """Deploy matou a thread do bot, mas o motor segue no roteiro: espera."""
    itens = _preparar(monkeypatch, {"ocupado": True,
                                    "ultima_chave": "historia-1"})
    antes = itens[0]["disparado_em"]
    nl.Longo(_Cfg(), _Reg())._resgatar_travadas(nl.datetime.now(nl.grade.FUSO))
    assert itens[0]["status"] == "producao"
    assert itens[0]["disparado_em"] != antes


def test_motor_livre_devolve_a_orfao(monkeypatch):
    itens = _preparar(monkeypatch, {"ocupado": False, "ultima_chave": ""})
    nl.Longo(_Cfg(), _Reg())._resgatar_travadas(nl.datetime.now(nl.grade.FUSO))
    assert itens[0]["status"] == "pronto"
    assert "órfã" in itens[0]["erro"]
    # volta para a fila hoje: o motor devolve o vídeo que já subiu
    assert itens[0]["ultimo_disparo"] == ""


def test_disparo_manual_tenta_de_novo_no_mesmo_dia(monkeypatch):
    """Falhou hoje? O dono clicando quer tentar agora, não amanhã."""
    # 22h30 fixo: o laço só dispara depois do horário, e o teste rodando de
    # madrugada falhava sem haver defeito nenhum
    hoje = nl.datetime.now(nl.grade.FUSO).replace(hour=22, minute=30,
                                                  second=0, microsecond=0)
    itens = [{"id": "historia-1", "titulo": "A batalha", "status": "pronto",
              "tentativas": 1, "roteiro": _roteiro(), "erro": "montagem",
              "ultimo_disparo": hoje.isoformat(timespec="seconds")}]
    monkeypatch.setattr(nl.cofre, "ler",
                        lambda *a, **k: [dict(i) for i in itens])
    monkeypatch.setattr(nl.cofre, "gravar",
                        lambda c, o, d: itens.clear() or itens.extend(d) or True)
    monkeypatch.setattr(nl.youtube, "autorizado", lambda: True)

    class ThreadFalsa:
        def __init__(self, *a, **k):
            pass

        def start(self):
            pass

    monkeypatch.setattr(nl.threading, "Thread", ThreadFalsa)
    mgr = nl.Longo(_Cfg(), _Reg())

    # desenho novo: relógio produz estoque mesmo já tendo disparado
    assert mgr.tick(hoje, tres_curtos_hoje_prontos=True)["disparou"] \
        == "historia-1"
    assert itens[0]["status"] == "producao"


def test_disparo_manual_sem_tres_curtos_nao_produz_longo(monkeypatch):
    """Manual nao fura a regra: sem os tres curtos de hoje prontos
    o motor nem vai pro longo, nem clicando. Estoque ja pronto
    publicar segue liberado (nao e produzir)."""
    itens = [{"id": "historia-1", "titulo": "A batalha",
              "status": "pronto", "tentativas": 0,
              "roteiro": _roteiro()}]
    monkeypatch.setattr(nl.cofre, "ler",
                        lambda *a, **k: [dict(i) for i in itens])
    monkeypatch.setattr(nl.cofre, "gravar",
                        lambda c, o, d: itens.clear() or itens.extend(d)
                        or True)
    monkeypatch.setattr(nl.youtube, "autorizado", lambda: True)
    subiram = []

    class ThreadFalsa:
        def __init__(self, *a, **k):
            subiram.append(a)
        def start(self):
            pass

    monkeypatch.setattr(nl.threading, "Thread", ThreadFalsa)
    mgr = nl.Longo(_Cfg(), _Reg())
    barrado = mgr.disparar_agora()
    assert not barrado["ok"] and "tres curtos" in barrado["erro"]
    assert subiram == [] and itens[0]["status"] == "pronto"
    liberado = mgr.disparar_agora(tres_curtos_hoje_prontos=True)
    assert liberado["ok"] and len(subiram) == 1


def test_adicionar_mesmo_id_substitui_roteiro_nao_publicado(monkeypatch):
    """Roteiro velho reprovado não bloqueia: mesmo id troca o texto."""
    itens = []
    monkeypatch.setattr(nl.cofre, "ler", lambda *a, **k: list(itens))
    monkeypatch.setattr(nl.cofre, "gravar",
                        lambda c, o, d: itens.clear() or itens.extend(d) or True)
    mgr = nl.Longo(_Cfg(), _Reg())
    mgr.adicionar(_roteiro(), "historia-1")
    itens[0].update(tentativas=4, erro="motor caiu")
    novo_roteiro = _roteiro()
    novo_roteiro["titulo"] = "Titulo novo"
    item, novo = mgr.adicionar(novo_roteiro, "historia-1")
    assert not novo and len(itens) == 1
    assert item["titulo"] == "Titulo novo"
    assert item["tentativas"] == 0 and item["erro"] == ""
    assert item["status"] == "pronto"


def test_adicionar_nao_mexe_em_publicado(monkeypatch):
    itens = []
    monkeypatch.setattr(nl.cofre, "ler", lambda *a, **k: list(itens))
    monkeypatch.setattr(nl.cofre, "gravar",
                        lambda c, o, d: itens.clear() or itens.extend(d) or True)
    mgr = nl.Longo(_Cfg(), _Reg())
    mgr.adicionar(_roteiro(), "historia-1")
    itens[0].update(status="publicado", youtube="https://youtu.be/x")
    outro = _roteiro(); outro["titulo"] = "Outro"
    item, _ = mgr.adicionar(outro, "historia-1")
    assert item["status"] == "publicado"
    assert item["titulo"] != "Outro"


def test_tick_antes_das_22h_nao_dispara_e_sem_roteiro_pausa(monkeypatch):
    from datetime import datetime
    import novo.grade as grade
    monkeypatch.setattr(nl.cofre, "ler", lambda *a, **k: [])
    monkeypatch.setattr(nl.youtube, "autorizado", lambda: True)
    mgr = nl.Longo(_Cfg(), _Reg())
    antes = datetime(2026, 12, 25, 21, 59, tzinfo=grade.FUSO)
    # desenho novo: antes das 22h produz estoque; sem roteiro, pausa
    assert mgr.tick(antes, tres_curtos_hoje_prontos=True)["motivo"] \
        == "sem roteiro pronto"
    depois = datetime(2026, 12, 25, 22, 1, tzinfo=grade.FUSO)
    estado = mgr.tick(depois, tres_curtos_hoje_prontos=True)
    assert estado["disparou"] == ""
    assert estado["motivo"] == "sem roteiro pronto"
    assert mgr.resumo()["pausado"] is True


def test_ocupado_retenta_no_mesmo_dia_e_aceito_nao_repete(monkeypatch):
    """409 motor ocupado não marca o dia: relógio retenta sozinho no
    próximo ciclo, no mesmo roteiro, sem torrar a lista. Motor
    aceitou/publicou: não dispara de novo (Lei 1)."""
    from datetime import datetime
    itens = [
        {"id": "historia-1", "titulo": "Um", "status": "pronto",
         "tentativas": 0, "ultimo_disparo": "", "roteiro": _roteiro()},
        {"id": "historia-2", "titulo": "Dois", "status": "pronto",
         "tentativas": 0, "ultimo_disparo": "", "roteiro": _roteiro()},
    ]
    monkeypatch.setattr(nl.cofre, "ler",
                        lambda *a, **k: [dict(i) for i in itens])
    monkeypatch.setattr(
        nl.cofre, "gravar",
        lambda c, o, d: itens.clear() or itens.extend(d) or True)
    monkeypatch.setattr(nl.youtube, "autorizado", lambda: True)
    mgr = nl.Longo(_Cfg(), _Reg())
    chamadas = []

    def motor_ocupado(dados):
        chamadas.append(dados["chave"])
        raise RuntimeError('motor /longo HTTP 409: {"erro": "motor ocupado"}')

    mgr._motor = motor_ocupado
    # thread roda na hora, pra prova ser determinística
    class ThreadNaHora:
        def __init__(self, target=None, args=(), daemon=False):
            self._t, self._a = target, args
        def start(self):
            self._t(*self._a)
    monkeypatch.setattr(nl.threading, "Thread", ThreadNaHora)
    agora = datetime(2026, 12, 25, 22, 1, tzinfo=nl.grade.FUSO)
    mgr.tick(agora, tres_curtos_hoje_prontos=True)
    mgr.tick(agora, tres_curtos_hoje_prontos=True)  # retenta o MESMO
    assert chamadas == ["historia-1", "historia-1"]
    um = [i for i in itens if i["id"] == "historia-1"][0]
    assert um["status"] == "pronto" and not um.get("ultimo_disparo")
    assert um["tentativas"] == 0
    dois = [i for i in itens if i["id"] == "historia-2"][0]
    assert not dois.get("ultimo_disparo")  # lista não torrou

    conferencia = {"itens": {
        "audio_estereo_48k": True, "filme_movimento_real": True,
        "audio_lufs_-14_aprox": True, "sem_chiado": True,
        "sem_marca_fonte": True, "sem_congelamento": True,
        "capa_existe": True, "vinheta_mundo": True,
        "pauta_mesmo_mundo": True}, "aprovado": True}

    def motor_aceita(dados):
        chamadas.append((dados["chave"], dados.get("publicar")))
        if not dados.get("publicar"):
            return {"ok": True, "pronto": True, "duracao_s": 240,
                    "formato_versao": nl.FORMATO_LONGO_VERSAO,
                    "conferencia": conferencia}
        return {"ok": True, "youtube": "https://youtu.be/x",
                "video_id": "x", "duracao_s": 240,
                "formato_versao": nl.FORMATO_LONGO_VERSAO,
                "conferencia": conferencia}
    mgr._motor = motor_aceita
    monkeypatch.setattr(nl.aviso, "avisar_longo_publicado",
                        lambda *a, **k: ("", ""))
    # de manhã produz estoque, sem publicar
    manha = datetime(2026, 12, 25, 9, 0, tzinfo=nl.grade.FUSO)
    mgr.tick(manha, tres_curtos_hoje_prontos=True)
    um = [i for i in itens if i["id"] == "historia-1"][0]
    assert um["status"] == "aguardando" and um["pronto_em"]
    mgr.tick(manha, tres_curtos_hoje_prontos=True)  # estoque espera
    assert chamadas[-1] == ("historia-1", False)
    # às 22h só publica o que já está pronto (publicar nao e
    # produzir: nem precisa do gate dos tres curtos)
    mgr.tick(agora)
    assert chamadas[-1] == ("historia-1", True)
    um = [i for i in itens if i["id"] == "historia-1"][0]
    assert um["status"] == "publicado"
    # depois de publicar, produz o de amanhã em estoque -- so com
    # os tres curtos de hoje prontos
    mgr.tick(agora)
    assert chamadas[-1] == ("historia-1", True)
    mgr.tick(agora, tres_curtos_hoje_prontos=True)
    assert chamadas[-1] == ("historia-2", False)

def test_revive_erro_de_causa_ja_corrigida_no_motor(monkeypatch):
    """Erro cuja causa o motor ja corrigiu volta pra fila sozinho:
    musica_audivel_stem (ganho por faixa) e fontes somaram 0s (cena
    alarga a busca), consertos de 26/12/2026. Erro desconhecido
    continua em erro pra revisao."""
    itens = [
        {"id": "agi", "status": "erro", "tentativas": 5,
         "erro": "motor /longo HTTP 500: conferencia longa reprovou: "
                 "musica_audivel_stem"},
        {"id": "henrietta", "status": "erro", "tentativas": 5,
         "erro": "motor /longo HTTP 500: cena 4/6: fontes somaram "
                 "0s de 39s"},
        {"id": "outro", "status": "erro", "tentativas": 5,
         "erro": "falha desconhecida qualquer"},
    ]
    monkeypatch.setattr(nl.cofre, "ler", lambda *a, **k: [dict(i) for i in itens])
    monkeypatch.setattr(nl.cofre, "gravar",
                        lambda c, o, d: itens.clear() or itens.extend(d) or True)
    mgr = nl.Longo(_Cfg(), _Reg())
    mgr._reviver_erro_de_codigo()
    por_id = {i["id"]: i for i in itens}
    assert por_id["agi"]["status"] == "pronto"
    assert por_id["agi"]["tentativas"] == 0
    assert por_id["henrietta"]["status"] == "pronto"
    assert por_id["henrietta"]["tentativas"] == 0
    assert por_id["outro"]["status"] == "erro"
