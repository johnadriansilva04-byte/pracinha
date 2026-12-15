"""Fila de posts do feed: o dono joga foto + legenda e o sistema publica sozinho.

A fila vive em arquivo para sobreviver a reinício do servidor. Cada post guarda
a imagem (URL pública), a legenda, o horário marcado e o status. Quem não marca
horário entra no próximo slot livre configurado em POST_HORARIOS.
"""

import json
import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

DATA_DIR = Path(os.environ.get("DATA_DIR", str(Path(__file__).parent)))
ARQUIVO = DATA_DIR / "posts.jsonl"

# Horários do dia no fuso de Brasília (UTC-3 fixo; o Brasil não tem horário de verão).
FUSO = timezone(timedelta(hours=-3))
HORARIOS_PADRAO = "08:00,12:00,19:00"


def _agora() -> datetime:
    return datetime.now(FUSO)


def _ler() -> list[dict]:
    if not ARQUIVO.exists():
        return []
    itens = []
    for linha in ARQUIVO.read_text(encoding="utf-8").splitlines():
        try:
            itens.append(json.loads(linha))
        except json.JSONDecodeError:
            continue
    return itens


def _gravar(itens: list[dict]) -> None:
    ARQUIVO.write_text(
        "\n".join(json.dumps(item, ensure_ascii=False) for item in itens) + ("\n" if itens else ""),
        encoding="utf-8",
    )


def _salvar(itens: list[dict]) -> None:
    _gravar(itens)


def horarios() -> list[str]:
    bruto = os.environ.get("POST_HORARIOS", HORARIOS_PADRAO)
    return [h.strip() for h in bruto.split(",") if h.strip()]


def _slots_do_dia(dia: datetime) -> list[datetime]:
    slots = []
    for hora in horarios():
        try:
            h, m = (int(p) for p in hora.split(":"))
        except (ValueError, TypeError):
            continue
        slots.append(dia.replace(hour=h, minute=m, second=0, microsecond=0))
    return sorted(slots)


def _ocupados() -> set[str]:
    """Horários já tomados por posts ainda na fila."""
    return {i["quando"] for i in _ler() if i.get("status") == "fila"}


def proximo_horario_livre(depois_de: datetime | None = None) -> str | None:
    """Próximo slot configurado que ainda não tem post na fila."""
    base = depois_de or _agora()
    ocupados = _ocupados()
    for passo in range(0, 60):
        dia = (base + timedelta(days=passo)).replace(hour=0, minute=0, second=0, microsecond=0)
        for slot in _slots_do_dia(dia):
            if slot <= base:
                continue
            iso = slot.isoformat(timespec="seconds")
            if iso not in ocupados:
                return iso
    return None


def listar() -> list[dict]:
    return sorted(_ler(), key=lambda i: i.get("quando") or "", reverse=True)


def fila() -> list[dict]:
    return sorted(
        (i for i in _ler() if i.get("status") == "fila"),
        key=lambda i: i.get("quando") or "",
    )


def pendentes(agora: datetime | None = None) -> list[dict]:
    limite = (agora or _agora()).isoformat(timespec="seconds")
    return [i for i in fila() if i.get("quando") and i["quando"] <= limite]


def por_id(post_id: str) -> dict | None:
    for item in _ler():
        if item.get("id") == post_id:
            return item
    return None


def agendar(imagem: str, legenda: str, quando: str | None = None) -> dict:
    """Entra na fila. Sem horário, pega o próximo slot livre."""
    if not quando:
        quando = proximo_horario_livre()
        if quando is None:
            raise ValueError("nenhum horário livre nos próximos 60 dias")
    item = {
        "id": uuid.uuid4().hex[:12],
        "imagem": imagem,
        "legenda": legenda,
        "quando": quando,
        "status": "fila",
        "erro": "",
        "publicado_em": "",
        "criado_em": _agora().isoformat(timespec="seconds"),
    }
    itens = _ler()
    itens.append(item)
    _salvar(itens)
    return item


def _atualizar(post_id: str, **campos) -> bool:
    itens = _ler()
    for atual in itens:
        if atual.get("id") == post_id:
            atual.update(campos)
            _salvar(itens)
            return True
    return False


def cancelar(post_id: str) -> bool:
    return _atualizar(post_id, status="cancelado")


def excluir(post_id: str) -> bool:
    itens = _ler()
    restantes = [i for i in itens if i.get("id") != post_id]
    if len(restantes) == len(itens):
        return False
    _salvar(restantes)
    return True


def marcar_publicado(post_id: str) -> None:
    _atualizar(post_id, status="publicado", publicado_em=_agora().isoformat(timespec="seconds"), erro="")


def marcar_erro(post_id: str, erro: str) -> None:
    _atualizar(post_id, status="erro", erro=erro[:300])


def reordenar(post_id: str) -> str | None:
    """Empurra um post de erro de volta para o próximo slot livre."""
    novo = proximo_horario_livre()
    if novo is None:
        return None
    _atualizar(post_id, status="fila", quando=novo, erro="")
    return novo
