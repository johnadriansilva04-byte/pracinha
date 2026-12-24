"""Curtidas de bom grado: teto do dia, dedupe e disjuntor de quota."""
import novo.curtidas as ct


def _prepara(monkeypatch, estado=None, candidatos=None, curte_ok=True):
    gravado = {}
    monkeypatch.setattr(ct.youtube, "autorizado", lambda: True)
    monkeypatch.setattr(ct.youtube, "canal_id", lambda: "UC_PROPRIO")
    monkeypatch.setattr(ct.youtube, "_get_api",
                        lambda caminho, params: {"items": [
                            {"id": {"videoId": v},
                             "snippet": {"channelId": "UC_OUTRO"}}
                            for v in (candidatos or [])]})
    curtiu = []

    def _curtir(vid):
        curtiu.append(vid)
        if not curte_ok:
            raise RuntimeError("youtube rate HTTP 403: quotaExceeded")

    monkeypatch.setattr(ct.youtube, "curtir", _curtir)
    monkeypatch.setattr(ct.cofre, "ler",
                        lambda *a, **k: dict(estado or {}))
    monkeypatch.setattr(ct.cofre, "gravar",
                        lambda cofre, objeto, dados: gravado.update(
                            dados) or True)
    monkeypatch.setattr(ct.random, "shuffle", lambda x: None)
    return curtiu, gravado


def test_rodada_curte_ate_o_teto_da_rodada(monkeypatch):
    curtiu, gravado = _prepara(
        monkeypatch, candidatos=[f"v{i}" for i in range(10)])
    resumo = ct.rodada(dormir=lambda s: None)
    assert resumo["curtidas"] == ct.POR_RODADA
    assert gravado["total"] == ct.POR_RODADA
    assert len(set(curtiu)) == ct.POR_RODADA


def test_respeita_teto_do_dia(monkeypatch):
    curtiu, _ = _prepara(
        monkeypatch,
        estado={"dia": ct._hoje(), "total": ct.TETO_DIA, "ids": []},
        candidatos=[f"v{i}" for i in range(10)])
    resumo = ct.rodada(dormir=lambda s: None)
    assert resumo["pulou"].startswith("teto")
    assert curtiu == []


def test_nao_repete_video_ja_curtido(monkeypatch):
    curtiu, _ = _prepara(
        monkeypatch,
        estado={"dia": ct._hoje(), "total": 0, "ids": ["v0", "v1"]},
        candidatos=["v0", "v1", "v2", "v3"])
    ct.rodada(dormir=lambda s: None)
    assert "v0" not in curtiu and "v1" not in curtiu


def test_restart_nao_queima_rodada(monkeypatch):
    """Deploy do vigia reinicia o bot toda hora: sem compasso de
    intervalo, cada boot gastava curtidas e buscas."""
    import time as _t
    curtiu, _ = _prepara(
        monkeypatch,
        estado={"dia": ct._hoje(), "total": 0, "ids": [],
                "ultima": _t.time() - 10},
        candidatos=[f"v{i}" for i in range(10)])
    resumo = ct.rodada(dormir=lambda s: None)
    assert "intervalo" in resumo["pulou"]
    assert curtiu == []


def test_quota_estourada_encerra_o_dia(monkeypatch):
    curtiu, gravado = _prepara(
        monkeypatch, candidatos=[f"v{i}" for i in range(10)],
        curte_ok=False)
    resumo = ct.rodada(dormir=lambda s: None)
    assert "quota" in resumo["erro"]
    assert gravado["total"] == ct.TETO_DIA
    assert gravado["dia"] == ct._hoje()
