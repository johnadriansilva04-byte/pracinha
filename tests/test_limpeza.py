"""Limpeza do acervo antigo: mostra antes, copia antes de apagar."""
import json

import posts
from novo import limpeza


def _fila(monkeypatch, tmp_path, fila=(), publicados=()):
    monkeypatch.setattr(posts, "DATA_DIR", tmp_path)
    monkeypatch.setattr(posts, "ARQUIVO", tmp_path / "posts.jsonl")
    monkeypatch.setattr(posts, "PUBLICADOS", tmp_path / "publicados.jsonl")
    monkeypatch.setattr(posts, "_ler", lambda: list(fila))
    monkeypatch.setattr(posts, "_ler_publicados", lambda: list(publicados))
    gravados = {}
    monkeypatch.setattr(posts, "_gravar", lambda itens: gravados.update(fila=itens))
    monkeypatch.setattr(posts, "_gravar_publicados",
                        lambda itens: gravados.update(publicados=itens))
    monkeypatch.setattr(posts, "_gravar_em",
                        lambda objeto, arquivo, itens: gravados.update({objeto: itens}))
    return gravados


VELHOS = [{"id": "a", "quando": "2026-12-01T07:00:00-03:00"},
          {"id": "b", "quando": "2026-12-10T07:00:00-03:00"}]
NOVO = {"id": "c", "quando": "2026-12-22T07:00:00-03:00"}


def test_sem_confirmar_nao_apaga(monkeypatch, tmp_path):
    gravados = _fila(monkeypatch, tmp_path, fila=VELHOS)

    r = limpeza.limpar(confirmar=False)

    assert r["fila"]["sai"] == 2
    assert r["apagado"] is False
    assert gravados == {}


def test_confirmado_esvazia_a_fila_e_guarda_copia(monkeypatch, tmp_path):
    gravados = _fila(monkeypatch, tmp_path, fila=VELHOS)

    r = limpeza.limpar(confirmar=True)

    assert gravados["fila"] == []
    copia = [v for k, v in gravados.items() if k.startswith("fila-posts.bak-")]
    assert copia and copia[0] == VELHOS
    assert r["copia"]


def test_ate_preserva_o_que_e_novo(monkeypatch, tmp_path):
    gravados = _fila(monkeypatch, tmp_path, fila=VELHOS + [NOVO])

    limpeza.limpar(ate="2026-12-15", confirmar=True)

    assert [i["id"] for i in gravados["fila"]] == ["c"]


def test_publicados_so_saem_se_pedido(monkeypatch, tmp_path):
    gravados = _fila(monkeypatch, tmp_path, fila=VELHOS,
                     publicados=[{"id": "a", "quando": "2026-12-01T07:00:00-03:00"}])

    limpeza.limpar(confirmar=True)

    assert "publicados" not in gravados


def test_publicados_saem_quando_pedido(monkeypatch, tmp_path):
    gravados = _fila(monkeypatch, tmp_path,
                     publicados=[{"id": "a", "quando": "2026-12-01T07:00:00-03:00"}])

    limpeza.limpar(fila=False, publicados=True, confirmar=True)

    assert gravados["publicados"] == []
    assert "fila" not in gravados
