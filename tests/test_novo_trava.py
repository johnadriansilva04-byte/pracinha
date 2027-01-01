"""Trava antes de publicar: torto barra com motivo, limpo passa."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from novo import trava
from novo.config import Config
from novo.fila import Fila
from novo.publicador import Publicador
from novo.registro import Registro

CONF_OK = {"itens": {"filme_do_tema": True, "sem_cartao_texto": True,
                     "abertura_filme_movimento": True,
                     "trechos_melhores_aprovados": True,
                     "audio_estereo_48k": True, "filme_movimento_real": True,
                     "audio_lufs_-14_aprox": True, "sem_chiado": True,
                     "sem_marca_fonte": True, "sem_congelamento": True,
                     "capa_do_video": True, "vinheta_mundo": True},
           "fracao_cartao": 0.0, "abertura": {"aprovada": True}}


def item(**kw):
    base = {"id": "brasil-2026-12-22-0700",
            "chave_idempotencia": "brasil-2026-12-22-0700",
            "serie": "brasil", "quando": "2026-12-22T07:00:00-03:00",
            "tema": "Belo Horizonte, parte 2",
            "legenda": "Belo Horizonte, parte 2\n\nVocê sabe o que aconteceu? Estamos no mesmo mundo? Segue aqui e comenta a palavra MUNDO\n\n#brasil",
            "imagem": "https://exemplo/novo-brasil-2.mp4",
            "filme": "BeloHorizonte1949", "conferencia": CONF_OK,
            "status": "fila"}
    return {**base, **kw}


def test_limpo_passa():
    assert trava.conferir(item(), [], ["BrazilSo1948"]) == []


def test_descricao_trocada_barra():
    # Caso real 19/12: descricao velha nao e a do episodio.
    torto = item(tema="Cinema de arquivo",
                 legenda="Episodio 11 do Cinema. Brazil 4 Part 2 (1948)")
    motivos = trava.conferir(torto, [], [])
    assert any("descricao trocada" in m for m in motivos)


def test_banido_apos_reset_barra():
    # Fila/publicados zerados no reset; registro de banidos fica.
    torto = item(filme="BrazilSo1948")
    motivos = trava.conferir(torto, [], ["BrazilSo1948"])
    assert any("material banido" in m for m in motivos)


def test_repetido_e_sequencia():
    pub = [item(id="brasil-2026-12-21-0700",
                chave_idempotencia="brasil-2026-12-21-0700",
                tema="Belo Horizonte, parte 1",
                legenda="Belo Horizonte, parte 1\n\nx",
                imagem="https://exemplo/novo-brasil-1.mp4")]
    # Parte 2, mesmo filme, tema novo: nao e repeticao.
    assert trava.conferir(item(), pub, []) == []
    # Mesmo video de novo: repetido.
    motivos = trava.conferir(
        item(imagem="https://exemplo/novo-brasil-1.mp4"), pub, [])
    assert any("repetido" in m for m in motivos)


def test_abertura_solida_e_fora_do_tema_barram():
    conf = {"itens": {**CONF_OK["itens"],
                      "abertura_filme_movimento": False,
                      "filme_do_tema": False},
            "fracao_cartao": 1.0, "abertura": {"aprovada": False}}
    motivos = trava.conferir(item(conferencia=conf), [], [])
    assert any("abertura_filme_movimento" in m for m in motivos)
    assert any("filme_do_tema" in m for m in motivos)


def test_motor_sem_conferencia_barra():
    motivos = trava.conferir(item(conferencia={}), [], [])
    assert any("sem conferencia" in m for m in motivos)


def _fila(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DRY_RUN", "1")
    for nome in ("SUPABASE_URL", "SUPABASE_KEY", "TELEGRAM_TOKEN",
                 "TELEGRAM_DONO"):
        monkeypatch.delenv(nome, raising=False)
    cfg = Config()
    return cfg, Fila(cfg, Registro(cfg.data_dir))


def test_publicador_barra_sem_publicar_e_registra(tmp_path, monkeypatch):
    cfg, fila = _fila(tmp_path, monkeypatch)
    episodio = {"chave": "cinema-2026-12-19-1500", "serie": "cinema",
                "quando": "2026-12-19T15:00:00-03:00",
                "video": "https://exemplo/motor-aranha.mp4", "capa": "",
                "legenda": "Episodio 10. Brazil: South American Medley",
                "tema": "Aranhas do INCE", "duracao_s": 31,
                "filme": "BrazilSo1948", "conferencia": CONF_OK}
    # Registro de banidos local (cofre desligado no teste).
    fila.banidos_arquivo.write_text('{"ids": ["BrazilSo1948"]}')
    assert fila.enfileirar(episodio)
    # Filme/conferencia preservados na fila pra trava conferir.
    guardado = fila.prontos()[0]
    assert guardado["filme"] == "BrazilSo1948"
    assert guardado["conferencia"] == CONF_OK
    pub = Publicador(cfg, fila, Registro(cfg.data_dir))
    assert pub.publicar_item(guardado) is False
    assert fila.prontos() == []          # nao publica, vaga segurada
    assert fila.publicados() == []
    bloqueios = fila.bloqueios()
    assert len(bloqueios) == 1
    assert any("banido" in m for m in bloqueios[0]["motivos"])
    assert any("descricao trocada" in m for m in bloqueios[0]["motivos"])
    # Refeito da mesma vaga substitui o barrado, sem duplicar id.
    episodio["filme"] = "FilmeLimpo1949"
    episodio["legenda"] = "Aranhas do INCE\n\nroteiro"
    assert fila.enfileirar(episodio)
    assert [i["id"] for i in fila.itens()] == [episodio["chave"]]
    assert pub.publicar_item(fila.prontos()[0]) is True  # dry-run limpo


def test_legenda_valida_reescrita_passa():
    # Comercial ebook 21/12/2026: tema nao literal, legenda do dono
    # com as mesmas palavras fora de ordem. Nao pode barrar.
    ep = item(serie="comercial", filme="", formato="comercial",
              conferencia={"formato": "comercial", "itens": {
                  "audio_estereo_48k": True,
                  "filme_movimento_real": True,
                  "audio_lufs_-14_aprox": True, "sem_chiado": True,
                  "sem_marca_fonte": True, "sem_congelamento": True,
                  "capa_do_video": True, "vinheta_mundo": True}},
              tema="Ebook Método Pracinha — R$ 49,99 — Dr. John A.",
              legenda=("Um papel pode te calar... É isso que o Método "
                       "Pracinha, ebook do Dr. John A., ensina. "
                       "R$ 49,99. Segue aqui e comenta a palavra MUNDO."))
    assert trava.conferir(ep, [], []) == []


def test_bloqueio_sem_registro_no_cofre_nao_derruba(tmp_path, monkeypatch):
    # trava-bloqueios.json ausente no cofre dava HTTP 400 e derrubava
    # a volta inteira, segurando 15h/18h/20h (21/12/2026).
    cfg, fila = _fila(tmp_path, monkeypatch)
    episodio = {"chave": "cinema-2026-12-19-1500", "serie": "cinema",
                "quando": "2026-12-19T15:00:00-03:00",
                "video": "https://exemplo/motor-aranha.mp4", "capa": "",
                "legenda": "Episodio 10. Brazil: South American Medley",
                "tema": "Aranhas do INCE", "duracao_s": 31,
                "filme": "BrazilSo1948", "conferencia": CONF_OK}
    assert fila.enfileirar(episodio)

    def explode(item_, motivos):
        raise RuntimeError("cofre ilegivel (trava-bloqueios.json): 400")
    monkeypatch.setattr(fila, "registrar_bloqueio", explode)
    pub = Publicador(cfg, fila, Registro(cfg.data_dir))
    # Nao levanta, nao publica o torto, vaga segurada como barrado.
    assert pub.publicar_item(fila.prontos()[0]) is False
    assert fila.publicados() == []
    assert fila.prontos() == []
