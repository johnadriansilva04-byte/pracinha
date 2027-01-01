"""Regressao 29/12/2026: remanejamento/duplicacao da grade.

- Personagens 6h30 nao publicou e foi empurrado pra 01/01
  deslocando o Landell: vaga passada pronta remapeava em
  silencio na leitura da fila, antes do publicador ver o devido.
- Comercial mesmo video em 31/12 e 02/01; Cuba duplicata 11/01:
  dedupe era so por vaga ocupada/chave da vaga, nao por
  tema/video/chave original (Lei 1), e o lote do remapear_item
  resetava quando a copia tinha o mesmo id.
"""
import json
from datetime import datetime, timedelta

import pytest

from novo import grade
from novo.fila import Fila
import novo.programados as np

AGORA = datetime(2026, 12, 29, 10, 0, tzinfo=grade.FUSO)


def _item(serie, quando, status="fila", **kw):
    item = {"id": grade.chave_episodio(serie, quando), "serie": serie,
            "quando": quando, "status": status,
            "chave_idempotencia": grade.chave_episodio(serie, quando)}
    item.update(kw)
    return item


def test_vaga_passada_perdida_apaga_nao_remapeia():
    # Ordem do dono 29/12: apague tudo, so uma fila limpa.
    # Vaga perdida nao publica atrasado nem remapeia: some.
    item = _item("personagens", "2026-12-29T06:30:00-03:00",
                 tema="Oswaldo Cruz")
    itens = [item]
    assert grade.remapear(itens, AGORA, grade.STATUS_VIVOS) == 1
    assert itens == []


def test_passado_nao_desloca_episodio_da_vaga_futura():
    passado = _item("personagens", "2026-12-29T06:30:00-03:00",
                    tema="Oswaldo Cruz")
    landell = _item("personagens", "2027-01-01T06:30:00-03:00",
                    status="pronto", tema="Landell de Moura")
    itens = [passado, landell]
    assert grade.remapear(itens, AGORA, grade.STATUS_VIVOS) == 1
    assert itens == [landell]
    assert landell["quando"] == "2027-01-01T06:30:00-03:00"
    assert landell["status"] == "pronto"


def test_comercial_mesmo_video_nao_duplica_vaga_futura():
    a = _item("comercial", "2026-12-31T11:30:00-03:00",
              tema="Comercial Pracinha",
              imagem="https://x.test/comercial.mp4")
    b = _item("comercial", "2027-01-02T11:30:00-03:00",
              tema="Comercial Pracinha",
              imagem="https://x.test/comercial.mp4?token=outro")
    itens = [a, b]
    assert grade.remapear(itens, AGORA, grade.STATUS_VIVOS) == 1
    assert a["status"] == "fila"
    assert itens == [a]  # copia apagada da fila
    # Idempotente: segunda passada nao mexe.
    assert grade.remapear(itens, AGORA, grade.STATUS_VIVOS) == 0
    assert len(itens) == 1


def test_mesmo_tema_roteiro_nao_duplica_cuba():
    a = _item("guerra", "2026-12-30T19:30:00-03:00", status="pronto",
              roteiro={"tema": "Cuba sob ataque"})
    b = _item("guerra", "2027-01-11T19:30:00-03:00", status="pronto",
              roteiro={"tema": "Cuba sob ataque"})
    itens = [a, b]
    grade.remapear(itens, AGORA, grade.STATUS_VIVOS)
    assert itens == [a]


def test_copia_mesmo_id_nao_reseta_lote_nem_ganha_vaga():
    grade._lote.update(quando=0.0, itens=[], objetos=set())
    a = _item("comercial", "2026-12-31T11:30:00-03:00",
              tema="Oferta X", imagem="https://x.test/x.mp4")
    b = dict(a)  # copia com o mesmo id/chave/video
    assert not any(grade.remapear_item(i, AGORA) for i in [a, b])
    assert a["status"] == "fila"
    # remapear_item e lote interno: copia sai do lote, nao ganha vaga
    assert b not in grade._lote["itens"]


