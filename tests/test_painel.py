"""A tela inicial do painel: operação primeiro, módulos depois."""

import painel


def test_pagina_abre_na_operacao(monkeypatch):
    html = painel.pagina()
    assert 'id="operacao"' in html
    assert "publicações prontas" in html
    assert "próximas vagas da grade" in html
    assert "sua caixa, pasta por série" in html
    # poucos atalhos na tela inicial; o resto mora em "mais"
    assert html.count('class="atalho"') == 6


def test_operacao_conta_fila_vagas_e_caixas(monkeypatch):
    import caixas
    import entrada
    import estoque
    import fotos
    import posts

    monkeypatch.setattr(
        estoque,
        "plano",
        lambda: {
            "prontos": 5, "teto": 25, "repor_em": 8, "baixo": True,
            "precisa_trabalhar": True, "vagas_vazias": 20,
            "vaga": {"quando": "2026-12-19T15:00:00-03:00", "hora": "15:00", "serie": "cinema"},
            "serie": "cinema", "hora": "15:00", "quando": "2026-12-19T15:00:00-03:00",
        },
    )
    monkeypatch.setattr(
        estoque,
        "proximos_slots",
        lambda n=25: [{"quando": "2026-12-19T15:00:00-03:00", "hora": "15:00", "serie": "cinema"}],
    )
    monkeypatch.setattr(posts, "fila", lambda: [])
    monkeypatch.setattr(entrada, "todas", lambda: [
        {"situacao": "erro"},
        {"situacao": "cortado", "serie": "cinema", "numero": 1},
    ])
    monkeypatch.setattr(fotos, "todas", lambda: [
        {"serie": "cinema"}, {"serie": "cinema"}, {"serie": "guerra"},
    ])

    dados = painel.operacao()
    assert dados["plano"]["prontos"] == 5
    assert dados["proximas"][0]["pronto"] is False
    cinema = next(c for c in dados["caixas"] if c["serie"] == "cinema")
    assert cinema["videos"] == 1 and cinema["fotos"] == 2
    assert any(a["nivel"] == "erro" for a in dados["alertas"])


def test_personagem_oficial_e_cards_do_celular():
    from pathlib import Path

    html = painel.pagina()
    assert 'id="pracinha-vivo"' in html
    assert 'pointer-events:none' in html
    # o personagem mora na caixa dele dentro do card: nada de canvas
    # fixo em tela cheia passando por cima dos cards e das telas
    assert "position:fixed;inset:0;width:100%;height:100%;z-index:65" not in html
    assert ".personagem{" in html
    assert "prefers-reduced-motion" in html
    assert "IntersectionObserver" in html  # fora da tela, ele dorme
    assert html.count('class="card-info"') == 3  # vagas, caixa e pauta
    marca = Path(__file__).parent.parent / "marca"
    assert (marca / "pracinha.svg").exists()
    assert (marca / "pracinha-3d.html").exists()
    assert (marca / "MANIFESTO.sha256").exists()


def test_operacao_com_cofre_falhando_nao_derruba_o_card(monkeypatch):
    """Trava: parte que falha/lenta volta neutra, estrutura vem completa."""
    import time

    import caixas
    import entrada
    import estoque
    import fotos
    import posts

    def explode():
        raise RuntimeError("cofre fora do ar")

    def lento():
        time.sleep(30)
        return []

    monkeypatch.setattr(estoque, "plano", explode)
    monkeypatch.setattr(posts, "fila", lento)
    monkeypatch.setattr(entrada, "todas", explode)
    monkeypatch.setattr(fotos, "todas", explode)

    inicio = time.time()
    dados = painel.operacao()
    assert time.time() - inicio < 15  # teto de tempo, não espera o cofre lento
    for campo in ("plano", "prontos", "proximas", "vagas", "caixas", "alertas",
                  "proximo_post", "espaco", "pausado", "pauta", "producao", "diario"):
        assert campo in dados
    assert dados["plano"]["teto"] == 25
    assert dados["producao"]["repondo"] is False
    assert dados["producao"]["etapa"]  # etapa atual sempre visível
    assert dados["pauta"]["roteiros"] == {}
    # a falha aparece nomeada, não vira zero silencioso
    assert "plano" in dados["falhas"] and "fotos" in dados["falhas"]
    assert any("Não li agora" in a["texto"] for a in dados["alertas"])
