"""Painel na raiz: nunca mais tela branca dizendo true."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from novo import painel

SERIES = [("brasil", "BRASIL", "19:30"),
          ("comercial", "COMERCIAL", "11:30")]


def test_rotas():
    assert painel.rota("/") == "painel"
    assert painel.rota("/painel") == "painel"
    assert painel.rota("/painel/") == "painel"
    assert painel.rota("/healthz") == "healthz"
    assert painel.rota("/estado") == "estado"
    assert painel.rota("/webhook") == "webhook"
    assert painel.rota("/painel/logs") == "logs"
    assert painel.rota("/qualquer-coisa") is None


def test_pagina_e_painel_nao_json():
    fila = [{"serie": "comercial", "quando": "2026-12-20T19:30:00-03:00",
             "tema": "Pracinha quer ser adotado", "status": "fila",
             "capa": "https://exemplo/capa.jpg",
             "imagem": "https://exemplo/video.mp4"}]
    vagas = [{"serie": "comercial", "nome": "COMERCIAL",
              "quando": "2026-12-20T19:30:00-03:00"}]
    pagina = painel.pagina(
        {"ok": True, "ultima_volta": "2026-12-20T12:05:13-03:00",
         "ultimo_erro": ""},
        fila, vagas, SERIES, svg="<svg></svg>")
    assert pagina.startswith("<!DOCTYPE html>")
    assert "PRACINHA" in pagina
    assert "PRÓXIMA VAGA" in pagina
    assert "Pracinha quer ser adotado" in pagina
    assert "NA FILA · 1 PRONTOS" in pagina
    assert "BRASIL" in pagina and "19:30" in pagina


def test_pagina_escapa_tema():
    fila = [{"serie": "brasil", "quando": "2026-12-21T11:30:00-03:00",
             "tema": "<script>alert(1)</script>", "status": "fila"}]
    pagina = painel.pagina({"ok": True}, fila, [], SERIES)
    assert "<script>alert(1)</script>" not in pagina
    assert "&lt;script&gt;" in pagina


def _html(estado=None, fila=None):
    return painel.pagina(
        estado or {"ok": True, "ultima_volta": "2026-12-20T12:05:13-03:00",
                   "ultimo_erro": ""},
        fila or [], [{"serie": "comercial", "nome": "COMERCIAL",
                      "quando": "2026-12-20T19:30:00-03:00"}],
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
    assert pagina.index("ÚLTIMO ERRO") < pagina.index("GRADE DO DIA")


def test_grade_do_dia_esta_na_capa_do_painel():
    pagina = _html()
    assert "GRADE DO DIA" in pagina
    assert "COMERCIAL" in pagina and "11:30" in pagina


def test_parceria_sem_clique_nao_ocupa_espaco(monkeypatch):
    from novo import parcerias

    monkeypatch.setattr(parcerias, "cliques", lambda: {})
    assert "PARCERIAS" not in _html()


def test_video_toca_dentro_do_app():
    """Nada de aba nova: o episódio abre no player da própria página."""
    fila = [{"id": "ep-1", "serie": "comercial",
             "quando": "2026-12-20T19:30:00-03:00", "tema": "x",
             "status": "fila", "imagem": "https://exemplo/video.mp4"}]
    pagina = _html(fila=fila)
    assert 'target="_blank"' not in pagina
    assert 'id="tela"' in pagina and "<video" in pagina
    assert 'data-video="ep-1"' in pagina
    assert 'data-url="https://exemplo/video.mp4"' in pagina
    assert 'id="aba-videos"' in pagina


def test_capa_de_cartoes_abre_telas():
    """Ordem do dono: a entrada é uma capa de cartões; cada cartão abre
    a sua tela em página única, com caminho de volta."""
    pagina = _html()
    assert 'id="aba-inicio"' in pagina
    assert 'class="aba on" id="aba-inicio"' in pagina
    for secao in ("producao", "videos", "redes", "logs", "sistema"):
        assert f'data-ir="{secao}"' in pagina
        assert f'id="aba-{secao}"' in pagina
    assert pagina.count("voltarBar") >= 5
    assert "mostrarTela" in pagina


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


def _painel_com_numeros(monkeypatch, fila=None, publicados=None):
    from novo import redes

    monkeypatch.setattr(redes, "numeros_prontos", lambda: {
        "instagram": {"views": 128400, "likes": 9421, "comments": 613},
        "youtube": {"views": 45210, "likes": 2140, "comments": 187},
    })
    monkeypatch.setattr(painel, "_resumo_longos", lambda: {
        "por_status": {"pronto": 4, "publicado": 2, "erro": 1},
        "proximo": "A ponte de Baltimore",
    })
    monkeypatch.setattr("novo.fila.Fila.publicados",
                        lambda self: publicados or [])
    return painel.pagina({"ok": True}, fila or [],
                         [{"serie": "comercial", "nome": "COMERCIAL",
                           "quando": "2026-12-27T19:30:00-03:00"}], SERIES)


def test_aba_de_entrada_e_a_capa(monkeypatch):
    """Ordem do dono: a página abre na capa de cartões, não numa seção."""
    pagina = _painel_com_numeros(monkeypatch)
    assert 'class="aba on" id="aba-inicio"' in pagina
    assert 'data-ir="producao"' in pagina
    assert 'data-ir="logs"' in pagina


def test_metrica_aparece_uma_vez_so(monkeypatch):
    """Ordem do dono (26/12): o total em cima e a rede embaixo repetiam o
    mesmo número. Menos informação: o número mora só no card da rede."""
    pagina = _painel_com_numeros(monkeypatch)
    producao, redes = pagina.split('id="aba-redes"')
    assert "MÉTRICAS" not in pagina
    assert "128,4k" not in producao
    assert redes.count("128,4k") == 1
    assert "173,6 mil" not in pagina and "173,6k" not in pagina


def test_cada_rede_mostra_os_proprios_numeros(monkeypatch):
    """Card da rede tem olho, curtida e comentário dela mesma."""
    pagina = _painel_com_numeros(monkeypatch)
    assert "128,4k" in pagina and "45,2k" in pagina
    assert "👁" in pagina and "❤" in pagina and "💬" in pagina


def test_fluxo_mostra_as_quatro_etapas(monkeypatch):
    pagina = _painel_com_numeros(monkeypatch)
    for etapa in ("ROTEIROS", "EM PRODUÇÃO", "NA FILA", "NO AR"):
        assert etapa in pagina
    assert "A ponte de Baltimore" in pagina


def test_proxima_vaga_tem_contagem_regressiva(monkeypatch):
    pagina = _painel_com_numeros(monkeypatch)
    assert "sai em" in pagina or "na hora" in pagina


def test_numero_curto_do_cartao():
    assert painel._curto(613) == "613"
    assert painel._curto(9421) == "9,4k"
    assert painel._curto(1284000) == "1,3M"
    assert painel._curto(None) == "—"
