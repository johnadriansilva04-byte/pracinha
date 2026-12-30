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


def _cofre(monkeypatch, tmp_path):
    monkeypatch.setattr(posts, "DATA_DIR", tmp_path)
    monkeypatch.setattr(posts, "_gravar_em",
                        lambda objeto, arquivo, itens: None)
    monkeypatch.setenv("SUPABASE_URL", "https://x.supabase.co")
    monkeypatch.setenv("SUPABASE_KEY", "chave")
    monkeypatch.setenv("POSTS_BUCKET_PUBLICO", "posts")


def test_videos_sem_confirmar_so_mostra(monkeypatch, tmp_path):
    _cofre(monkeypatch, tmp_path)
    chamadas = []

    class Resposta:
        def raise_for_status(self):
            pass

        def json(self):
            return [{"name": "a.mp4", "updated_at": "2026-12-01",
                     "metadata": {"size": 2_000_000}},
                    {"name": "b.mp4", "updated_at": "2026-12-20",
                     "metadata": {"size": 3_000_000}}]

    monkeypatch.setattr(limpeza.httpx, "post",
                        lambda *a, **k: chamadas.append(k.get("json")) or Resposta())
    monkeypatch.setattr(limpeza.httpx, "request",
                        lambda *a, **k: chamadas.append(k.get("json")) or Resposta())

    r = limpeza.videos(confirmar=False)

    assert r["total"] == 2 and r["sai"] == 2 and r["mb"] == 4.8
    assert r["apagado"] is False
    assert all(c.get("prefixes") is None for c in chamadas)


def test_videos_com_confirmar_apaga_em_lote(monkeypatch, tmp_path):
    _cofre(monkeypatch, tmp_path)
    pedidos = []

    class Resposta:
        def raise_for_status(self):
            pass

        def json(self):
            return [{"name": "a.mp4", "updated_at": "2026-12-01",
                     "metadata": {"size": 1}}]

    def request(metodo, url, **kwargs):
        pedidos.append((metodo, url, kwargs.get("json")))
        return Resposta()

    monkeypatch.setattr(limpeza.httpx, "post", lambda *a, **k: Resposta())
    monkeypatch.setattr(limpeza.httpx, "request", request)

    r = limpeza.videos(ate="2026-12-15", confirmar=True)

    assert r["apagado"] is True and r["apagados"] == 1
    metodo, url, corpo = pedidos[-1]
    assert metodo == "DELETE" and url.endswith("/storage/v1/object/posts")
    assert corpo == {"prefixes": ["a.mp4"]}


def test_desafogar_apaga_so_velho_e_preserva_estoque_e_site(monkeypatch, tmp_path):
    """30/12/2026: 402 do Supabase por cota; sai vídeo de vaga passada
    e temp antigo, fica hoje/futuro, JSON e subpasta do site."""
    from datetime import date

    _cofre(monkeypatch, tmp_path)
    itens = [
        {"name": "novo-guerra-2026-12-29-1930-abc.mp4",
         "created_at": "2026-12-28", "metadata": {"size": 5_000_000}},
        {"name": "novo-ciencia-2026-12-31-0630-def.mp4",
         "created_at": "2026-12-20", "metadata": {"size": 4_000_000}},
        {"name": "novo-brasil-2026-12-30-0630-ghi.mp4",
         "created_at": "2026-12-29", "metadata": {"size": 4_000_000}},
        {"name": "muse-clipe-velho.mp4",
         "created_at": "2026-12-25", "metadata": {"size": 1_000_000}},
        {"name": "muse-clipe-novo.mp4",
         "created_at": "2026-12-30", "metadata": {"size": 1_000_000}},
        {"name": "comercial/pracinha-origem.mp4",
         "created_at": "2026-12-17", "metadata": {"size": 6_000_000}},
        {"name": "fila-posts.json",
         "created_at": "2026-12-15", "metadata": {"size": 50_000}},
    ]
    pedidos = []

    class Resposta:
        def raise_for_status(self):
            pass

        def json(self):
            return itens

    def request(metodo, url, **kwargs):
        pedidos.append(kwargs.get("json"))
        return Resposta()

    monkeypatch.setattr(limpeza.httpx, "post", lambda *a, **k: Resposta())
    monkeypatch.setattr(limpeza.httpx, "request", request)

    r = limpeza.desafogar(hoje=date(2026, 12, 30))

    assert r["apagado"] is True and r["apagados"] == 2
    assert pedidos == [{"prefixes": ["novo-guerra-2026-12-29-1930-abc.mp4",
                                     "muse-clipe-velho.mp4"]}]


def test_desafogar_sem_velho_nao_apaga(monkeypatch, tmp_path):
    from datetime import date

    _cofre(monkeypatch, tmp_path)

    class Resposta:
        def raise_for_status(self):
            pass

        def json(self):
            return [{"name": "novo-ciencia-2026-12-31-0630-def.mp4",
                     "created_at": "2026-12-30",
                     "metadata": {"size": 4_000_000}}]

    monkeypatch.setattr(limpeza.httpx, "post", lambda *a, **k: Resposta())
    monkeypatch.setattr(limpeza.httpx, "request",
                        lambda *a, **k: (_ for _ in ()).throw(
                            AssertionError("não era pra apagar")))

    r = limpeza.desafogar(hoje=date(2026, 12, 30))

    assert r["apagado"] is False and r["apagados"] == 0
