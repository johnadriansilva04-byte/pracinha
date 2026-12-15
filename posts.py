"""Fila de posts do feed: o dono joga foto + legenda e o sistema publica sozinho.

Cada post guarda a imagem (URL pública), a legenda, o horário marcado e o status.
Quem não marca horário entra no próximo slot livre configurado em POST_HORARIOS.

A fila vive no bucket privado do Supabase, porque o disco do Render é apagado a
cada publicação. O arquivo local fica só como reserva quando o Supabase falha.
"""

import json
import os
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

DATA_DIR = Path(os.environ.get("DATA_DIR", str(Path(__file__).parent)))
ARQUIVO = DATA_DIR / "posts.jsonl"
COFRE = os.environ.get("POSTS_BUCKET", "docs")
OBJETO = os.environ.get("POSTS_OBJETO", "fila-posts.json")

# Uma leitura-alteração-gravação por vez: sem isso, dois pedidos simultâneos
# (webhook, tique do cron e painel) apagam o post que o outro acabou de incluir.
_TRAVA = threading.Lock()

# Horários do dia no fuso de Brasília (UTC-3 fixo; o Brasil não tem horário de verão).
FUSO = timezone(timedelta(hours=-3))
HORARIOS_PADRAO = "08:00,12:00,19:00"


def _agora() -> datetime:
    return datetime.now(FUSO)


def _cofre() -> tuple[str, str]:
    url = (os.environ.get("SUPABASE_URL") or "").strip().rstrip("/")
    chave = (os.environ.get("SUPABASE_KEY") or "").strip()
    return (url, chave) if url and chave else ("", "")


def _ler_local() -> list[dict]:
    if not ARQUIVO.exists():
        return []
    bruto = ARQUIVO.read_text(encoding="utf-8").strip()
    if not bruto:
        return []
    try:
        dados = json.loads(bruto)
    except json.JSONDecodeError:
        dados = []
        for linha in bruto.splitlines():
            try:
                dados.append(json.loads(linha))
            except json.JSONDecodeError:
                continue
    return [item for item in dados if isinstance(item, dict)] if isinstance(dados, list) else []


def _ler() -> list[dict]:
    url, chave = _cofre()
    if url:
        try:
            resposta = httpx.get(
                f"{url}/storage/v1/object/{COFRE}/{OBJETO}",
                headers={"apikey": chave, "Authorization": f"Bearer {chave}"},
                # o Storage serve cópia velha do CDN; o parâmetro novo fura esse cache
                params={"t": uuid.uuid4().hex},
                timeout=15,
            )
            if resposta.status_code == 200:
                return list(resposta.json())
        except Exception as exc:
            print(f"[posts] não li a fila no Supabase: {exc}", flush=True)
    return _ler_local()


def _gravar(itens: list[dict]) -> None:
    try:
        ARQUIVO.write_text(json.dumps(itens, ensure_ascii=False), encoding="utf-8")
    except OSError as exc:
        print(f"[posts] sem arquivo local: {exc}", flush=True)
    url, chave = _cofre()
    if not url:
        return
    try:
        resposta = httpx.post(
            f"{url}/storage/v1/object/{COFRE}/{OBJETO}",
            content=json.dumps(itens, ensure_ascii=False).encode(),
            headers={
                "apikey": chave,
                "Authorization": f"Bearer {chave}",
                "Content-Type": "application/json",
                "x-upsert": "true",
            },
            timeout=20,
        )
        if resposta.status_code >= 300:
            print(f"[posts] Supabase recusou a fila {resposta.status_code}: {resposta.text[:150]}", flush=True)
    except Exception as exc:
        print(f"[posts] não gravei a fila no Supabase: {exc}", flush=True)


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
    base = agora or _agora()
    limite = base.isoformat(timespec="seconds")
    prontos = [i for i in fila() if i.get("quando") and i["quando"] <= limite]
    travados = base - timedelta(minutes=15)
    for item in _ler():
        if item.get("status") != "publicando":
            continue
        reservado = item.get("reservado_em") or ""
        if reservado and reservado <= travados.isoformat(timespec="seconds"):
            prontos.append(item)
    return prontos


def reservar(post_id: str) -> bool:
    """Marca o post como em publicação para dois pedidos não publicarem o mesmo."""
    with _TRAVA:
        alvo = None
        itens = _ler()
        for item in itens:
            if item.get("id") == post_id:
                alvo = item
                break
        if alvo is None or alvo.get("status") not in {"fila", "publicando"}:
            return False
        alvo.update(status="publicando", reservado_em=_agora().isoformat(timespec="seconds"))
        _salvar(itens)
        return True


def por_id(post_id: str) -> dict | None:
    for item in _ler():
        if item.get("id") == post_id:
            return item
    return None


def agendar(imagem: str, legenda: str, quando: str | None = None) -> dict:
    """Entra na fila. Sem horário, pega o próximo slot livre."""
    with _TRAVA:
        return _agendar(imagem, legenda, quando)


def _agendar(imagem: str, legenda: str, quando: str | None) -> dict:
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
    with _TRAVA:
        return _atualizar_sem_trava(post_id, **campos)


def _atualizar_sem_trava(post_id: str, **campos) -> bool:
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
    with _TRAVA:
        itens = _ler()
        restantes = [i for i in itens if i.get("id") != post_id]
        if len(restantes) == len(itens):
            return False
        _salvar(restantes)
        return True


def marcar_canal(post_id: str, canais: list[str]) -> None:
    _atualizar(post_id, canais_ok=canais)


def marcar_publicado(post_id: str) -> None:
    _atualizar(post_id, status="publicado", publicado_em=_agora().isoformat(timespec="seconds"), erro="")


def marcar_erro(post_id: str, erro: str) -> None:
    _atualizar(post_id, status="erro", erro=erro[:300])


def reordenar(post_id: str) -> str | None:
    """Empurra um post de erro de volta para o próximo slot livre."""
    with _TRAVA:
        novo = proximo_horario_livre()
        if novo is None:
            return None
        _atualizar_sem_trava(post_id, status="fila", quando=novo, erro="")
        return novo
