import pesquisa
import seguranca


def _isolar(tmp_path, monkeypatch):
    monkeypatch.setattr(pesquisa, "REGISTRO", tmp_path / "pesquisa.jsonl")
    pesquisa.pendente.clear()


def test_registra_resposta_sem_guardar_identidade(tmp_path, monkeypatch):
    _isolar(tmp_path, monkeypatch)
    pergunta = seguranca.por_id("senha_repetida")
    entrada = pesquisa.registrar("instagram", "987654321", pergunta, True)
    assert entrada["pessoa"] != "987654321"
    assert len(entrada["pessoa"]) == 12
    assert entrada["risco"] is True
    assert entrada["resposta"] == "sim"


def test_resumo_conta_por_pergunta(tmp_path, monkeypatch):
    _isolar(tmp_path, monkeypatch)
    senha = seguranca.por_id("senha_repetida")
    for valor in (True, True, False):
        pesquisa.registrar("instagram", "1", senha, valor)
    linhas = pesquisa.resumo()
    da_senha = next(l for l in linhas if l["id"] == "senha_repetida")
    assert da_senha["respostas"] == 3
    assert da_senha["riscos"] == 2
    assert da_senha["percentual"] == 67


def test_termometro_classifica(tmp_path, monkeypatch):
    _isolar(tmp_path, monkeypatch)
    assert pesquisa.termometro()["estado"] == "sem dados"
    senha = seguranca.por_id("senha_repetida")
    pesquisa.registrar("instagram", "1", senha, True)
    assert pesquisa.termometro()["estado"] == "vazando"
    pesquisa.registrar("instagram", "2", senha, False)
    pesquisa.registrar("instagram", "3", senha, False)
    pesquisa.registrar("instagram", "4", senha, False)
    assert pesquisa.termometro()["estado"] == "cuidadoso"


def test_pendente_expira(tmp_path, monkeypatch):
    _isolar(tmp_path, monkeypatch)
    pergunta = seguranca.por_id("sem_2fa")
    pesquisa.guardar_pendente("u1", pergunta)
    assert pesquisa.pendente_valido("u1") is pergunta
    pesquisa.pendente["u1"] = (pergunta, 0.0)
    assert pesquisa.pendente_valido("u1") is None
