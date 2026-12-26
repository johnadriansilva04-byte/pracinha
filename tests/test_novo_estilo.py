"""A casca única do app: sem rolagem, centralizada e com player dentro."""
from novo import estilo


def test_casca_tem_viewport_de_app():
    pagina = estilo.casca("Teste", '<div class="aba on" id="aba-painel">x</div>')
    assert pagina.startswith("<!DOCTYPE html>")
    assert "viewport-fit=cover" in pagina
    assert 'id="chuva"' in pagina          # código correndo no fundo
    assert 'id="tela"' in pagina           # player fora de aba nova


def test_pagina_nao_rola():
    css = estilo.CSS
    assert "html,body{height:100%;overflow:hidden" in css
    assert "100dvh" in css


def test_nav_marca_a_aba_atual():
    html = estilo.nav("redes")
    assert 'href="#redes"' in html
    assert 'class="on"' in html
    assert html.count('aria-selected="false"') == len(estilo.NAV) - 1


def test_nav_fora_do_painel_usa_rota_de_verdade():
    """Em /redes, âncora #painel não existe: o link tem que ser /painel."""
    html = estilo.nav("redes", [("painel", "PAINEL", "/painel"),
                                ("redes", "REDES", "/redes")])
    assert 'href="/painel"' in html
    assert "#painel" not in html


def test_titulo_e_escapado():
    pagina = estilo.casca("<script>alert(1)</script>", "")
    assert "<script>alert(1)</script>" not in pagina
    assert "&lt;script&gt;" in pagina


def test_canais_nao_usam_min_de_fr_com_fr():
    """min(88px,1fr) dentro de minmax é inválido e vira 1 coluna no celular."""
    assert "minmax(min(" not in estilo.CSS
