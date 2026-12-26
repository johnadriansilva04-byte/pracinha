"""Esteira dos programados: cada desfecho chega no Telegram do dono."""
import types
from datetime import timedelta

from novo import aviso, grade, programados


class Cfg:
    posts_bucket = "pracinha"


def _esteira(monkeypatch, itens, produzir):
    monkeypatch.setattr(programados.cofre, "ler", lambda *a, **k: list(itens))
    guardado = {}
    monkeypatch.setattr(programados.cofre, "gravar",
                        lambda bucket, objeto, dados: guardado.update(itens=list(dados)))
    p = programados.Programados(Cfg(), types.SimpleNamespace(gravar=lambda *a, **k: None),
                                produzir=produzir)
    avisos = {"produzido": [], "falha": []}
    monkeypatch.setattr(aviso, "avisar_produzido",
                        lambda ep: avisos["produzido"].append(ep) or ("1", ""))
    monkeypatch.setattr(aviso, "avisar_falha",
                        lambda etapa, chave, motivo, **kw: avisos["falha"].append(
                            (etapa, chave, str(motivo), kw.get("nota", ""))) or ("1", ""))
    avisos["recuperado"] = []
    monkeypatch.setattr(aviso, "avisar_recuperado",
                        lambda chave, motivo, **kw: avisos["recuperado"].append(
                            (chave, str(motivo))) or ("1", ""))
    monkeypatch.setattr(aviso, "_FALHAS", {})
    return p, avisos, guardado


def _item(**extra):
    base = {"id": "guerra-2026-12-25-1800", "serie": "guerra",
            "quando": "2026-12-25T18:00", "status": "pronto",
            "roteiro": {"tema": "A ponte", "roteiro": "texto" * 30}}
    base.update(extra)
    return base


def test_produziu_nao_manda_mensagem(monkeypatch):
    """Ordem do dono: vídeo pronto na fila não vira mensagem no celular."""
    p, avisos, guardado = _esteira(
        monkeypatch, [_item()],
        produzir=lambda *a, **k: {"video": "v.mp4", "duracao_s": 38})

    assert len(p.tick()) == 1
    assert avisos["produzido"] == []
    assert guardado["itens"][0]["status"] == "produzido"


def test_erro_de_producao_avisa_com_motivo(monkeypatch):
    def morre(*a, **k):
        raise RuntimeError("voz reprovada: 51.2s fora da faixa 30-46s")

    p, avisos, _ = _esteira(monkeypatch, [_item()], produzir=morre)

    p.tick()

    etapa, chave, motivo, nota = avisos["falha"][0]
    assert (etapa, chave) == ("produzir", "guerra-2026-12-25-1800")
    assert "voz reprovada" in motivo
    assert nota == ""


def test_quinta_tentativa_avisa_que_desistiu(monkeypatch):
    def morre(*a, **k):
        raise RuntimeError("motor fora do ar")

    p, avisos, guardado = _esteira(
        monkeypatch, [_item(tentativas=4)], produzir=morre)

    p.tick()

    assert "Desisti" in avisos["falha"][0][3]
    assert guardado["itens"][0]["status"] == "erro"


def test_roteiro_preso_em_producao_volta_pra_fila(monkeypatch):
    """Deploy no meio do render: antes o roteiro ficava preso pra sempre."""
    def entrega(*a, **k):
        return {"video": "v.mp4", "duracao_s": 38}

    # TRAVADO_MIN = 150: render lento no hardware fraco não pode ser roubado
    velho = (programados.datetime.now(grade.FUSO)
             - timedelta(minutes=programados.TRAVADO_MIN + 30)
             ).isoformat(timespec="seconds")
    p, avisos, guardado = _esteira(
        monkeypatch,
        [_item(status="producao", disparado_em=velho, tentativas=1)],
        produzir=entrega)

    saida = p.tick()

    assert len(saida) == 1
    assert avisos["recuperado"] and avisos["recuperado"][0][0] == "guerra-2026-12-25-1800"
    assert guardado["itens"][0]["status"] == "produzido"


def test_producao_recente_nao_e_roubada(monkeypatch):
    def nao_devia(*a, **k):
        raise AssertionError("produção em andamento não pode ser retomada")

    recente = (programados.datetime.now(grade.FUSO)
               - timedelta(minutes=5)).isoformat(timespec="seconds")
    p, avisos, guardado = _esteira(
        monkeypatch, [_item(status="producao", disparado_em=recente)],
        produzir=nao_devia)

    assert p.tick() == []
    assert "itens" not in guardado, "nada pra gravar: produção segue em curso"


def test_chave_do_motor_divergente_avisa(monkeypatch):
    def morre(*a, **k):
        raise RuntimeError("motor recusou: chave do motor divergente (403)")

    p, avisos, guardado = _esteira(monkeypatch, [_item()], produzir=morre)

    assert p.tick() == []
    assert avisos["falha"][0][0] == "motor"
    assert guardado["itens"][0]["status"] == "pronto"
    assert guardado["itens"][0].get("tentativas") in (None, 0)
