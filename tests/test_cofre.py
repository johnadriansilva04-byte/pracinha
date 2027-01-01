"""Cofre: um cliente só (conexão reaproveitada) e erro que não passa calado.

01/01/2027: regressões do 402/reserva vazia — reserva não semeada nunca
assume, leitura nunca apaga espelho, gravar sem confirmação da nuvem
não finge sucesso, controle separado da mídia.
"""
import json

import pytest

import cofre


@pytest.fixture(autouse=True)
def _isola_espelho(monkeypatch, tmp_path):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    for var in ("SUPABASE_CONTROLE_URL", "SUPABASE_CONTROLE_KEY",
                "SUPABASE_RESERVA_URL", "SUPABASE_RESERVA_KEY"):
        monkeypatch.delenv(var, raising=False)
    cofre._ESTADO.update(controle="", midia="", reserva="principal",
                         ultimo_erro="")


class Resposta:
    status_code = 200

    def json(self):
        return {"ok": True}


class ClienteFalso:
    def __init__(self):
        self.chamadas = []

    def get(self, url, **kw):
        self.chamadas.append(("get", url))
        return Resposta()

    def post(self, url, **kw):
        self.chamadas.append(("post", url))
        return Resposta()


def test_cliente_e_o_mesmo_entre_leituras():
    assert cofre._cliente() is cofre._cliente()


