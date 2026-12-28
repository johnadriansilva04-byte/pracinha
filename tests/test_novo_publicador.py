"""Publicação parcial: o dono fica sabendo o que saiu e o que faltou."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from novo import aviso, publicador as publicador_mod  # noqa: E402
from novo.publicador import Publicador  # noqa: E402


class Cfg:
    ig_id = "1784"
    ig_token = "token-ig"
    fb_page_id = "1010"
    page_token = "token-pagina"
    dry_run = False


class FilaFalsa:
    def __init__(self, item):
        self.item = dict(item)
        self.campos = []

    def publicados(self):
        return []

    def banidos(self):
        return []

    def atualizar(self, item_id, **campos):
        self.item.update(campos)
        self.campos.append(campos)
        return dict(self.item)

    def marcar_publicado(self, item):
        self.publicado = dict(item)

    def registrar_bloqueio(self, item, motivos):
        return [], 1

    def marcar_barrado(self, item, motivos):
        pass


class Registro:
    def __init__(self):
        self.linhas = []

    def gravar(self, *args):
        self.linhas.append(args)


def _item(**kw):
    base = {"id": "brasil-2026-12-22-0700", "serie": "brasil",
            "tema": "Belo Horizonte, parte 2",
            "legenda": "Belo Horizonte, parte 2\n\nroteiro\n\n#brasil",
            "imagem": "https://exemplo/novo-brasil-2.mp4",
            "filme": "BeloHorizonte1949", "quando": "2026-12-22T07:00:00-03:00",
            "conferencia": {"itens": {"filme_do_tema": True,
                                      "sem_cartao_texto": True,
                                      "abertura_filme_movimento": True,
                                      "trechos_melhores_aprovados": True,
                                      "audio_estereo_48k": True,
                                      "filme_movimento_real": True,
                                      "audio_lufs_-14_aprox": True,
                                      "sem_chiado": True,
                                      "sem_marca_fonte": True,
                                      "sem_congelamento": True,
                                      "capa_do_video": True},
                            "fracao_cartao": 0.0,
                            "abertura": {"aprovada": True}},
            "status": "fila"}
    return {**base, **kw}


def _publicador(monkeypatch, fila):
    monkeypatch.setattr(publicador_mod.youtube, "autorizado", lambda: True)
    return Publicador(Cfg(), fila, Registro())


def test_canal_que_falhou_nao_cala_o_aviso(monkeypatch):
    monkeypatch.setenv("TELEGRAM_TOKEN", "token-de-teste")
    monkeypatch.setenv("TELEGRAM_DONO", "123")
    enviados = []
    monkeypatch.setattr(aviso, "_enviar",
                        lambda texto: enviados.append(texto) or "55")
    fila = FilaFalsa(_item())
    pub = _publicador(monkeypatch, fila)
    monkeypatch.setattr(pub, "_instagram", lambda item: "ig-1")
    monkeypatch.setattr(pub, "_pagina", lambda item: "fb-1")
    monkeypatch.setattr(pub, "_youtube",
                        lambda item: (_ for _ in ()).throw(
                            RuntimeError("Broken pipe")))

    assert pub.publicar_item(_item()) is False
    assert len(enviados) == 1
    texto = enviados[0]
    # O Facebook subiu e a mensagem tem que dizer isso, com nome de gente.
    assert "Instagram" in texto and "Facebook" in texto
    assert "YouTube" in texto and "Faltou" in texto
    assert fila.item["aviso_parcial"] == "55"


def test_parcial_nao_repete_em_cada_ciclo(monkeypatch):
    monkeypatch.setenv("TELEGRAM_TOKEN", "token-de-teste")
    monkeypatch.setenv("TELEGRAM_DONO", "123")
    enviados = []
    monkeypatch.setattr(aviso, "_enviar",
                        lambda texto: enviados.append(texto) or "56")
    fila = FilaFalsa(_item(aviso_parcial="55"))
    pub = _publicador(monkeypatch, fila)
    monkeypatch.setattr(pub, "_instagram", lambda item: "ig-1")
    monkeypatch.setattr(pub, "_pagina", lambda item: "fb-1")
    monkeypatch.setattr(pub, "_youtube",
                        lambda item: (_ for _ in ()).throw(
                            RuntimeError("Broken pipe")))

    assert pub.publicar_item(_item(aviso_parcial="55")) is False
    assert enviados == []


def test_todos_os_canais_falhando_nao_passa_calado(monkeypatch):
    """Antes: nenhum canal aceitou e o dono não recebia nada."""
    avisados = []
    monkeypatch.setattr(aviso, "avisar_falha",
                        lambda etapa, chave, motivo: avisados.append(
                            (etapa, str(chave), str(motivo))) or ("1", ""))
    fila = FilaFalsa(_item(id="x"))
    pub = Publicador(Cfg(), fila, Registro())

    def bug(_item):
        raise RuntimeError("instagram recusou: HTTP 500")

    monkeypatch.setattr(pub, "_instagram", bug)
    monkeypatch.setattr(pub, "_pagina", bug)

    assert pub.publicar_item(dict(fila.item)) is False
    assert avisados and avisados[0][0] == "publicar"
    assert "HTTP 500" in avisados[0][2]


def test_item_que_estoura_avisa_e_nao_segura_os_outros(monkeypatch):
    avisados = []
    monkeypatch.setattr(aviso, "avisar_falha",
                        lambda etapa, chave, motivo: avisados.append(
                            (etapa, str(chave), str(motivo))) or ("1", ""))

    class FilaDois(FilaFalsa):
        def devidos(self, agora):
            return [{"id": "quebrado"}, {"id": "bom"}]

    fila = FilaDois({"id": "bom"})
    pub = Publicador(Cfg(), fila, Registro())
    monkeypatch.setattr(pub, "publicar_item",
                        lambda item: (_ for _ in ()).throw(RuntimeError("boom"))
                        if item["id"] == "quebrado" else True)

    assert pub.publicar_devidos() == ["bom"]
    assert avisados == [("publicar", "quebrado", "boom")]
