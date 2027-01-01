"""Fila x cofre: fail-closed sem inventar vazio (01/01/2027).

402/reserva vazia não vira fila vazia: com local confiável segura o
último estado verificado; sem ele, erro alto e nada grava por cima.
Leitura nunca apaga o arquivo local.
"""
import io
import json
import urllib.error

import pytest

from novo.fila import Fila


class Cfg:
    def __init__(self, tmp_path):
        self.data_dir = tmp_path
        self.supabase_url = "https://controle.supabase.co"
        self.supabase_key = "chave"
        self.posts_bucket = "docs"
        self.posts_objeto = "fila-posts.json"
        self.publicados_objeto = "posts-publicados.json"

    @property
    def cofre_ligado(self):
        return True


class Registro:
    def __init__(self):
        self.linhas = []

    def gravar(self, *args):
        self.linhas.append(args)


class Resposta(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _http_erro(codigo):
    return urllib.error.HTTPError("https://x", codigo, "erro", {}, None)


def _fila(tmp_path):
    return Fila(Cfg(tmp_path), Registro())


def test_402_com_local_recente_segura_ultimo_estado(monkeypatch, tmp_path):
    fila = _fila(tmp_path)
    fila.arquivo.write_text(json.dumps([{"id": "a", "status": "fila"}]))
    monkeypatch.setattr(
        "novo.fila.urllib.request.urlopen",
        lambda req, timeout=0: (_ for _ in ()).throw(_http_erro(402)))
    monkeypatch.setattr("novo.fila.time.sleep", lambda _: None)

    assert fila._ler_objeto("fila-posts.json", fila.arquivo) == \
        [{"id": "a", "status": "fila"}]
    assert fila.arquivo.exists()  # leitura não apaga local


def test_reserva_vazia_sem_local_levanta(monkeypatch, tmp_path):
    """Fila ausente na loja e sem cópia local: erro alto, nunca []."""
    fila = _fila(tmp_path)
    monkeypatch.setattr(
        "novo.fila.urllib.request.urlopen",
        lambda req, timeout=0: (_ for _ in ()).throw(_http_erro(400)))
    monkeypatch.setattr("novo.fila.time.sleep", lambda _: None)

    with pytest.raises(RuntimeError, match="cofre ilegivel"):
        fila.itens()


def test_tipo_errado_nao_cai_no_local_calado(monkeypatch, tmp_path):
    fila = _fila(tmp_path)
    fila.arquivo.write_text(json.dumps([{"id": "velho"}]))
    corpo = json.dumps({"erro": "loja errada"}).encode()
    monkeypatch.setattr("novo.fila.urllib.request.urlopen",
                        lambda req, timeout=0: Resposta(corpo))

    with pytest.raises(RuntimeError, match="tipo inesperado"):
        fila.itens()


def test_gravar_402_marca_pendente_e_levanta(monkeypatch, tmp_path):
    fila = _fila(tmp_path)
    monkeypatch.setattr(
        "novo.fila.urllib.request.urlopen",
        lambda req, timeout=0: (_ for _ in ()).throw(_http_erro(402)))
    monkeypatch.setattr("novo.fila.time.sleep", lambda _: None)

    with pytest.raises(urllib.error.HTTPError):
        fila._gravar_objeto("fila-posts.json", fila.arquivo,
                            [{"id": "a"}])
    assert fila._pendente(fila.arquivo).exists()
    # E a leitura seguinte, cofre ainda fora, devolve o pendente.
    assert fila._ler_objeto("fila-posts.json", fila.arquivo) == [{"id": "a"}]


def test_pendente_conflito_nuvem_vence_e_preserva(monkeypatch, tmp_path):
    fila = _fila(tmp_path)
    fila.arquivo.write_text(json.dumps([{"id": "local"}]))
    fila._pendente(fila.arquivo).write_text("{}")
    corpo = json.dumps([{"id": "nuvem"}]).encode()
    monkeypatch.setattr("novo.fila.urllib.request.urlopen",
                        lambda req, timeout=0: Resposta(corpo))

    assert fila._ler_objeto("fila-posts.json", fila.arquivo) == \
        [{"id": "nuvem"}]
    conflitos = list(tmp_path.glob("fila.json.conflito-*"))
    assert len(conflitos) == 1
    assert json.loads(conflitos[0].read_text()) == [{"id": "local"}]
    assert not fila._pendente(fila.arquivo).exists()


def test_opcional_ausente_continua_vazio(monkeypatch, tmp_path):
    fila = _fila(tmp_path)
    monkeypatch.setattr(
        "novo.fila.urllib.request.urlopen",
        lambda req, timeout=0: (_ for _ in ()).throw(_http_erro(400)))
    assert fila.bloqueios() == []