def test_futuro_fora_da_vaga_migra_so_pra_predestinada():
    ciencia = _item("ciencia", "2027-01-06T08:00:00-03:00",
                    status="pronto", tema="Radioatividade")
    kids = _item("kids", "2026-12-30T19:30:00-03:00",
                 status="pronto", tema="Desenho antigo")
    itens = [ciencia, kids]
    grade.remapear(itens, AGORA, grade.STATUS_VIVOS)
    assert ciencia["quando"][:16] == "2027-01-06T06:30"
    assert itens == [ciencia]  # Kids cancelado sai, sem vaga nova
    assert ciencia["chave_original"] == "ciencia-2027-01-06-0800"


def test_validar_vaga_futura_erro_real_sem_remapear():
    # Personagens nao disputa 11h30 nem o dia do Brasil.
    with pytest.raises(ValueError):
        grade.validar_vaga_futura(
            "personagens", "2026-12-30T11:30:00-03:00", AGORA)
    with pytest.raises(ValueError):
        grade.validar_vaga_futura(
            "personagens", "2026-12-30T06:30:00-03:00", AGORA)
    # Correta futura e urgente/passada devida entram.
    grade.validar_vaga_futura(
        "personagens", "2027-01-01T06:30:00-03:00", AGORA)
    grade.validar_vaga_futura(
        "guerra", "2026-12-29T09:00:00-03:00", AGORA)


class _Reg:
    def gravar(self, *a, **k):
        pass


class _CfgFila:
    def __init__(self, data_dir):
        self.data_dir = data_dir
        self.posts_objeto = "fila-posts.json"
        self.publicados_objeto = "posts-publicados.json"
        self.posts_bucket = "docs"
        self.supabase_url = ""
        self.supabase_key = ""

    @property
    def cofre_ligado(self):
        return False


def _episodio(quando, tema="Oswaldo Cruz", video="https://x.test/o.mp4",
              serie="personagens"):
    return {"chave": grade.chave_episodio(serie, quando),
            "serie": serie, "quando": quando, "tema": tema,
            "video": video, "legenda": tema, "capa": ""}


def test_enfileirar_mesmo_tema_ou_video_ja_publicado_nao_entra(tmp_path):
    fila = Fila(_CfgFila(tmp_path), _Reg())
    publicado = _item("personagens", "2026-12-29T06:30:00-03:00",
                      status="publicado", tema="Oswaldo Cruz",
                      imagem="https://x.test/o.mp4")
    fila.publicados_arquivo.write_text(json.dumps([publicado]))
    # Mesmo tema/video em vaga futura nova: nao duplica.
    assert fila.enfileirar(
        _episodio("2027-01-01T06:30:00-03:00")) is False
    assert fila.itens() == []
    # Tema e video novos na vaga predestinada entram.
    assert fila.enfileirar(_episodio(
        "2027-01-01T06:30:00-03:00", tema="Landell de Moura",
        video="https://x.test/l.mp4")) is True


def test_enfileirar_futuro_fora_da_vaga_e_erro(tmp_path):
    fila = Fila(_CfgFila(tmp_path), _Reg())
    futuro = (datetime.now(grade.FUSO) + timedelta(days=2)).replace(
        hour=11, minute=30, second=0, microsecond=0)
    with pytest.raises(ValueError):
        fila.enfileirar(_episodio(futuro.isoformat()))


def test_devidos_inclui_atrasado_e_exclui_duplicado(tmp_path):
    fila = Fila(_CfgFila(tmp_path), _Reg())
    atrasado = _item("personagens", "2026-12-29T06:30:00-03:00",
                     tema="Oswaldo Cruz")
    duplicado = _item("comercial", "2026-12-29T11:30:00-03:00",
                      status="duplicado", tema="Oferta X")
    fila.arquivo.write_text(json.dumps([atrasado, duplicado]))
    devidos = fila.devidos(datetime(2026, 12, 29, 12, 0,
                                    tzinfo=grade.FUSO))
    assert [i["id"] for i in devidos] == [atrasado["id"]]


