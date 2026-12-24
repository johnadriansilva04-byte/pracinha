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
    assert "PRÓXIMO VÍDEO" in pagina
    assert "Pracinha quer ser adotado" in pagina
    assert "FILA PRONTA (1)" in pagina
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


def test_abas_ficam_no_topo_ao_rolar():
    assert "position:sticky" in _html()


def test_erro_aparece_antes_do_proximo_video():
    """Quem abre o painel quer saber primeiro se algo quebrou."""
    pagina = _html({"ok": False, "ultima_volta": "", "ultimo_erro": "motor fora"})
    assert pagina.index("ÚLTIMO ERRO") < pagina.index("PRÓXIMO VÍDEO")


def test_grade_e_referencia_e_fica_fechada():
    pagina = _html()
    assert '<details class="card">\n<summary>GRADE FIXA' in pagina


def test_parceria_sem_clique_nao_ocupa_espaco(monkeypatch):
    from novo import parcerias

    monkeypatch.setattr(parcerias, "cliques", lambda: {})
    assert "PARCERIAS" not in _html()


def test_video_abre_em_outra_aba():
    fila = [{"serie": "comercial", "quando": "2026-12-20T15:00:00-03:00",
             "tema": "x", "status": "fila",
             "imagem": "https://exemplo/video.mp4"}]
    assert 'target="_blank"' in _html(fila=fila)


def test_abas_tem_papel_de_aba():
    pagina = _html()
    assert 'role="tablist"' in pagina
    assert 'aria-selected="true"' in pagina
