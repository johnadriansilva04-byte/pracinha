"""Cofre ilegível não ressuscita item cancelado da cópia local.

20/12/2026: comercial cancelado de 19/12 voltou por cima da fila
atual e publicou torto às 15h.
"""
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from novo.fila import Fila


class RegistroFake:
    def gravar(self, *a):
        pass


class CfgFake:
    def __init__(self, data_dir):
        self.data_dir = Path(data_dir)
        self.supabase_url = "https://exemplo.supabase.co"
        self.supabase_key = "chave-teste"
        self.posts_bucket = "docs"
        self.posts_objeto = "fila-posts.json"
        self.publicados_objeto = "posts-publicados.json"

    @property
    def cofre_ligado(self):
        return True


def test_cofre_ilegivel_nao_usa_copia_local():
    with tempfile.TemporaryDirectory() as tmp:
        fila = Fila(CfgFake(tmp), RegistroFake())
        # cópia local velha com item cancelado
        fila.arquivo.write_text(json.dumps(
            [{"id": "comercial-2026-12-20-1500", "status": "fila",
              "erro": "cancelado: torto"}]), encoding="utf-8")
        with mock.patch("novo.fila.urllib.request.urlopen",
                        side_effect=OSError("cofre fora")):
            try:
                fila.itens()
            except RuntimeError as exc:
                assert "nao uso copia local" in str(exc)
            else:
                raise AssertionError("devia falhar fechado")
