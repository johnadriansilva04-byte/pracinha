"""Painel na raiz: nunca mais tela branca dizendo true."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from novo import painel

SERIES = [("brasil", "BRASIL", "07:00"),
          ("comercial", "COMERCIAL", "15:00")]


def test_rotas():
    assert painel.rota("/") == "painel"
    assert painel.rota("/painel") == "painel"
    assert painel.rota("/painel/") == "painel"
    assert painel.rota("/healthz") == "healthz"
    assert painel.rota("/estado") == "estado"
    assert painel.rota("/webhook") == "webhook"
    assert painel.rota("/qualquer-coisa") is None


def test_pagina_e_painel_nao_json():
    fila = [{"serie": "comercial", "quando": "2026-12-20T15:00:00-03:00",
             "tema": "Pracinha quer ser adotado", "status": "fila",
             "capa": "https://exemplo/capa.jpg",
             "imagem": "https://exemplo/video.mp4"}]
    vagas = [{"serie": "comercial", "nome": "COMERCIAL",
              "quando": "2026-12-20T15:00:00-03:00"}]
    pagina = painel.pagina(
        {"ok": True, "ultima_volta": "2026-12-20T12:05:13-03:00",
         "ultimo_erro": ""},
        fila, vagas, SERIES, svg="<svg></svg>")
    assert pagina.startswith("<!DOCTYPE html>")
    assert "PRACINHA" in pagina
    assert "PRÓXIMA VAGA" in pagina
    assert "Pracinha quer ser adotado" in pagina
    assert "FILA PRONTA · 1" in pagina
    assert "BRASIL" in pagina and "07:00" in pagina


def test_pagina_escapa_tema():
    fila = [{"serie": "brasil", "quando": "2026-12-21T07:00:00-03:00",
             "tema": "<script>alert(1)</script>", "status": "fila"}]
    pagina = painel.pagina({"ok": True}, fila, [], SERIES)
    assert "<script>alert(1)</script>" not in pagina
    assert "&lt;script&gt;" in pagina


def _html(estado=None, fila=None):
    return painel.pagina(
        estado or {"ok": True, "ultima_volta": "2026-12-20T12:05:13-03:00",
                   "ultimo_erro": ""},
        fila or [], [{"serie": "comercial", "nome": "COMERCIAL",
                      "quando": "2026-12-20T15:00:00-03:00"}],
        SERIES, svg="<svg></svg>")


def test_painel_nao_recarrega_a_pagina_inteira():
    """Recarregar a cada minuto derrubava a leitura do console ao vivo."""
    assert 'http-equiv="refresh"' not in _html()


def test_pagina_nao_rola():
    """Ordem do dono: nenhuma tela do app pode rolar."""
    pagina = _html()
    assert "html,body{height:100%;overflow:hidden" in pagina
    assert "100dvh" in pagina


def test_erro_aparece_antes_da_fila():
    """Quem abre o painel quer saber primeiro se algo quebrou."""
    pagina = _html({"ok": False, "ultima_volta": "", "ultimo_erro": "motor fora"})
    assert pagina.index("ÚLTIMO ERRO") < pagina.index("FILA PRONTA")


def test_grade_do_dia_esta_na_capa_do_painel():
    pagina = _html()
    assert "GRADE DO DIA" in pagina
    assert "COMERCIAL" in pagina and "15:00" in pagina


def test_parceria_sem_clique_nao_ocupa_espaco(monkeypatch):
    from novo import parcerias

    monkeypatch.setattr(parcerias, "cliques", lambda: {})
    assert "PARCERIAS" not in _html()


def test_video_toca_dentro_do_app():
    """Nada de aba nova: o episódio abre no player da própria página."""
    fila = [{"id": "ep-1", "serie": "comercial",
             "quando": "2026-12-20T15:00:00-03:00", "tema": "x",
             "status": "fila", "imagem": "https://exemplo/video.mp4"}]
    pagina = _html(fila=fila)
    assert 'target="_blank"' not in pagina
    assert 'id="tela"' in pagina and "<video" in pagina
    assert 'data-video="ep-1"' in pagina
    assert 'data-url="https://exemplo/video.mp4"' in pagina
    assert 'id="aba-videos"' in pagina


def test_abas_tem_papel_de_aba():
    pagina = _html()
    assert 'role="tablist"' in pagina
    assert 'aria-selected="true"' in pagina


def test_grade_do_dia_mostra_a_hora_de_cada_vaga():
    """`SERIES` é compat e repete 09:00; o chip tem que mostrar a hora real."""
    from datetime import datetime

    from novo import grade, painel

    agora = datetime.now(grade.FUSO)
    pares = grade.grade_do_dia(agora)
    assert [hora for _s, _n, hora in pares] == list(grade.VAGAS_HORAS)
    pagina = painel.pagina({}, [], grade.vagas(agora)[:7], pares)
    for serie, _nome, hora in pares:
        assert f"{hora}" in pagina
    assert len({hora for _s, _n, hora in pares}) == len(grade.VAGAS_HORAS)
    assert all(serie in grade.FILA for serie, _n, _h in pares)
