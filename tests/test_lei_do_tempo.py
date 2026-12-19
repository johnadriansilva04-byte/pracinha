"""Lei do dono: tempo em toda requisição, estourou pula pra próxima.

Traiva estática: cliente do modelo sem teto e ack do motor com teto de
render foram o que segurava a esteira em silêncio.
"""

import ast
import pathlib

RAIZ = pathlib.Path(__file__).resolve().parent.parent


def _chamadas(arquivo):
    arvore = ast.parse((RAIZ / arquivo).read_text(encoding="utf-8"))
    return [n for n in ast.walk(arvore) if isinstance(n, ast.Call)]


def test_modelo_tem_teto_e_sem_retry_escondido():
    for arquivo in ("brain.py",):
        for chamada in _chamadas(arquivo):
            nome = ast.unparse(chamada.func)
            if nome.endswith("AsyncOpenAI"):
                chaves = {k.arg for k in chamada.keywords}
                assert "timeout" in chaves, f"{arquivo}:{chamada.lineno} LLM sem teto"
                assert "max_retries" in chaves, f"{arquivo}:{chamada.lineno} retry escondido"


def test_ack_do_motor_nao_usa_teto_de_render():
    fonte = (RAIZ / "questao.py").read_text(encoding="utf-8")
    assert 'timeout=900' not in fonte
    assert 'post(f"{endereco}/reel", json=pedido, timeout=35)' in fonte


def test_cofre_nao_engole_erro_calado(capsys, monkeypatch):
    import cofre

    monkeypatch.setenv("SUPABASE_URL", "https://exemplo.invalid")
    monkeypatch.setenv("SUPABASE_KEY", "chave-de-teste")

    def explodir(*a, **k):
        raise TimeoutError("pendurou")

    monkeypatch.setattr(cofre.httpx, "get", explodir)
    assert cofre.ler("docs", "fila.json") == {}
    assert "[cofre]" in capsys.readouterr().out
