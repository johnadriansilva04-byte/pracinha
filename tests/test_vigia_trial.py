"""Vigia do trial: soma IG+FB, limiar 1.000, uma vez só."""
from datetime import datetime, timedelta

from novo import grade, vigia_trial


class Cfg:
    ig_token = "token"
    graph_url = "https://graph.example/v27.0"
    fb_page_id = "pagina1"
    page_token = "token-pagina"
    posts_bucket = "docs"
    dry_run = False


class Registro:
    def gravar(self, *args):
        pass


class FilaFake:
    def __init__(self, item):
        self.item = item

    def publicados(self):
        return [self.item]

    def itens(self):
        return []


def _item(publicado_horas_atras=10):
    quando = datetime.now(grade.FUSO) - timedelta(
        hours=publicado_horas_atras)
    return {"id": "mundo-2027-01-03-1130", "trial_reel": True,
            "trial_status": "confirmado",
            "publicado_em": quando.isoformat(timespec="seconds"),
            "recibos": {"instagram": "media1", "pagina": "fb1",
                        "youtube": "yt1"}}


def _vigia(monkeypatch, item, views_ig, views_fb, compartilhado=False,
           curtidas=0, comentarios=0):
    vigia = vigia_trial.VigiaTrial(Cfg(), FilaFake(item), Registro())
    estado = {}
    monkeypatch.setattr(vigia, "_ler", lambda: estado)
    monkeypatch.setattr(vigia, "_gravar",
                        lambda dados: estado.update(dados))
    avisos = []
    monkeypatch.setattr(vigia_trial.aviso, "avisar_trial_pronto",
                        lambda reg: avisos.append(("pronto", reg["chave"]))
                        or ("ok", ""))
    monkeypatch.setattr(vigia_trial.aviso, "avisar_trial_graduado",
                        lambda reg: avisos.append(("graduado", reg["chave"]))
                        or ("ok", ""))

    def get(url, params, teto=30):
        if url.endswith("/insights"):
            return {"data": [{"name": "views",
                              "values": [{"value": views_ig}]}]}
        if url.endswith("/video_insights"):
            return {"data": [{"name": "total_video_views",
                              "values": [{"value": views_fb}]}]}
        if "likes.summary" in str(params.get("fields") or ""):
            return {"likes": {"summary": {"total_count": 0}},
                    "comments": {"summary": {"total_count": 0}}}
        return {"permalink": "https://instagram.example/r/1",
                "is_shared_to_feed": compartilhado,
                "like_count": curtidas, "comments_count": comentarios}

    monkeypatch.setattr(vigia_trial, "_get", get)
    return vigia, estado, avisos


def test_soma_ig_fb_bate_1000_avisa_uma_vez(monkeypatch):
    vigia, estado, avisos = _vigia(monkeypatch, _item(), 600, 450)
    vigia.tick()
    reg = estado["mundo-2027-01-03-1130"]
    assert reg["views_total"] == 1050
    assert reg["status"] == "pronto_pra_compartilhar"
    assert avisos == [("pronto", "mundo-2027-01-03-1130")]
    # Segunda volta dentro da janela: nem consulta, nem avisa de novo.
    vigia.tick()
    assert len(avisos) == 1


def test_graduado_registra_e_para(monkeypatch):
    vigia, estado, avisos = _vigia(
        monkeypatch, _item(), 800, 300, compartilhado=True)
    vigia.tick()
    reg = estado["mundo-2027-01-03-1130"]
    assert reg["status"] == "graduado" and reg["graduado_em"]
    assert avisos == [("graduado", "mundo-2027-01-03-1130")]


def test_72h_sem_limiar_expira_sem_aviso(monkeypatch):
    vigia, estado, avisos = _vigia(
        monkeypatch, _item(publicado_horas_atras=80), 100, 50)
    vigia.tick()
    reg = estado["mundo-2027-01-03-1130"]
    assert reg["status"] == "expirado"
    assert reg["views_24h"] == 150
    assert avisos == []


def test_erro_de_leitura_nao_duplica_nem_pinga(monkeypatch):
    vigia, estado, avisos = _vigia(monkeypatch, _item(), 0, 0)
    monkeypatch.setattr(
        vigia_trial, "_get",
        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("HTTP 500")))
    vigia.tick()
    reg = estado["mundo-2027-01-03-1130"]
    assert reg["status"] == "acompanhando"
    assert "HTTP 500" in reg["ultimo_erro"]
    assert avisos == []


def test_limiar_dinamico_comentario_cai_pra_500(monkeypatch):
    vigia, estado, avisos = _vigia(monkeypatch, _item(), 300, 250,
                                   comentarios=1)
    vigia.tick()
    reg = estado["mundo-2027-01-03-1130"]
    assert reg["limiar_views"] == 500
    assert reg["status"] == "pronto_pra_compartilhar"


def test_limiar_dinamico_curtidas(monkeypatch):
    from novo import trial
    assert trial.limiar_dinamico(0, 0) == 1000
    assert trial.limiar_dinamico(5, 0) == 800
    assert trial.limiar_dinamico(10, 0) == 500
    assert trial.limiar_dinamico(10, 3) == 500  # não empilha abaixo
    vigia, estado, avisos = _vigia(monkeypatch, _item(), 500, 350,
                                   curtidas=5)
    vigia.tick()
    reg = estado["mundo-2027-01-03-1130"]
    assert reg["limiar_views"] == 800
    assert reg["status"] == "pronto_pra_compartilhar"
