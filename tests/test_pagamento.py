import hashlib
import hmac
import time
import json

import pytest
import pagamento


def assinar(data_id: str, request_id: str = "req-1", segredo: str = "segredo-de-teste", ts: str | None = None) -> dict:
    ts = ts or str(int(time.time()))
    manifesto = f"id:{data_id};request-id:{request_id};ts:{ts};"
    v1 = hmac.new(segredo.encode(), manifesto.encode(), hashlib.sha256).hexdigest()
    return {"x-signature": f"ts={ts},v1={v1}", "x-request-id": request_id}


def test_assinatura_valida_aceita_hmac_correto(monkeypatch):
    monkeypatch.setenv("MP_WEBHOOK_SECRET", "segredo-de-teste")
    assert pagamento.assinatura_valida(assinar("123"), "123")


def test_assinatura_recusa_sem_segredo(monkeypatch):
    monkeypatch.delenv("MP_WEBHOOK_SECRET", raising=False)
    assert not pagamento.assinatura_valida(assinar("123"), "123")


def test_assinatura_recusa_hmac_errado(monkeypatch):
    monkeypatch.setenv("MP_WEBHOOK_SECRET", "segredo-de-teste")
    cabecalhos = assinar("123", segredo="outro")
    assert not pagamento.assinatura_valida(cabecalhos, "123")


def test_token_de_entrega_so_vale_para_a_propria_referencia(monkeypatch):
    monkeypatch.setenv("MP_WEBHOOK_SECRET", "segredo-de-teste")
    token = pagamento.token_entrega("instagram:123")
    assert pagamento.token_confere("instagram:123", token)
    assert not pagamento.token_confere("instagram:999", token)


def test_compra_repetida_e_detectada(tmp_path, monkeypatch):
    monkeypatch.setattr(pagamento, "COMPRAS", tmp_path / "compras.jsonl")
    pagamento.registrar_compra("instagram:1", "pay-1", 47.0)
    assert pagamento.ja_processado("pay-1")
    assert not pagamento.ja_processado("pay-2")








def test_link_do_kit_assina_no_supabase(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://projeto.supabase.co")
    monkeypatch.setenv("SUPABASE_KEY", "chave")
    pedidos = []

    class Resposta:
        status_code = 200

        @staticmethod
        def json():
            return {"signedURL": "/object/sign/docs/manual.pdf?token=xyz"}

    def fake_post(url, **kwargs):
        pedidos.append((url, kwargs))
        return Resposta()

    monkeypatch.setattr(pagamento.httpx, "post", fake_post)

    link = pagamento.link_do_kit(120)
    assert link == "https://projeto.supabase.co/storage/v1/object/sign/docs/manual.pdf?token=xyz"
    assert pedidos[0][0].endswith("/storage/v1/object/sign/docs/metodo-pracinha-manual-analitico.pdf")
    assert pedidos[0][1]["json"] == {"expiresIn": 120}


def test_link_do_kit_sem_supabase_devolve_nada(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_KEY", raising=False)
    assert pagamento.link_do_kit() is None


@pytest.mark.parametrize("bruto,esperado", [("49.99", 49.99), ("49,99", 49.99), ("R$ 49,99", 49.99), ("1.299,90", 1299.9), ("", 49.99)])
def test_preco_aceita_virgula_e_ponto(monkeypatch, bruto, esperado):
    monkeypatch.setenv("KIT_PRECO_VALOR", bruto)
    assert pagamento.preco() == pytest.approx(esperado)


def test_assinatura_velha_demais_e_recusada(monkeypatch):
    monkeypatch.setenv("MP_WEBHOOK_SECRET", "segredo-de-teste")
    antiga = str(int(time.time()) - 3600)
    assert not pagamento.assinatura_valida(assinar("123", ts=antiga), "123")


def test_sem_segredo_de_entrega_nao_sai_link(monkeypatch):
    for nome in ("KIT_SEGREDO", "MP_WEBHOOK_SECRET", "APP_SECRET", "PAINEL_SENHA"):
        monkeypatch.delenv(nome, raising=False)
    assert pagamento.link_entrega("instagram:987") == ""
    assert not pagamento.token_confere("instagram:987", "9999999999.abc")
