"""Cobrança no Mercado Pago e entrega do manual só depois do pagamento aprovado."""

import hashlib
import hmac
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

MP_API = "https://api.mercadopago.com"
DATA_DIR = Path(os.environ.get("DATA_DIR", str(Path(__file__).parent)))
COMPRAS = DATA_DIR / "compras.jsonl"
KIT_PDF = Path(__file__).with_name("kit") / "metodo-pracinha-manual-analitico.pdf"
ENTREGA_VALIDADE = int(os.environ.get("KIT_LINK_VALIDADE", "86400"))


def _token() -> str:
    return os.environ.get("MP_ACCESS_TOKEN", "").strip()


def _segredo() -> str:
    return os.environ.get("MP_WEBHOOK_SECRET", "").strip()


def configurado() -> bool:
    return bool(_token()) and preco() > 0


def preco() -> float:
    bruto = (os.environ.get("KIT_PRECO_VALOR") or "49.99").strip().replace("R$", "").strip()
    if "," in bruto:
        bruto = bruto.replace(".", "").replace(",", ".")
    try:
        return float(bruto)
    except ValueError:
        return 0.0


def _base_url() -> str:
    return os.environ.get("PUBLIC_URL", "").rstrip("/")


def criar_link(platform: str, sender: str) -> str | None:
    """Cria a preferência do Checkout Pro e devolve o link de pagamento."""
    if not configurado():
        return None
    referencia = f"{platform}:{sender}"
    corpo = {
        "items": [
            {
                "title": os.environ.get("OFFER_KIT_NOME", "Método Pracinha — manual analítico"),
                "description": "Manual analítico em PDF: método, checklist e modelo de dossiê",
                "quantity": 1,
                "currency_id": "BRL",
                "unit_price": preco(),
            }
        ],
        "external_reference": referencia,
        "metadata": {"kind": "kit"},
        "notification_url": f"{_base_url()}/mp/webhook",
        "back_urls": {
            "success": f"{_base_url()}/kit/obrigado",
            "pending": f"{_base_url()}/kit/obrigado",
            "failure": f"{_base_url()}/kit/obrigado",
        },
        "auto_return": "approved",
    }
    try:
        resposta = httpx.post(
            f"{MP_API}/checkout/preferences",
            headers={"Authorization": f"Bearer {_token()}"},
            json=corpo,
            timeout=20,
        )
    except Exception as exc:
        print(f"[mp] falha ao criar preferência: {exc}", flush=True)
        return None
    if resposta.status_code >= 300:
        print(f"[mp] preferência recusada: {resposta.status_code} {resposta.text[:200]}", flush=True)
        return None
    return (resposta.json() or {}).get("init_point")


def assinatura_valida(cabecalhos: dict, data_id: str) -> bool:
    """Fail-closed: sem segredo configurado, nada é aceito."""
    segredo = _segredo()
    if not segredo:
        return False
    bruto = cabecalhos.get("x-signature") or ""
    partes = dict(item.split("=", 1) for item in bruto.split(",") if "=" in item)
    ts = partes.get("ts", "")
    v1 = partes.get("v1", "")
    if not ts or not v1:
        return False
    request_id = cabecalhos.get("x-request-id") or ""
    manifesto = f"id:{data_id};request-id:{request_id};ts:{ts};"
    esperado = hmac.new(segredo.encode(), manifesto.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperado, v1)


def buscar_pagamento(payment_id: str) -> dict | None:
    try:
        resposta = httpx.get(
            f"{MP_API}/v1/payments/{payment_id}",
            headers={"Authorization": f"Bearer {_token()}"},
            timeout=20,
        )
    except Exception as exc:
        print(f"[mp] falha ao consultar pagamento: {exc}", flush=True)
        return None
    if resposta.status_code >= 300:
        return None
    return resposta.json()


def ja_processado(payment_id: str) -> bool:
    if not COMPRAS.exists():
        return False
    for linha in COMPRAS.read_text(encoding="utf-8").splitlines():
        try:
            if json.loads(linha).get("pagamento") == payment_id:
                return True
        except json.JSONDecodeError:
            continue
    return False


def registrar_compra(referencia: str, payment_id: str, valor: float) -> None:
    linha = {
        "quando": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "referencia": referencia,
        "pagamento": payment_id,
        "valor": valor,
    }
    with COMPRAS.open("a", encoding="utf-8") as arquivo:
        arquivo.write(json.dumps(linha, ensure_ascii=False) + "\n")


def _assinatura_entrega(referencia: str, expira: int) -> str:
    segredo = _segredo() or "sem-segredo"
    return hmac.new(segredo.encode(), f"{referencia}:{expira}".encode(), hashlib.sha256).hexdigest()[:32]


def token_entrega(referencia: str) -> str:
    expira = int(time.time()) + ENTREGA_VALIDADE
    return f"{expira}.{_assinatura_entrega(referencia, expira)}"


def referencia_do_token(token: str) -> str | None:
    """O token carrega só a expiração; a referência vem assinada na consulta."""
    if "." not in token:
        return None
    expira_txt, assinatura = token.split(".", 1)
    if not expira_txt.isdigit() or int(expira_txt) < int(time.time()):
        return None
    return assinatura


def token_confere(referencia: str, token: str) -> bool:
    if "." not in token:
        return False
    expira_txt, assinatura = token.split(".", 1)
    if not expira_txt.isdigit() or int(expira_txt) < int(time.time()):
        return False
    return hmac.compare_digest(_assinatura_entrega(referencia, int(expira_txt)), assinatura)


def link_entrega(referencia: str) -> str:
    return f"{_base_url()}/kit/{token_entrega(referencia)}?ref={referencia}"
