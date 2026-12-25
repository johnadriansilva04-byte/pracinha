"""Pracinha novo (bot): grade, chave única, fila sem duplicar."""
import json
import os
import sys
from datetime import datetime

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from novo import grade, roteiros
from novo.config import Config
from novo.fila import Fila
from novo.registro import Registro


def test_grade_fila_de_series():
    # Mais séries que horários: a fila gira sozinha, uma série folga por dia.
    assert len(grade.FILA) == 6
    assert len(grade.SERIES) == len(grade.FILA)
    vagas = grade.vagas(datetime(2026, 12, 19, 18, 30, tzinfo=grade.FUSO))
    assert all(v["serie"] in grade.FILA for v in vagas)
    assert vagas == sorted(vagas, key=lambda v: v["quando"])
    # em 6 dias toda série da fila aparece pelo menos uma vez
    semanas = grade.vagas(datetime(2026, 12, 19, 0, 0, tzinfo=grade.FUSO), dias=6)
    assert {v["serie"] for v in semanas} == set(grade.FILA)


def test_chave_estavel():
    assert grade.chave_episodio("guerra", "2026-12-20T12:00:00-03:00") == \
        "guerra-2026-12-20-1200"


def test_fila_nao_duplica(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_KEY", raising=False)
    cfg = Config()
    fila = Fila(cfg, Registro(cfg.data_dir))
    episodio = {"chave": "guerra-2026-12-20-1200", "serie": "guerra",
                "quando": "2026-12-20T12:00:00-03:00",
                "video": "https://exemplo/v.mp4", "capa": "",
                "legenda": "x", "tema": "Monte Castelo", "duracao_s": 40}
    assert fila.enfileirar(episodio) is True
    assert fila.enfileirar(episodio) is False
    assert len(fila.prontos()) == 1


def test_roteiros_da_reserva_aprovam():
    for serie, _, _ in grade.SERIES:
        dados = roteiros._da_reserva(serie, set())
        assert dados is not None, serie
        assert roteiros.aprovar(dados)["aprovado"]


def test_reserva_reprovada_nao_volta(tmp_path, monkeypatch):
    pasta = tmp_path / "series" / "brasil" / "roteiros"
    pasta.mkdir(parents=True)
    ruim = {
        "serie": "brasil", "tema": "Tema ruim", "roteiro": "curto demais",
        "busca": ["x"], "termos": ["x"],
        "cenas": [{"visual": "acao", "descricao": "x"}],
    }
    arquivo = pasta / "01.json"
    arquivo.write_text(json.dumps(ruim), encoding="utf-8")
    monkeypatch.setattr(roteiros, "RAIZ", tmp_path)
    cfg = Config()
    cfg.modelo_chave = ""
    with pytest.raises(RuntimeError, match="reserva acabou"):
        roteiros.escolher(cfg, "brasil", set(), Registro(tmp_path))
    assert json.loads(arquivo.read_text(encoding="utf-8"))["usado"] is True