def test_ler_usa_o_cliente_compartilhado(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://exemplo.invalid")
    monkeypatch.setenv("SUPABASE_KEY", "chave")
    falso = ClienteFalso()
    monkeypatch.setattr(cofre, "_cliente", lambda: falso)

    assert cofre.ler("docs", "fila.json") == {"ok": True}
    assert falso.chamadas and falso.chamadas[0][0] == "get"


def test_gravar_usa_o_cliente_compartilhado(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://exemplo.invalid")
    monkeypatch.setenv("SUPABASE_KEY", "chave")
    falso = ClienteFalso()
    monkeypatch.setattr(cofre, "_cliente", lambda: falso)

    assert cofre.gravar("docs", "fila.json", []) is True
    assert falso.chamadas and falso.chamadas[0][0] == "post"


def test_sem_nuvem_nao_abre_cliente(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_KEY", raising=False)

    def explodir():
        raise AssertionError("não devia abrir cliente sem nuvem")

    monkeypatch.setattr(cofre, "_cliente", explodir)

    assert cofre.ler("docs", "fila.json") == {}
    # Sem nuvem o espelho guarda e marca pendente, mas gravar NÃO
    # finge sucesso: True é só com confirmação da nuvem (31/12 a
    # reautorização do YouTube "salvou" só no disco).
    assert cofre.gravar("docs", "fila.json", {}) is False
    assert cofre._pendente("docs", "fila.json").exists()
    assert cofre.ler("docs", "fila.json") == {}


class ClienteQuebrado:
    """DNS fora, como em 26/12/2026: o host do Supabase não resolve."""

    def get(self, url, **kw):
        raise OSError("[Errno -2] Name or service not known")


def test_estrito_levanta_em_vez_de_vazio_falso(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://exemplo.invalid")
    monkeypatch.setenv("SUPABASE_KEY", "chave")
    monkeypatch.setattr(cofre, "_cliente", lambda: ClienteQuebrado())

    # Sem estrito segue o contrato antigo: vazio, sem exceção.
    assert cofre.ler("docs", "longo-roteiros.json", list, padrao=[]) == []
    # Estrito: quem grava de volta não pode ler vazio falso e apagar
    # o estoque, nem acusar "sem roteiro"/"sem autorização".
    with pytest.raises(RuntimeError, match="cofre ilegivel"):
        cofre.ler("docs", "longo-roteiros.json", list, padrao=[],
                  estrito=True)


def test_estrito_sem_nuvem_continua_vazio(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_KEY", raising=False)
    assert cofre.ler("docs", "x.json", list, padrao=[],
                     estrito=True) == []


class ClienteSoluco:
    """SSL estourando nas primeiras chamadas, normal depois (28/12:
    handshake timeout no youtube-token, EOF no longo-roteiros)."""

    def __init__(self, falhas):
        self.falhas = falhas
        self.chamadas = 0

    def _responder(self):
        self.chamadas += 1
        if self.chamadas <= self.falhas:
            raise OSError("[SSL] handshake operation timed out")
        return Resposta()

    def get(self, url, **kw):
        return self._responder()

    def post(self, url, **kw):
        return self._responder()


def _sem_espera(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://exemplo.invalid")
    monkeypatch.setenv("SUPABASE_KEY", "chave")
    monkeypatch.setattr(cofre.time, "sleep", lambda _: None)


def test_estrito_repete_soluco_e_le(monkeypatch):
    _sem_espera(monkeypatch)
    falso = ClienteSoluco(falhas=2)
    monkeypatch.setattr(cofre, "_cliente", lambda: falso)
    assert cofre.ler("docs", "youtube-token.json", estrito=True) == {"ok": True}
    assert falso.chamadas == 3


def test_gravar_repete_soluco(monkeypatch):
    _sem_espera(monkeypatch)
    falso = ClienteSoluco(falhas=1)
    monkeypatch.setattr(cofre, "_cliente", lambda: falso)
    assert cofre.gravar("docs", "fila.json", []) is True
    assert falso.chamadas == 2


def test_leitura_comum_nao_repete(monkeypatch):
    # Painel lê com timeout curto: sem retry, vazio e próxima volta relê.
    _sem_espera(monkeypatch)
    falso = ClienteSoluco(falhas=99)
    monkeypatch.setattr(cofre, "_cliente", lambda: falso)
    assert cofre.ler("docs", "esteira.json", timeout=3) == {}
    assert falso.chamadas == 1


# --- 01/01/2027: 402, reserva vazia e espelho ---

class RespostaStatus:
    def __init__(self, status, dados=None):
        self.status_code = status
        self._dados = dados

    def json(self):
        if isinstance(self._dados, Exception):
            raise self._dados
        return self._dados


class ClienteStatus:
    """Responde por trecho da URL: {trecho: RespostaStatus}."""

    def __init__(self, mapa):
        self.mapa = mapa
        self.chamadas = []

    def _responder(self, url):
        self.chamadas.append(url)
        for trecho, resposta in self.mapa.items():
            if trecho in url:
                return resposta
        return RespostaStatus(404, {"code": "NoSuchKey",
                                    "statusCode": "404"})

    def get(self, url, **kw):
        return self._responder(url)

    def post(self, url, **kw):
        return self._responder(url)


def _env_reserva(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://principal.supabase.co")
    monkeypatch.setenv("SUPABASE_KEY", "chave-principal")
    monkeypatch.setenv("SUPABASE_RESERVA_URL",
                       "https://reserva.supabase.co")
    monkeypatch.setenv("SUPABASE_RESERVA_KEY", "chave-reserva")


def test_reserva_vazia_nunca_assume_no_402(monkeypatch):
    """31/12/2026: principal 402 + reserva vazia = fila/token vazios.
    Agora fica no principal (fail-closed) e o estado acusa a recusa."""
    _env_reserva(monkeypatch)

    def get(url, **kw):
        if "principal" in url:
            return RespostaStatus(402)
        return RespostaStatus(400, {"code": "NoSuchKey",
                                    "statusCode": "404"})

    monkeypatch.setattr(cofre.httpx, "get", get)
    monkeypatch.setattr(cofre.httpx, "post",
                        lambda url, **kw: RespostaStatus(400))

    assert cofre.reserva_se_preciso() is False
    import os
    assert os.environ["SUPABASE_URL"] == "https://principal.supabase.co"
    assert "SUPABASE_CONTROLE_URL" not in os.environ
    assert cofre.estado_cofre()["reserva"] == \
        "reserva-recusada-nao-semeada"


def test_reserva_semeada_assume_no_402(monkeypatch):
    _env_reserva(monkeypatch)

    def get(url, **kw):
        if "principal" in url:
            return RespostaStatus(402)
        if "fila-posts.json" in url:
            return RespostaStatus(200, [{"id": "a"}, {"id": "b"}])
        if "posts-publicados.json" in url:
            return RespostaStatus(200, [{"id": "c"}])
        return RespostaStatus(400, {"code": "NoSuchKey"})

    monkeypatch.setattr(cofre.httpx, "get", get)
    monkeypatch.setattr(cofre.httpx, "post",
                        lambda url, **kw: RespostaStatus(200, []))

    assert cofre.reserva_se_preciso() is True
    assert cofre.chave_controle()[0] == "https://reserva.supabase.co"
    assert cofre.estado_cofre()["reserva"] == "reserva"
    assert cofre.estado_cofre()["controle"] == "reserva"


def test_principal_saudavel_nao_troca(monkeypatch):
    _env_reserva(monkeypatch)
    monkeypatch.setattr(
        cofre.httpx, "get",
        lambda url, **kw: RespostaStatus(400, {"code": "NoSuchKey"}))
    assert cofre.reserva_se_preciso() is False
    assert cofre.chave_controle()[0] == "https://principal.supabase.co"


def test_chave_errada_nao_troca_de_loja(monkeypatch):
    """401/403 é configuração, não cota: trocar mascara o erro."""
    _env_reserva(monkeypatch)
    monkeypatch.setattr(cofre.httpx, "get",
                        lambda url, **kw: RespostaStatus(401))
    assert cofre.reserva_se_preciso() is False
    assert cofre.chave_controle()[0] == "https://principal.supabase.co"


def test_leitura_ausente_nao_apaga_espelho(monkeypatch, tmp_path):
    """Objeto ausente na loja (reserva vazia) com espelho presente:
    devolve o espelho e o arquivo continua lá. Antes apagava."""
    monkeypatch.setenv("SUPABASE_URL", "https://reserva.supabase.co")
    monkeypatch.setenv("SUPABASE_KEY", "chave")
    cofre._gravar_espelho("docs", "youtube-token.json",
                          {"refresh_token": "guardado"})
    falso = ClienteStatus({})
    monkeypatch.setattr(cofre, "_cliente", lambda: falso)

    dados = cofre.ler("docs", "youtube-token.json", dict, estrito=True)

    assert dados == {"refresh_token": "guardado"}
    assert cofre._espelho("docs", "youtube-token.json").exists()
    assert "loja errada" in cofre.estado_cofre()["ultimo_erro"]


def test_gravar_402_marca_pendente_e_nao_finge(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://principal.supabase.co")
    monkeypatch.setenv("SUPABASE_KEY", "chave")
    falso = ClienteStatus({"youtube-token": RespostaStatus(402)})
    monkeypatch.setattr(cofre, "_cliente", lambda: falso)
    monkeypatch.setattr(cofre.time, "sleep", lambda _: None)

    assert cofre.gravar("docs", "youtube-token.json",
                        {"refresh_token": "novo"}) is False
    assert cofre._pendente("docs", "youtube-token.json").exists()
    # Leitura seguinte com a nuvem ainda fora devolve o pendente,
    # não vazio nem "sem autorização".
    assert cofre.ler("docs", "youtube-token.json", dict,
                     estrito=True) == {"refresh_token": "novo"}


def test_pendente_conflito_nuvem_vence_e_preserva(monkeypatch, tmp_path):
    monkeypatch.setenv("SUPABASE_URL", "https://principal.supabase.co")
    monkeypatch.setenv("SUPABASE_KEY", "chave")
    cofre._gravar_espelho("docs", "fila.json", [{"id": "local"}])
    cofre._marcar_pendente("docs", "fila.json", [{"id": "local"}])
    falso = ClienteStatus({"fila.json": RespostaStatus(
        200, [{"id": "nuvem"}])})
    monkeypatch.setattr(cofre, "_cliente", lambda: falso)

    assert cofre.ler("docs", "fila.json", list) == [{"id": "nuvem"}]
    conflitos = list((tmp_path / "cofre-espelho" / "docs").glob(
        "fila.json.conflito-*"))
    assert len(conflitos) == 1
    assert json.loads(conflitos[0].read_text()) == [{"id": "local"}]
    assert not cofre._pendente("docs", "fila.json").exists()


def test_controle_separado_da_midia(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://midia.supabase.co")
    monkeypatch.setenv("SUPABASE_KEY", "chave-midia")
    monkeypatch.setenv("SUPABASE_CONTROLE_URL",
                       "https://controle.supabase.co")
    monkeypatch.setenv("SUPABASE_CONTROLE_KEY", "chave-controle")
    falso = ClienteStatus({"youtube-token": RespostaStatus(200, {"ok": 1})})
    monkeypatch.setattr(cofre, "_cliente", lambda: falso)

    assert cofre.ler("docs", "youtube-token.json") == {"ok": 1}
    assert falso.chamadas[0].startswith("https://controle.supabase.co/")
    assert cofre.estado_cofre()["controle"] == "controle"
    assert cofre.estado_cofre()["midia"] == "midia"


def test_semear_recusa_principal_ilegivel(monkeypatch):
    _env_reserva(monkeypatch)
    monkeypatch.setattr(cofre.httpx, "get",
                        lambda url, **kw: RespostaStatus(402))
    r = cofre.semear_reserva(confirmar=True)
    assert r["ok"] is False and "ilegivel" in r["motivo"]


def test_semear_copia_e_le_de_volta(monkeypatch):
    _env_reserva(monkeypatch)
    gravados = {}

    def get(url, **kw):
        if "reserva" in url:
            objeto = url.rsplit("/", 1)[-1].split("?")[0]
            if objeto in gravados:
                return RespostaStatus(200, gravados[objeto])
            return RespostaStatus(400, {"code": "NoSuchKey"})
        if "fila-posts" in url:
            return RespostaStatus(200, [{"id": "a"}])
        if "posts-publicados" in url:
            return RespostaStatus(200, [])
        return RespostaStatus(400, {"code": "NoSuchKey"})

    def post(url, **kw):
        objeto = url.rsplit("/", 1)[-1]
        gravados[objeto] = json.loads(kw["content"].decode())
        return RespostaStatus(200, {})

    monkeypatch.setattr(cofre.httpx, "get", get)
    monkeypatch.setattr(cofre.httpx, "post", post)

    plano = cofre.semear_reserva()
    assert plano["ok"] is True and plano["confirmado"] is False
    assert gravados == {}
    r = cofre.semear_reserva(confirmar=True)
    assert r["ok"] is True
    assert gravados["fila-posts.json"] == [{"id": "a"}]
    assert "cofre-semeado.json" in gravados
