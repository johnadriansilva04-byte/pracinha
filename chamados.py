"""Quem pediu para falar com o Dr. John: lista que só cresce até ele responder."""

import json
import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

DATA_DIR = Path(os.environ.get("DATA_DIR", str(Path(__file__).parent)))
ARQUIVO = DATA_DIR / "chamados.jsonl"
COFRE = os.environ.get("POSTS_BUCKET", "docs")
OBJETO = os.environ.get("CHAMADOS_OBJETO", "chamados.json")
FUSO = timezone(timedelta(hours=-3))


def _agora() -> datetime:
    return datetime.now(FUSO)


def _cofre() -> tuple[str, str]:
    url = (os.environ.get("SUPABASE_URL") or "").strip().rstrip("/")
    chave = (os.environ.get("SUPABASE_KEY") or "").strip()
    return (url, chave) if url and chave else ("", "")


def _ler() -> list[dict]:
    url, chave = _cofre()
    if url:
        try:
            resposta = httpx.get(
                f"{url}/storage/v1/object/{COFRE}/{OBJETO}",
                headers={"apikey": chave, "Authorization": f"Bearer {chave}"},
                params={"t": uuid.uuid4().hex},
                timeout=15,
            )
            if resposta.status_code == 200:
                dados = resposta.json()
                return dados if isinstance(dados, list) else []
        except Exception as exc:
            print(f"[chamados] não li no Supabase: {exc}", flush=True)
    if not ARQUIVO.exists():
        return []
    try:
        return [i for i in json.loads(ARQUIVO.read_text(encoding="utf-8")) if isinstance(i, dict)]
    except Exception:
        return []


def _gravar(itens: list[dict]) -> None:
    try:
        ARQUIVO.write_text(json.dumps(itens, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    url, chave = _cofre()
    if not url:
        return
    try:
        httpx.post(
            f"{url}/storage/v1/object/{COFRE}/{OBJETO}",
            headers={
                "apikey": chave,
                "Authorization": f"Bearer {chave}",
                "Content-Type": "application/json",
                "x-upsert": "true",
            },
            content=json.dumps(itens, ensure_ascii=False).encode(),
            timeout=20,
        )
    except Exception as exc:
        print(f"[chamados] não gravei no Supabase: {exc}", flush=True)


def abrir(platform: str, sender: str, motivo: str, texto: str = "", nome: str = "") -> dict:
    """Registra o pedido. Quem já estava na lista volta para o topo, aberto de novo."""
    itens = _ler()
    atual = next((i for i in itens if i.get("contato") == sender), None)
    agora = _agora().isoformat(timespec="seconds")
    if atual is None:
        atual = {"id": uuid.uuid4().hex[:12], "contato": sender, "criado_em": agora}
        itens.append(atual)
    atual.update(
        canal=platform,
        nome=nome or atual.get("nome", ""),
        motivo=motivo,
        texto=(texto or "").strip()[:300],
        quando=agora,
        status="aberto",
        respondido_em="",
    )
    _gravar(itens[-300:])
    return atual


def listar() -> list[dict]:
    return sorted(_ler(), key=lambda i: i.get("quando") or "", reverse=True)


def abertos() -> list[dict]:
    return [i for i in listar() if i.get("status") == "aberto"]


def marcar_respondido(chamado_id: str) -> bool:
    itens = _ler()
    for item in itens:
        if item.get("id") == chamado_id:
            item.update(status="respondido", respondido_em=_agora().isoformat(timespec="seconds"))
            _gravar(itens)
            return True
    return False


def excluir(chamado_id: str) -> bool:
    itens = _ler()
    restantes = [i for i in itens if i.get("id") != chamado_id]
    if len(restantes) == len(itens):
        return False
    _gravar(restantes)
    return True
