"""Agenda de pendências do WhatsApp (ordem do dono 28/12/2026).

O agente pessoal do privado (/api/atendimento) não resolve tudo:
o que ele não deu conta vira pendência aqui, em ordem de
prioridade e de chegada, pra o dono ver no painel.

Mora no cofre (agenda.json), mesmo caminho dos comentaristas.
"""
import os
import re
import threading
import uuid
from datetime import datetime, timezone

import cofre

OBJETO = "agenda.json"
_TRAVA = threading.Lock()
_MAX_ITENS = 500

_ALTA = re.compile(
    r"urgente|paga|pagamento|reclama|advogad|processo|importante|"
    r"socorro|agora|problema|erro|golpe|cancelar|demit|hospital|"
    r"justi|pol[ií]cia|banco", re.IGNORECASE)


def _bucket(bucket=""):
    return bucket or os.environ.get("POSTS_BUCKET", "docs")


def _agora():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _ler(bucket=""):
    dados = cofre.ler(_bucket(bucket), OBJETO, dict, padrao={})
    return dados if isinstance(dados, dict) else {"itens": []}


def prioridade(texto):
    return "alta" if _ALTA.search(str(texto or "")) else "normal"


def registrar(de="", nome="", chat="", resumo="", tipo="texto",
              bucket=""):
    """Anota a pendência. Devolve o id; falha de cofre não derruba
    o atendimento — devolve "" e segue."""
    resumo = str(resumo or "").strip()[:300]
    if not resumo:
        return ""
    try:
        with _TRAVA:
            dados = _ler(bucket)
            itens = dados.setdefault("itens", [])
            item = {
                "id": uuid.uuid4().hex[:12],
                "quando": _agora(),
                "de": str(de or "")[:40],
                "nome": str(nome or "")[:80],
                "chat": str(chat or "")[:60],
                "tipo": str(tipo or "texto")[:20],
                "resumo": resumo,
                "prioridade": prioridade(resumo),
                "status": "pendente",
            }
            itens.append(item)
            dados["itens"] = itens[-_MAX_ITENS:]
            cofre.gravar(_bucket(bucket), OBJETO, dados)
            return item["id"]
    except Exception as exc:
        print(f"[agenda] registrar falhou: {exc}", flush=True)
        return ""


def listar(bucket="", pendentes=True):
    """Pendências na ordem do painel: prioridade alta primeiro,
    dentro dela quem chegou primeiro."""
    itens = _ler(bucket).get("itens") or []
    if pendentes:
        itens = [i for i in itens if i.get("status") == "pendente"]
    peso = {"alta": 0, "normal": 1}
    return sorted(itens, key=lambda i: (
        peso.get(i.get("prioridade"), 2), str(i.get("quando") or "")))


def concluir(item_id, bucket=""):
    """Marca como feita. Devolve True quando achou e gravou."""
    try:
        with _TRAVA:
            dados = _ler(bucket)
            achou = False
            for item in dados.get("itens") or []:
                if item.get("id") == item_id:
                    item["status"] = "feito"
                    item["feito_em"] = _agora()
                    achou = True
            if achou:
                cofre.gravar(_bucket(bucket), OBJETO, dados)
            return achou
    except Exception as exc:
        print(f"[agenda] concluir falhou: {exc}", flush=True)
        return False
