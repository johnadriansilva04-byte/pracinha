import pytest

SERVICOS_REAIS = (
    "SUPABASE_URL",
    "SUPABASE_KEY",
    "MP_ACCESS_TOKEN",
    "MP_WEBHOOK_SECRET",
    "HACKERS_LINK",
    "LLM_MODEL",
    "CF_API_TOKEN",
    "CF_ACCOUNT_ID",
    "MODEL_API_KEY",
    "OPENAI_API_KEY",
    "IG_ACCESS_TOKEN",
)


@pytest.fixture(autouse=True)
def sem_servicos_reais(monkeypatch):
    """Nenhum teste pode falar com Supabase, Mercado Pago ou modelo de verdade."""
    for nome in SERVICOS_REAIS:
        monkeypatch.delenv(nome, raising=False)
