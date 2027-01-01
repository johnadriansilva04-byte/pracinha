"""Regressão 01/01/2027: grade vazia com motor livre.

- producao_auto false (padrão antigo "0") com roteiros só futuros:
  vaga de hoje vazia, tick pausado na janela de 24h, motor livre.
- Episódio torto em estoque só barrava na vaga; barrado/produzido
  era apagado na leitura seguinte e o roteiro nunca refazia a
  mesma vaga — nem dentro da janela de publicação.
- Publicador tem laço próprio: confere o próximo episódio antes
  da vaga (mesma trava), pra dar tempo de refazer limpo.
"""
from datetime import datetime, timedelta

from novo import grade
from novo.cerebro import Cerebro
from novo.config import Config
import novo.programados as np
from novo.publicador import Publicador


class _Reg:
    def gravar(self, *a, **k):
        pass


def _proxima_vaga(serie="maquinas"):
    agora = datetime.now(grade.FUSO)
    vagas = [v for v in grade.vagas(agora, dias=14)
             if v["serie"] == serie]
    return datetime.fromisoformat(vagas[0]["quando"])


# --- producao_auto: padrão ligado, desligar é explícito ---

def test_producao_auto_padrao_ligado(monkeypatch):
    monkeypatch.delenv("PRODUCAO_AUTO", raising=False)
    assert Config().producao_auto is True


def test_producao_auto_false_desliga_de_verdade(monkeypatch):
    # O parse antigo (!= "0") ligava com PRODUCAO_AUTO=false.
    for valor in ("0", "false", "off", "nao"):
        monkeypatch.setenv("PRODUCAO_AUTO", valor)
        assert Config().producao_auto is False, valor
    monkeypatch.setenv("PRODUCAO_AUTO", "1")
    assert Config().producao_auto is True


# --- grade: dentro da janela não apaga quem ainda refaz ---

def test_barrado_e_produzido_dentro_da_janela_nao_apagam():
    agora = datetime(2027, 1, 1, 19, 40, tzinfo=grade.FUSO)
    for status in ("barrado", "produzido", "erro"):
        item = {"id": "maquinas-2027-01-01-1930", "serie": "maquinas",
                "quando": "2027-01-01T19:30:00-03:00", "status": status}
        itens = [item]
        grade.remapear(itens, agora, grade.STATUS_VIVOS)
        assert itens == [item], status


def test_barrado_fora_da_janela_apaga_fila_limpa():
    agora = datetime(2027, 1, 1, 20, 0, tzinfo=grade.FUSO)
    item = {"id": "maquinas-2027-01-01-1930", "serie": "maquinas",
            "quando": "2027-01-01T19:30:00-03:00", "status": "barrado"}
    itens = [item]
    grade.remapear(itens, agora, grade.STATUS_VIVOS)
    assert itens == []


# --- programados: refaz a mesma vaga, antes e na janela ---

def _mgr_programados(monkeypatch, itens, produzir, fila=None):
    monkeypatch.setattr(np.cofre, "ler", lambda *a, **k: list(itens))
    monkeypatch.setattr(
        np.cofre, "gravar",
        lambda c, o, d: itens.clear() or itens.extend(d) or True)

    class Cfg:
        posts_bucket = "docs"

    return np.Programados(Cfg(), _Reg(), produzir=produzir, fila=fila)


def test_tick_refaz_na_janela_da_vaga(monkeypatch):
    vaga = _proxima_vaga()
    chave = grade.chave_episodio("maquinas", vaga.isoformat())
    itens = [{"id": chave, "serie": "maquinas",
              "quando": vaga.isoformat(), "status": "pronto",
              "tentativas": 1, "roteiro": {"tema": "Voz"}}]
    feitos = []
    mgr = _mgr_programados(
        monkeypatch, itens,
        produzir=lambda serie, quando, roteiro, cfg=None, **k:
        feitos.append((serie, quando)) or {"chave": chave})
    # 10min depois do horário, ainda na janela de 20min.
    assert len(mgr.tick(vaga + timedelta(minutes=10))) == 1
    assert feitos == [("maquinas", vaga.isoformat())]
    assert itens[0]["status"] == "produzido"


def test_produzido_barrado_refaz_mesma_vaga_antes(monkeypatch):
    vaga = _proxima_vaga()
    chave = grade.chave_episodio("maquinas", vaga.isoformat())
    itens = [{"id": chave, "serie": "maquinas",
              "quando": vaga.isoformat(), "status": "produzido",
              "tentativas": 0, "roteiro": {"tema": "Voz"}}]

    class FilaFake:
        def itens(self):
            return [{"id": chave, "serie": "maquinas",
                     "quando": vaga.isoformat(), "status": "barrado"}]

        def publicados(self):
            return []

    feitos = []
    mgr = _mgr_programados(
        monkeypatch, itens, fila=FilaFake(),
        produzir=lambda serie, quando, roteiro, cfg=None, **k:
        feitos.append((serie, quando)) or {"chave": chave})
    assert len(mgr.tick(vaga - timedelta(hours=2))) == 1
    assert feitos == [("maquinas", vaga.isoformat())]
    assert itens[0]["quando"] == vaga.isoformat()


# --- publicador: trava antecipada, sem depender da produção ---

class _CfgPub:
    ig_id = ""
    ig_token = ""
    fb_page_id = ""
    page_token = ""
    dry_run = True


