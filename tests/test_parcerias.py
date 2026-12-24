"""Oferta de parceiro: aviso obrigatório, limite declarado e clique contado."""
from datetime import datetime, timedelta

from novo import parcerias


class Guarda:
    """Cofre em memória: nenhum teste escreve no Supabase."""

    def __init__(self, monkeypatch):
        self.dados = {}
        monkeypatch.setattr(parcerias, "_ler", self.ler)
        monkeypatch.setattr(parcerias, "_gravar", self.gravar)

    def ler(self):
        return dict(self.dados)

    def gravar(self, dados):
        self.dados = dados


def test_toda_legenda_avisa_que_e_publicidade(monkeypatch):
    Guarda(monkeypatch)
    for slug in parcerias.ofertas():
        texto = parcerias.legenda(slug)
        assert texto.startswith("Publicidade"), slug
        assert "link de afiliado" in texto
        assert "/ir/" + slug in texto


def test_legenda_declara_o_limite_do_produto(monkeypatch):
    Guarda(monkeypatch)
    texto = parcerias.legenda("vpn")
    assert "NÃO faz" in texto
    assert "anônimo" in texto


def test_oferta_desconhecida_nao_gera_texto(monkeypatch):
    Guarda(monkeypatch)
    assert parcerias.legenda("nao-existe") == ""
    assert parcerias.narracao("nao-existe") == ""
    assert parcerias.link("nao-existe") == ""


def test_oferta_sem_link_nao_sai(monkeypatch):
    Guarda(monkeypatch)
    monkeypatch.setenv("SURFSHARK_ADBLOCK", "")
    monkeypatch.setitem(parcerias.OFERTAS["adblock"], "link", "")
    assert "adblock" not in parcerias.ofertas()


def test_clique_conta_e_soma(monkeypatch):
    Guarda(monkeypatch)
    parcerias.registrar_clique("vpn")
    parcerias.registrar_clique("vpn")
    parcerias.registrar_clique("adblock")
    assert parcerias.cliques() == {"vpn": 2, "adblock": 1}


def test_clique_de_oferta_que_nao_existe_e_ignorado(monkeypatch):
    Guarda(monkeypatch)
    parcerias.registrar_clique("inventado")
    assert parcerias.cliques() == {}


def test_rodizio_nao_repete_oferta_recente(monkeypatch):
    Guarda(monkeypatch)
    ontem = datetime.now() - timedelta(days=1)
    parcerias.marcar_saida("vpn", ontem)
    for _ in range(6):
        assert parcerias.escolher() != "vpn"


def test_rodizio_libera_depois_da_espera(monkeypatch):
    Guarda(monkeypatch)
    antigo = datetime.now() - timedelta(days=parcerias.ESPERA_DIAS + 1)
    for slug in parcerias.ofertas():
        parcerias.marcar_saida(slug, antigo)
    assert parcerias.escolher() in parcerias.ofertas()


def test_resposta_so_aparece_quando_o_assunto_casa(monkeypatch):
    Guarda(monkeypatch)
    assert parcerias.resposta("qual a melhor vpn pra wifi publico")
    assert parcerias.resposta("me manda o link do metodo") is None


def test_roteiros_tem_oferta_que_existe(monkeypatch):
    Guarda(monkeypatch)
    for roteiro in parcerias.roteiros():
        assert roteiro["slug"] in parcerias.OFERTAS
        assert roteiro["gancho"] and roteiro["corpo"] and roteiro["fecho"]
