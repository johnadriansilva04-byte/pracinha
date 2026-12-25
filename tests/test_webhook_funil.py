"""Funil de comentário: gancho público + direct + adoção, sem duplicar."""
import importlib.util
import pathlib
import types

_caminho = pathlib.Path(__file__).resolve().parents[1] / "novo" / "webhook.py"
_spec = importlib.util.spec_from_file_location("webhook_funil", _caminho)
webhook = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(webhook)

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
    assert "@manoel.teste" in publico and "direct" in publico
    assert "Manoel" in direct and "FORMA" in direct
    assert "?" in direct and "adotado" in direct
    assert "Responde ADOTA" in direct
    assert "pesquisa inteira" not in direct


def test_atender_duas_etapas_uma_vez_so():
    atendente = _atendente()
    assert atendente.atender(_payload()) == ["c1"]
    assert atendente.fila.vistos[0]["etapas"] == ["direct", "publico"]
    # Mesmo comentário de novo: nada repete, sem spam.
    assert atendente.atender(_payload()) == []
    assert len(atendente.fila.vistos) == 1


def test_gancho_varia_sem_frase_pronta():
    ganchos = {
        webhook.montar_funil({"id": f"c{i}", "autor": "a"}, "FORMA")[0]
        for i in range(12)}
    assert len(ganchos) > 1


LEGENDA_METODO = "Tu já ficou sem resposta com a prova na mão? Comenta MÉTODO que eu te conto como funciona."


def test_metodo_reconhece_com_e_sem_acento_e_caixa():
    for texto in ("MÉTODO", "metodo", "Método!", "quero o MÉTODO"):
        assert webhook.casou_cta(texto, LEGENDA_METODO) == "METODO", texto
    assert webhook.palavra_do_cta(LEGENDA_METODO) == "METODO"


def test_metodo_publico_instiga_e_direct_leva_link_sem_adocao():
    publico, direct = webhook.montar_funil(
        {"id": "c9", "autor": "fulana"}, "METODO", LEGENDA_METODO)
    assert "direct" in publico
    assert "https://pracinha.online/metodo" in direct
    assert "R$ 49,99" in direct and "ADOTA" not in direct


def test_palavras_fixas_das_series():
    assert webhook.PALAVRAS_SERIE == {
        "personagens": "PERSONAGENS", "maquinas": "MAQUINAS",
        "brasil": "BRASIL", "guerra": "GUERRA",
        "comercial": "METODO", "memes": "MEME", "leis": "LEI",
        "ciencia": "CIENCIA"}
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
