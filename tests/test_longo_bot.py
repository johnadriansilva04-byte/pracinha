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

    primeiro = mgr.disparar_agora()
    segundo = mgr.disparar_agora()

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

    # o relógio respeita o um por dia
    assert mgr.tick(hoje)["motivo"] == "sem roteiro pronto"
    # o dono, não
    assert mgr.disparar_agora()["ok"] is True
    assert itens[0]["status"] == "producao"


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
    assert mgr.tick(antes)["motivo"] == "antes do horário"
    depois = datetime(2026, 12, 25, 22, 1, tzinfo=grade.FUSO)
    estado = mgr.tick(depois)
    assert estado["disparou"] == ""
    assert estado["motivo"] == "sem roteiro pronto"
    assert mgr.resumo()["pausado"] is True
