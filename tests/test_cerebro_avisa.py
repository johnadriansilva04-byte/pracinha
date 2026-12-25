"""Produção avisa o dono: vídeo na fila e etapa quebrada."""
import types

from novo import aviso, cerebro, grade


def _cerebro(monkeypatch, tmp_path):
    c = cerebro.Cerebro.__new__(cerebro.Cerebro)
    c.cfg = types.SimpleNamespace(producao_auto=True, estoque_total=99,
                                  data_dir=str(tmp_path))
    c.registro = types.SimpleNamespace(gravar=lambda *a, **k: None)
    c.programados = types.SimpleNamespace(
        tick=lambda agora: [], ultimo_estado={})
    c.fila = types.SimpleNamespace(
        chaves_vivas=lambda: set(), prontos=lambda: [],
        enfileirar=lambda ep: True)
    monkeypatch.setattr(grade, "vagas",
                        lambda agora, dias=4: [{"serie": "guerra", "nome": "GUERRA",
                                               "quando": "2026-12-25T18:00"}])
    enviados = {"produzido": [], "falha": []}
    monkeypatch.setattr(aviso, "avisar_produzido",
                        lambda ep: enviados["produzido"].append(ep) or ("1", ""))
    monkeypatch.setattr(aviso, "avisar_falha",
                        lambda etapa, chave, motivo: enviados["falha"].append(
                            (etapa, chave, str(motivo))) or ("1", ""))
    return c, enviados


def test_video_produzido_avisa_na_hora(monkeypatch, tmp_path):
    c, enviados = _cerebro(monkeypatch, tmp_path)
    episodio = {"chave": "guerra-2026-12-25T18:00", "serie": "guerra",
                "duracao_s": 38.0}
    monkeypatch.setattr(c, "produzir", lambda vaga, chave: dict(episodio, chave=chave))

    saida = c.acordar(quantidade=1)

    assert len(saida) == 1
    assert enviados["produzido"][0]["serie"] == "guerra"
    assert enviados["falha"] == []


def test_etapa_quebrada_avisa_com_motivo(monkeypatch, tmp_path):
    c, enviados = _cerebro(monkeypatch, tmp_path)

    def morre(_vaga, _chave):
        raise RuntimeError("motor recusou: HTTP 500 voz reprovada")

    monkeypatch.setattr(c, "produzir", morre)

    assert c.acordar(quantidade=1) == []
    etapa, chave, motivo = enviados["falha"][0]
    assert etapa == "produzir"
    assert chave == grade.chave_episodio("guerra", "2026-12-25T18:00")
    assert "voz reprovada" in motivo


def test_fila_recusando_episodio_avisa(monkeypatch, tmp_path):
    c, enviados = _cerebro(monkeypatch, tmp_path)
    c.fila.enfileirar = lambda ep: False
    monkeypatch.setattr(c, "produzir",
                        lambda vaga, chave: {"chave": chave, "serie": "guerra"})

    assert c.acordar(quantidade=1) == []
    assert enviados["falha"][0][0] == "fila"


def test_telegram_fora_do_ar_nao_trava_a_producao(monkeypatch, tmp_path):
    c, _ = _cerebro(monkeypatch, tmp_path)

    def explode(*a):
        raise OSError("sem rede")

    monkeypatch.setattr(aviso, "avisar_produzido", explode)
    monkeypatch.setattr(c, "produzir",
                        lambda vaga, chave: {"chave": chave, "serie": "guerra"})

    assert len(c.acordar(quantidade=1)) == 1