def _roteiro(tema="Cuba sob ataque"):
    texto = ("A cidade acordou filmada em preto e branco e ninguém "
             "imaginava o tamanho que ela teria depois. " * 6
             + "Qual rua dessa época tu reconheceria hoje? "
               "Comenta a palavra GUERRA que eu te mando o resto.")
    return {"tema": tema, "roteiro": texto, "busca": ["cuba"],
            "termos": ["cuba"], "cenas": [{"visual": "paisagem"}]}


def test_programado_mesmo_tema_outra_vaga_nao_duplica(monkeypatch):
    itens = []
    monkeypatch.setattr(np.cofre, "ler", lambda *a, **k: list(itens))
    monkeypatch.setattr(
        np.cofre, "gravar",
        lambda c, o, d: itens.clear() or itens.extend(d) or True)

    class Cfg:
        posts_bucket = "docs"

    mgr = np.Programados(Cfg(), _Reg(), produzir=lambda *a, **k: {})
    vagas = [v for v in grade.vagas(datetime.now(grade.FUSO), dias=14)
             if v["serie"] == "guerra"]
    item, novo = mgr.adicionar("guerra", vagas[0]["quando"], _roteiro())
    assert novo
    dono, novo2 = mgr.adicionar("guerra", vagas[1]["quando"], _roteiro())
    assert not novo2 and dono["id"] == item["id"] and len(itens) == 1
    # Futura fora da vaga predestinada: erro real, nao remapeia.
    fora = (datetime.now(grade.FUSO) + timedelta(days=2)).replace(
        hour=11, minute=30, second=0, microsecond=0)
    with pytest.raises(ValueError):
        mgr.adicionar("guerra", fora.isoformat(),
                      _roteiro("Outro tema de guerra"))


def test_vaga_predestinada_ocupada_nao_remapeia():
    item = _item("maquinas", "2026-12-29T19:30:00-03:00",
                 status="pronto", tema="Voz das Maquinas")
    itens = [item]
    grade.remapear(itens, datetime(2026, 12, 29, 18, 0,
                                    tzinfo=grade.FUSO),
                   grade.STATUS_VIVOS,
                   ocupados=["2026-12-29T19:30:00-03:00"])
    assert itens == []  # copia apagada, sem remapear


def test_produzido_barrado_refaz_mesma_vaga(monkeypatch):
    itens = [{"id": "comercial-2026-12-29-1130",
              "serie": "comercial",
              "quando": "2026-12-29T11:30:00-03:00",
              "status": "produzido", "tentativas": 0,
              "roteiro": {"tema": "Missao do dia"}}]
    monkeypatch.setattr(np.cofre, "ler", lambda *a, **k: list(itens))
    monkeypatch.setattr(
        np.cofre, "gravar",
        lambda c, o, d: itens.clear() or itens.extend(d) or True)

    class Cfg:
        posts_bucket = "docs"

    class FilaFake:
        def itens(self):
            return [{"id": "comercial-2026-12-29-1130",
                     "serie": "comercial",
                     "quando": "2026-12-29T11:30:00-03:00",
                     "status": "barrado"}]

        def publicados(self):
            return []

    feitos = []
    mgr = np.Programados(
        Cfg(), _Reg(), fila=FilaFake(),
        produzir=lambda serie, quando, roteiro, cfg=None:
        feitos.append((serie, quando)) or {"chave": "x"})
    assert len(mgr.tick(datetime(2026, 12, 29, 18, 0,
                                 tzinfo=grade.FUSO))) == 1
    assert feitos == [("comercial", "2026-12-29T11:30:00-03:00")]
    assert itens[0]["quando"] == "2026-12-29T11:30:00-03:00"
