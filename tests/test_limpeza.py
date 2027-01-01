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


def _desafogar_cenario(monkeypatch, tmp_path, itens, fila=(), publicados=()):
    _cofre(monkeypatch, tmp_path)
    monkeypatch.setattr(posts, "_ler", lambda: list(fila))
    monkeypatch.setattr(posts, "_ler_publicados", lambda: list(publicados))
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
    return pedidos


def test_desafogar_so_publicado_fora_da_graca(monkeypatch, tmp_path):
    """01/01/2027: retenção é de mídia PUBLICADA. Publicado há 3 dias
    sai; publicado ontem fica (graça); fila viva de ontem fica (retry
    precisa do vídeo); datado sem prova fica; temp velho sai."""
    from datetime import date

    itens = [
        {"name": "novo-guerra-2026-12-27-1930-abc.mp4",
         "created_at": "2026-12-26", "metadata": {"size": 5_000_000}},
        {"name": "novo-brasil-2026-12-29-0630-ghi.mp4",
         "created_at": "2026-12-28", "metadata": {"size": 4_000_000}},
        {"name": "novo-kids-2026-12-29-1130-jkl.mp4",
         "created_at": "2026-12-28", "metadata": {"size": 4_000_000}},
        {"name": "novo-ciencia-2026-12-31-0630-def.mp4",
         "created_at": "2026-12-20", "metadata": {"size": 4_000_000}},
        {"name": "novo-personagens-2026-12-20-0630-mno.mp4",
         "created_at": "2026-12-19", "metadata": {"size": 4_000_000}},
        {"name": "muse-clipe-velho.mp4",
         "created_at": "2026-12-20", "metadata": {"size": 1_000_000}},
        {"name": "muse-clipe-novo.mp4",
         "created_at": "2026-12-29", "metadata": {"size": 1_000_000}},
        {"name": "comercial/pracinha-origem.mp4",
         "created_at": "2026-12-17", "metadata": {"size": 6_000_000}},
        {"name": "fila-posts.json",
         "created_at": "2026-12-15", "metadata": {"size": 50_000}},
    ]
    publicados = [
        {"id": "guerra-2026-12-27-1930", "status": "publicado",
         "publicado_em": "2026-12-27T19:31:00-03:00",
         "imagem": "https://x/posts/novo-guerra-2026-12-27-1930-abc.mp4"},
        {"id": "brasil-2026-12-29-0630", "status": "publicado",
         "publicado_em": "2026-12-29T06:31:00-03:00",
         "imagem": "https://x/posts/novo-brasil-2026-12-29-0630-ghi.mp4"},
    ]
    fila = [{"id": "kids-2026-12-29-1130", "status": "fila",
             "imagem": "https://x/posts/novo-kids-2026-12-29-1130-jkl.mp4"}]
    pedidos = _desafogar_cenario(monkeypatch, tmp_path, itens,
                                 fila=fila, publicados=publicados)

    r = limpeza.desafogar(hoje=date(2026, 12, 30))

    assert r["apagado"] is True and r["apagados"] == 2
    assert pedidos == [{"prefixes": [
        "novo-guerra-2026-12-27-1930-abc.mp4", "muse-clipe-velho.mp4"]}]
    assert r["motivos"]["fila-viva"] == 1
    assert r["motivos"]["publicado-na-graca"] == 1
    assert r["motivos"]["sem-prova-de-publicado"] == 1
    assert r["total_mb"] > 0 and "folga_mb" in r


def test_desafogar_emergencia_acima_do_teto(monkeypatch, tmp_path):
    """402 com controle vazio suspeito e bucket acima do teto: sai só
    o datado com +7 dias; o de ontem fica mesmo na emergência."""
    from datetime import date

    monkeypatch.setenv("COFRE_TETO_MB", "1")
    itens = [
        {"name": "novo-guerra-2026-12-20-1930-abc.mp4",
         "created_at": "2026-12-19", "metadata": {"size": 5_000_000}},
        {"name": "novo-brasil-2026-12-29-0630-ghi.mp4",
         "created_at": "2026-12-28", "metadata": {"size": 4_000_000}},
    ]
    pedidos = _desafogar_cenario(monkeypatch, tmp_path, itens)

    r = limpeza.desafogar(hoje=date(2026, 12, 30))

    assert r["emergencia"] is True and r["apagados"] == 1
    assert pedidos == [{"prefixes": ["novo-guerra-2026-12-20-1930-abc.mp4"]}]


def test_desafogar_sem_alvo_nao_apaga(monkeypatch, tmp_path):
    from datetime import date

    itens = [{"name": "novo-ciencia-2026-12-31-0630-def.mp4",
              "created_at": "2026-12-30",
              "metadata": {"size": 4_000_000}}]
    _desafogar_cenario(monkeypatch, tmp_path, itens)
    monkeypatch.setattr(limpeza.httpx, "request",
                        lambda *a, **k: (_ for _ in ()).throw(
                            AssertionError("não era pra apagar")))

    r = limpeza.desafogar(hoje=date(2026, 12, 30))

    assert r["apagado"] is False and r["apagados"] == 0