class _FilaPub:
    def __init__(self, item):
        self.item = dict(item)
        self.barrados = []
        self.leituras_publicados = 0

    def prontos(self):
        return [self.item] if self.item.get("status") == "fila" else []

    def publicados(self):
        self.leituras_publicados += 1
        return []

    def banidos(self):
        return []

    def registrar_bloqueio(self, item, motivos):
        return [], 1

    def marcar_barrado(self, item, motivos):
        self.item["status"] = "barrado"
        self.barrados.append((item["id"], list(motivos)))


def _episodio(quando, conferencia=None):
    return {"id": grade.chave_episodio("maquinas", quando),
            "serie": "maquinas", "quando": quando, "status": "fila",
            "tema": "Medo da maquina",
            "legenda": "Medo da maquina\n\nroteiro",
            "imagem": "https://x.test/voz.mp4",
            "conferencia": conferencia or {}}


def test_publicador_barra_torto_antes_da_vaga():
    vaga = _proxima_vaga()
    fila = _FilaPub(_episodio(vaga.isoformat()))  # sem conferência
    pub = Publicador(_CfgPub(), fila, _Reg())
    barrados = pub.conferir_antecipado(vaga - timedelta(hours=3))
    assert barrados == [fila.item["id"]]
    assert fila.barrados and "conferencia" in fila.barrados[0][1][0]
    # Já barrado sai dos prontos: segunda volta não barra de novo.
    assert pub.conferir_antecipado(vaga - timedelta(hours=3)) == []
    assert len(fila.barrados) == 1


def test_publicador_limpo_antecipado_nao_rele_cofre():
    vaga = _proxima_vaga()
    itens_ok = {nome: True for nome in (
        "filme_do_tema", "sem_cartao_texto",
        "abertura_filme_movimento", "trechos_melhores_aprovados",
        "audio_estereo_48k", "filme_movimento_real",
        "audio_lufs_-14_aprox", "sem_chiado", "sem_marca_fonte",
        "sem_congelamento", "capa_do_video")}
    fila = _FilaPub(_episodio(vaga.isoformat(),
                              {"itens": itens_ok}))
    pub = Publicador(_CfgPub(), fila, _Reg())
    assert pub.conferir_antecipado(vaga - timedelta(hours=3)) == []
    assert pub.conferir_antecipado(vaga - timedelta(hours=2)) == []
    assert fila.barrados == []
    assert fila.leituras_publicados == 1


# --- cérebro: vaga vazia sem roteiro primeiro, sem duplicar ---

class _CfgCerebro:
    def __init__(self, auto=True):
        self.producao_auto = auto


class _FilaCerebro:
    def __init__(self, vivas=()):
        self._vivas = set(vivas)
        self.enfileirados = []

    def chaves_vivas(self):
        return set(self._vivas)

    def enfileirar(self, episodio):
        self.enfileirados.append(episodio)
        return True


class _ProgramadosFake:
    def __init__(self, itens=()):
        self._itens = list(itens)
        self.ticks = 0
        self.ultimo_estado = {"pausado": True, "motivo": "teste"}

    def listar(self):
        return list(self._itens)

    def tick(self, agora=None):
        self.ticks += 1
        return [{"chave": "do-roteiro"}]


def _cerebro(auto=True, roteiros=(), vivas=()):
    cerebro = Cerebro.__new__(Cerebro)
    cerebro.cfg = _CfgCerebro(auto)
    cerebro.registro = _Reg()
    cerebro.fila = _FilaCerebro(vivas)
    cerebro.programados = _ProgramadosFake(roteiros)
    cerebro._remapear_grade = lambda agora: None
    cerebro._avisar = lambda *a, **k: None
    cerebro.feitos = []
    cerebro.produzir = lambda vaga, chave: (
        cerebro.feitos.append((vaga["serie"], vaga["quando"], chave))
        or {"chave": chave, "video": "https://x.test/v.mp4"})
    return cerebro


AGORA_0101 = datetime(2027, 1, 1, 13, 0, tzinfo=grade.FUSO)


def test_vaga_vazia_de_hoje_antes_do_estoque_futuro():
    # Fila só com futuro + roteiro só amanhã: hoje 19h30 vazia
    # preenche primeiro, tick do estoque nem roda nesta volta.
    cerebro = _cerebro(roteiros=[{
        "id": "brasil-2027-01-02-1930", "serie": "brasil",
        "quando": "2027-01-02T19:30:00-03:00", "status": "pronto"}])
    produzidos = cerebro.acordar(AGORA_0101)
    assert cerebro.feitos == [(
        "maquinas", "2027-01-01T19:30:00-03:00",
        "maquinas-2027-01-01-1930")]
    assert cerebro.programados.ticks == 0
    assert len(produzidos) == 1
    assert len(cerebro.fila.enfileirados) == 1


def test_vaga_com_roteiro_nao_duplica_automatico():
    cerebro = _cerebro(roteiros=[{
        "id": "maquinas-2027-01-01-1930", "serie": "maquinas",
        "quando": "2027-01-01T19:30:00-03:00", "status": "pronto"}])
    # Roteiro na vaga mais próxima é do tick: automático não
    # duplica essa vaga nem fura na frente com a de amanhã.
    produzidos = cerebro.acordar(AGORA_0101)
    assert cerebro.feitos == []
    assert cerebro.programados.ticks == 1
    assert produzidos == [{"chave": "do-roteiro"}]


def test_auto_desligado_explicito_so_programado():
    cerebro = _cerebro(auto=False)
    produzidos = cerebro.acordar(AGORA_0101)
    assert cerebro.feitos == []
    assert cerebro.programados.ticks == 1
    assert produzidos == [{"chave": "do-roteiro"}]
