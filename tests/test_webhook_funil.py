"""Funil de comentário: gancho público + direct + adoção, sem duplicar."""
import pathlib
import types

from novo import webhook

LEGENDA = "O direito está escrito. Comenta a palavra FORMA que eu te mando o resto no direct."


def _payload():
    return {"entry": [{"changes": [{"field": "comments", "value": {
        "id": "c1", "text": "Forma",
        "from": {"username": "manoel.teste", "id": "999"},
        "media": {"id": "m1"}}}]}]}


class FilaFalsa:
    def __init__(self):
        self.vistos = []

    def _ler_objeto(self, nome, caminho):
        return list(self.vistos)

    def _gravar_objeto(self, nome, caminho, dados):
        self.vistos = list(dados)

    def publicados(self):
        return [{"legenda": LEGENDA, "recibos": {"instagram": "m1"}}]


def _atendente():
    cfg = types.SimpleNamespace(
        data_dir=pathlib.Path("/tmp"), dry_run=True,
        ig_id="111", ig_token="x", graph_url="https://graph.invalid")
    registro = types.SimpleNamespace(gravar=lambda *a: None)
    return webhook.Atendente(cfg, FilaFalsa(), registro)


def test_funil_tem_gancho_direct_pergunta_e_adocao():
    publico, direct = webhook.montar_funil(
        {"id": "c1", "autor": "manoel.teste"}, "FORMA", LEGENDA)
    # público: pergunta do tema + seguir + chamar no direct, sem venda
    assert "@manoel.teste" in publico and "direct" in publico
    assert "?" in publico and "Segue" in publico
    assert "http" not in publico and "R$" not in publico
    assert "Manoel" in direct and "FORMA" in direct
    assert "?" in direct and "adotado" in direct
    assert "Responde ADOTA" in direct
    assert "pesquisa inteira" not in direct


def test_atender_so_publico_direct_so_quando_chamar():
    # Regra 26/12/2026: direct com oferta não sai sozinho.
    atendente = _atendente()
    assert atendente.atender(_payload()) == ["c1"]
    assert atendente.fila.vistos[0]["etapas"] == ["publico"]
    # Mesmo comentário de novo: nada repete, sem spam.
    assert atendente.atender(_payload()) == []
    assert len(atendente.fila.vistos) == 1


def test_publico_pergunta_da_serie_todas_as_series():
    for palavra in list(webhook.FUNIL):
        publico, _ = webhook.montar_funil(
            {"id": "c1", "autor": "a"}, palavra)
        # incógnita nova da série, nunca a pergunta fixa repetida
        assert "?" in publico
        assert "Segue" in publico and "direct" in publico
        assert "http" not in publico and "R$" not in publico


LEGENDA_METODO = "Tu já ficou sem resposta com a prova na mão? Comenta MÉTODO que eu te conto como funciona."


def test_metodo_reconhece_com_e_sem_acento_e_caixa():
    for texto in ("MÉTODO", "metodo", "Método!", "quero o MÉTODO"):
        assert webhook.casou_cta(texto, LEGENDA_METODO) == "METODO", texto
    assert webhook.palavra_do_cta(LEGENDA_METODO) == "METODO"


def test_metodo_publico_instiga_e_direct_leva_link_sem_adocao():
    publico, direct = webhook.montar_funil(
        {"id": "c9", "autor": "fulana"}, "METODO", LEGENDA_METODO)
    assert "direct" in publico and "?" in publico
    assert "http" not in publico and "R$" not in publico
    assert "https://pracinha.online/metodo" in direct
    assert "R$ 49,99" in direct and "ADOTA" not in direct


def test_palavras_fixas_das_series():
    # Pauta única: toda série ativa fecha em MUNDO.
    assert set(webhook.PALAVRAS_SERIE.values()) == {"MUNDO"}
    assert "kids" not in webhook.PALAVRAS_SERIE
    for palavra in webhook.PALAVRAS_SERIE.values():
        assert palavra in webhook.FUNIL
        publico, direct = webhook.montar_funil(
            {"id": "cx", "autor": "a"}, palavra)
        assert "direct" in publico and "?" in direct
    assert "ADOTA" in webhook.FUNIL  # adoção mantém palavra própria


def test_palavra_comum_em_frase_nao_dispara_sozinha():
    assert webhook.casou_cta("amo o brasil", "") == ""
    assert webhook.casou_cta("BRASIL", "") == "BRASIL"
    assert webhook.casou_cta("guerra é triste", "") == ""


def test_incognita_coerente_com_episodio_e_serie():
    # Incógnita NOVA do tema: nunca repete a pergunta da legenda.
    legenda = ("Ada Lovelace viu o programa\n\nEla enxergou o que "
               "quase ninguém viu. Se ela viu o futuro no papel, "
               "quanta gente boa está sendo ignorada hoje por "
               "falta de carimbo? Comenta a palavra CODIGO que "
               "eu te mando o resto no direct.")
    publico, _ = webhook.montar_funil(
        {"id": "c2", "autor": "fulana"}, "MUNDO", legenda)
    assert "ignorada hoje" not in publico
    assert "Ada Lovelace" in publico
    assert "pesquisar comigo" in publico and "direct" in publico
    assert "http" not in publico and "R$" not in publico
    # Sem pergunta na legenda: gatilho próprio de cada série.
    gatilhos = {webhook.incognita(f"Tema X\n\ncorpo.", p)
                for p in ("BRASIL", "PERSONAGENS", "GUERRA",
                          "CIENCIA", "MAQUINAS", "METODO", "MUNDO")}
    assert len(gatilhos) == 7
    assert all("Tema X" in g and g.endswith("?") for g in gatilhos)
