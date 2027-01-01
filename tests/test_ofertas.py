"""Uma oferta por série: todo gatilho leva a um produto, link e passo."""
import pytest

from novo import funil_youtube, grade, ofertas, roteiros, webhook


def test_toda_serie_da_fila_tem_oferta():
    for serie in grade.FILA:
        dados = ofertas.da_serie(serie)
        assert dados, f"{serie} sem oferta"
        assert dados["passos"], f"{serie} sem fluxo do depois"
        assert ofertas.chamada(serie), f"{serie} sem frase de fechamento"


def test_toda_serie_da_fila_tem_palavra_de_cta():
    for serie in grade.FILA:
        assert ofertas.palavras_da_serie(serie), f"{serie} sem palavra"


def test_oferta_com_link_ou_pedido_de_direct():
    for nome, dados in ofertas.OFERTAS.items():
        if "{link}" in dados["chamada"]:
            assert dados.get("sem_link") or ofertas.link(nome), \
                f"{nome}: chamada pede link e não há link nem saída"


def test_toda_palavra_aponta_pra_serie_conhecida():
    for palavra, funil in ofertas.CTA_PALAVRA.items():
        if funil == "KIDS":
            continue  # legado app separado, fora da grade
        serie = ofertas.FUNIL_SERIE[funil]
        assert serie in ofertas.SERIE_OFERTA, f"{palavra} -> série {serie}"


def test_direct_fecha_na_oferta_da_serie():
    esperado = {
        "PERSONAGENS": "Método Pracinha",
        "GUERRA": "Método Pracinha",
        "METODO": "Método Pracinha",
        "CIENCIA": "curso grátis",
        "MAQUINAS": "ser adotado",
        "BRASIL": "garimpo a loja",
        "ADOTA": "ser adotado",
    }
    for chave, trecho in esperado.items():
        _, direct = webhook.montar_funil(
            {"id": "c1", "autor": "ana.silva"}, chave, "")
        assert trecho in direct, f"{chave} não fecha em {trecho}"


def test_uma_oferta_por_conversa_sem_adoçao_colada():
    """Série que vende ebook não termina pedindo adoção."""
    _, direct = webhook.montar_funil(
        {"id": "c1", "autor": "ana.silva"}, "GUERRA", "")
    assert "Método Pracinha" in direct
    assert "ser adotado" not in direct


def test_palavra_velha_migra_pra_pauta_unica():
    roteiro = {"roteiro": "palavra " * 95 + "Comenta a palavra ATAQUE. ok?",
               "busca": ["a"], "termos": ["b"], "cenas": [{"visual": "acao"}]}
    aprovado = roteiros.aprovar(roteiro, "ciencia")
    assert aprovado["aprovado"] and aprovado["cta"] == "MUNDO"
    assert "ATAQUE" not in aprovado["roteiro"]


def test_palavra_inventada_migra_pra_mundo():
    roteiro = {"roteiro": "palavra " * 95 + "Comenta a palavra ZZZTOP. ok?",
               "busca": ["a"], "termos": ["b"], "cenas": [{"visual": "acao"}]}
    aprovado = roteiros.aprovar(roteiro, "guerra")
    assert aprovado["cta"] == "MUNDO" and "ZZZTOP" not in aprovado["roteiro"]


def test_comentario_do_youtube_leva_o_link_da_serie(monkeypatch):
    monkeypatch.setenv("METODO_LINK", "https://x.test/metodo")
    tipo, link = funil_youtube.classificar("ATAQUE")
    assert (tipo, link) == ("ebook", "https://x.test/metodo")


def test_comentario_de_ciencia_sem_link_cai_no_direct(monkeypatch):
    monkeypatch.delenv("HACKERS_LINK", raising=False)
    assert funil_youtube.classificar("quero o experimento") == ("produto", "")


def test_fluxo_do_depois_tem_entrega_e_fechamento():
    for serie in grade.FILA:
        passos = ofertas.fluxo(serie)
        assert passos[0].startswith("comenta")
        assert any("direct" in p for p in passos), f"{serie} não entrega"
        assert any(k in " ".join(passos)
                   for k in ("checkout", "compra", "fila", "cadastro")), \
            f"{serie} não fecha em lugar nenhum"


def test_grade_roda_a_fila_sem_esquecer_serie():
    """6 séries em 3 vagas: alterna 3+3, ninguém fica de fora."""
    from datetime import datetime, timezone

    inicio = datetime(2026, 12, 21, 0, 0, tzinfo=timezone.utc)
    vistas = set()
    for dia in range(6):
        agora = datetime(2026, 12, 21 + dia, 0, 0, tzinfo=grade.FUSO)
        do_dia = [v for v in grade.vagas(agora, dias=1)
                  if v["quando"][:10] == agora.date().isoformat()]
        vistas.update(v["serie"] for v in do_dia)
        assert len({v["serie"] for v in do_dia}) == 3, "vaga repetida no dia"
    assert vistas == set(grade.FILA), f"ficou de fora: {set(grade.FILA) - vistas}"


def test_loja_fecha_no_tiktok_shop(monkeypatch):
    monkeypatch.delenv("TIKTOK_SHOP_LINK", raising=False)
    tipo, link = ofertas.para_palavra("LOJA")
    assert tipo == "vitrine"  # vocabulário do funil: afiliado
    assert link == "https://www.tiktok.com/@j_adrianprimeiro"
    _, direct = webhook.montar_funil(
        {"id": "c9", "autor": "ana.silva"}, "LOJA", "")
    assert "TikTok Shop" in direct
    assert "ser adotado" not in direct
