"""Pracinha novo (bot): grade, chave única, fila sem duplicar."""
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from novo import grade, roteiros
from novo.config import Config
from novo.fila import Fila
from novo.registro import Registro


def test_grade_sete_series():
    assert len(grade.SERIES) == 7
    vagas = grade.vagas(datetime(2026, 12, 19, 18, 30, tzinfo=grade.FUSO))
    assert vagas[0]["serie"] == "leis"
    assert vagas == sorted(vagas, key=lambda v: v["quando"])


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
