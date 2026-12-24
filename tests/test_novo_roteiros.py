

# ---------- erro do modelo com nome claro ----------

def test_sem_chave_diz_o_que_fazer(monkeypatch):
    from novo import roteiros
    from novo.config import Config

    cfg = Config()
    monkeypatch.setattr(cfg, "modelo_chave", "")
    try:
        roteiros._do_modelo(cfg, "guerra", set(), _RegistroNulo())
    except RuntimeError as exc:
        texto = str(exc)
        assert "MODEL_API_KEY" in texto
        assert "roteiros" in texto
    else:
        raise AssertionError("devia reprovar sem chave")


def test_429_vira_cota_e_nao_codigo(monkeypatch):
    import io
    import urllib.error

    from novo import roteiros
    from novo.config import Config

    cfg = Config()
    monkeypatch.setattr(cfg, "modelo_chave", "chave-de-teste")

    def recusa(*a, **k):
        raise urllib.error.HTTPError(
            "http://x", 429, "Too Many Requests", {}, io.BytesIO(b"{}"))

    monkeypatch.setattr(roteiros.urllib.request, "urlopen", recusa)
    try:
        roteiros._do_modelo(cfg, "leis", set(), _RegistroNulo())
    except RuntimeError as exc:
        assert "cota" in str(exc)
    else:
        raise AssertionError("devia reprovar com 429")


def test_401_vira_chave_recusada(monkeypatch):
    import io
    import urllib.error

    from novo import roteiros
    from novo.config import Config

    cfg = Config()
    monkeypatch.setattr(cfg, "modelo_chave", "chave-de-teste")

    def recusa(*a, **k):
        raise urllib.error.HTTPError(
            "http://x", 401, "Unauthorized", {}, io.BytesIO(b"{}"))

    monkeypatch.setattr(roteiros.urllib.request, "urlopen", recusa)
    try:
        roteiros._do_modelo(cfg, "leis", set(), _RegistroNulo())
    except RuntimeError as exc:
        assert "recusada" in str(exc)
    else:
        raise AssertionError("devia reprovar com 401")


class _RegistroNulo:
    def gravar(self, *a, **k):
        return None
