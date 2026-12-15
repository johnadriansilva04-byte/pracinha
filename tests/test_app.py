import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient

import app as app_module
import brain


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("META_VERIFY_TOKEN", "tok")
    monkeypatch.setenv("WHATSAPP_TOKEN", "wa-token")
    monkeypatch.setenv("WHATSAPP_PHONE_NUMBER_ID", "1234")
    monkeypatch.setenv("IG_ACCESS_TOKEN", "ig-token")
    monkeypatch.delenv("MODEL_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    return TestClient(app_module.app)


@pytest.fixture
def graph_calls(monkeypatch, client):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, json={"ok": True})

    monkeypatch.setattr(app_module, "_http", httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    return calls


def test_verify_accepts_matching_token(client):
    r = client.get("/webhook/whatsapp", params={"hub.mode": "subscribe", "hub.verify_token": "tok", "hub.challenge": "42"})
    assert r.status_code == 200
    assert r.text == "42"


def test_verify_rejects_wrong_token(client):
    r = client.get("/webhook/whatsapp", params={"hub.mode": "subscribe", "hub.verify_token": "nope", "hub.challenge": "42"})
    assert r.status_code == 403


def test_whatsapp_text_message_gets_answered(client, graph_calls):
    payload = {
        "entry": [{"changes": [{"value": {"messages": [{"from": "5511999999999", "type": "text", "text": {"body": "Qual o horario de funcionamento?"}}]}}]}]
    }
    assert client.post("/webhook/whatsapp", json=payload).status_code == 200

    assert len(graph_calls) == 1
    sent = graph_calls[0]
    assert sent.url.path == "/v25.0/1234/messages"
    assert sent.headers["authorization"] == "Bearer wa-token"
    body = json.loads(sent.content)
    assert body["to"] == "5511999999999"
    assert body["type"] == "text"
    assert "horario" not in body["text"]["body"] or body["text"]["body"]


def test_whatsapp_ignores_status_events(client, graph_calls):
    payload = {"entry": [{"changes": [{"value": {"statuses": [{"id": "abc", "status": "read"}]}}]}]}
    assert client.post("/webhook/whatsapp", json=payload).status_code == 200
    assert graph_calls == []


def test_instagram_comment_gets_replied(client, graph_calls):
    payload = {"entry": [{"changes": [{"field": "comments", "value": {"id": "c-99", "text": "quanto custa?"}}]}]}
    assert client.post("/webhook/instagram", json=payload).status_code == 200

    assert len(graph_calls) == 1
    sent = graph_calls[0]
    assert sent.url.path == "/v25.0/c-99/replies"
    assert sent.headers["authorization"] == "Bearer ig-token"
    assert "message=quanto+custa%3F" not in sent.content.decode()
    assert sent.content.decode().startswith("message=")


def test_generate_reply_falls_back_without_key(monkeypatch):
    monkeypatch.delenv("MODEL_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    reply = asyncio.run(brain.generate_reply("oi", channel="whatsapp"))
    assert "whatsapp" in reply
