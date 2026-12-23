"""Sentinela de emergência: quando o dono não responde, os vídeos
que ele gravou assumem a grade.

Espaço reservado no Supabase: o bucket público de posts
(POSTS_BUCKET_PUBLICO, padrão "posts"), prefixo EMERGENCIA_PREFIX
(padrão "emergencia/"). O dono sobe os mp4 lá quando gravar — a
sentinela publica um por dia no horário EMERGENCIA_HORA enquanto a
ausência ou a emergência manual estiver ativa.

Ativa quando: o protocolo de presença declara ausência
(novo/presenca.py) OU o dono liga o modo emergência na mão
(ligar()). Sem vídeo na pasta, avisa o dono uma vez ao dia e não
publica nada — espaço vazio nunca vira post vazio.
"""
import os
import threading
from datetime import datetime, timedelta

import httpx

import cofre

from . import grade, presenca

OBJETO = "emergencia.json"
AVISO_OBJETO = "emergencia-aviso.json"
FUSO = grade.FUSO

EXTENSOES = (".mp4", ".mov", ".webm", ".m4v")
PEDIDO = (
    "O doutor não respondeu à conferência de presença e o protocolo "
    "de ausência foi ativado.\n\n"
    "Se você falou com ele nos últimos dias, comenta aqui: quando, "
    "onde e como. Um \"está bem\" já ajuda — é o que a conferência "
    "não conseguiu confirmar.\n\n"
    "Cada informação fica registrada no canal, com data, para a "
    "revisão. Nada é apagado."
)

_TRAVA = threading.Lock()


def _bucket() -> str:
    return (os.environ.get("POSTS_BUCKET") or "docs").strip()


def _vazio() -> dict:
    return {"ligado": False, "motivo": "", "desde": "",
            "ligado_por": ""}


def _ler() -> dict:
    dados = cofre.ler(_bucket(), OBJETO, dict, padrao={})
    return {**_vazio(), **(dados if isinstance(dados, dict) else {})}


def _gravar(dados: dict) -> None:
    cofre.gravar(_bucket(), OBJETO, dados)


def _cfg_video() -> tuple[str, str, str, str]:
    """(url do supabase, chave, bucket público, prefixo) das peças."""
    url = (os.environ.get("SUPABASE_URL") or "").strip().rstrip("/")
    chave = (os.environ.get("SUPABASE_KEY") or "").strip()
    bucket = (os.environ.get("POSTS_BUCKET_PUBLICO") or "posts").strip()
    prefixo = (os.environ.get("EMERGENCIA_PREFIX") or "emergencia/")
    if not prefixo.endswith("/"):
        prefixo += "/"
    return url, chave, bucket, prefixo


def _hora_emergencia() -> tuple[int, int]:
    try:
        h, m = (int(x) for x in
                (os.environ.get("EMERGENCIA_HORA") or "19:00").split(":"))
        return h, m
    except Exception:
        return 19, 0


def estado() -> dict:
    dados = _ler()
    return {
        "ligado": bool(dados.get("ligado")),
        "motivo": dados.get("motivo") or "",
        "desde": dados.get("desde") or "",
        "por": dados.get("ligado_por") or "",
        "ausencia": presenca.ativa(),
        "ativo": ativo(),
    }


def ativo() -> bool:
    """Sentinela ligada: manual ou ausência declarada."""
    try:
        return bool(_ler().get("ligado")) or presenca.ativa()
    except Exception:
        return False


def ligar(motivo: str = "", por: str = "dono") -> dict:
    with _TRAVA:
        dados = _ler()
        dados.update(ligado=True, motivo=(motivo or "")[:300],
                     desde=datetime.now(FUSO).isoformat(timespec="seconds"),
                     ligado_por=por)
        _gravar(dados)
    return estado()


def desligar() -> dict:
    with _TRAVA:
        dados = _ler()
        dados.update(ligado=False, motivo="", desde="", ligado_por="")
        _gravar(dados)
    return estado()


def _listar_videos() -> list[dict]:
    """mp4s da pasta de emergência no bucket público, em ordem."""
    url, chave, bucket, prefixo = _cfg_video()
    if not (url and chave):
        return []
    try:
        r = httpx.post(
            f"{url}/storage/v1/object/list/{bucket}",
            json={"prefix": prefixo, "limit": 100, "offset": 0,
                  "sortBy": {"column": "name", "order": "asc"}},
            headers={"apikey": chave,
                     "Authorization": f"Bearer {chave}"},
            timeout=20)
        if r.status_code >= 300:
            return []
        itens = r.json() if isinstance(r.json(), list) else []
    except Exception:
        return []
    saida = []
    for item in itens:
        nome = str(item.get("name") or "")
        if item.get("id") is None and not nome:
            continue
        if not nome.lower().endswith(EXTENSOES):
            continue
        saida.append({
            "nome": nome,
            "url": f"{url}/storage/v1/object/public/{bucket}/"
                   f"{prefixo}{nome}",
        })
    return saida


def _ja_publicados(fila) -> set:
    try:
        return {str(i.get("imagem") or "")
                for i in (fila.publicados() or [])}
    except Exception:
        return set()


def _na_fila(fila) -> bool:
    try:
        for item in fila.itens():
            if item.get("serie") == "emergencia" \
                    and item.get("status") in ("fila", "publicado"):
                return True
    except Exception:
        pass
    return False


def _proximo_horario(agora: datetime) -> str:
    """Próxima EMERGENCIA_HORA: hoje se ainda dá, senão amanhã."""
    h, m = _hora_emergencia()
    alvo = agora.replace(hour=h, minute=m, second=0, microsecond=0)
    if alvo <= agora + timedelta(minutes=30):
        alvo += timedelta(days=1)
    return alvo.isoformat(timespec="seconds")


def _avisar_vazio_uma_vez(registro) -> None:
    """Sentinela ativa sem vídeo: acorda o dono uma vez por dia."""
    dados = cofre.ler(_bucket(), AVISO_OBJETO, dict, padrao={})
    hoje = datetime.now(FUSO).date().isoformat()
    if (dados or {}).get("ultimo_aviso") == hoje:
        return
    cofre.gravar(_bucket(), AVISO_OBJETO, {"ultimo_aviso": hoje})
    chat = presenca.chat_dono()
    if chat:
        presenca._api("sendMessage", {
            "chat_id": chat,
            "text": "⚠️ <b>Sentinela ativa, sem munição</b>\n\n"
                    "A pasta <code>emergencia/</code> do Supabase está "
                    "vazia — não tenho vídeo gravado pra assumir a "
                    "grade.\n\n"
                    "Quando gravar os vídeos, sobe lá que eu disparo "
                    "sozinho.",
            "parse_mode": "HTML"})
    if registro:
        registro.gravar("emergencia", "VAIO", "pasta de videos vazia")


def tick(cfg, fila, registro, agora: datetime | None = None) -> dict:
    """Uma volta: ativa + vídeo novo + nada na fila = enfileira um."""
    agora = agora or datetime.now(FUSO)
    resumo = {"ativo": False, "acao": "", "quando": agora.isoformat()}
    try:
        if not ativo():
            return resumo
        resumo["ativo"] = True
        if _na_fila(fila):
            resumo["acao"] = "ja_na_fila"
            return resumo
        videos = _listar_videos()
        if not videos:
            resumo["acao"] = "sem_video"
            _avisar_vazio_uma_vez(registro)
            return resumo
        publicados = _ja_publicados(fila)
        video = next((v for v in videos if v["url"] not in publicados),
                     None)
        if not video:
            resumo["acao"] = "rodou_tudo"
            return resumo
        # Nome do arquivo na legenda: duas peças nunca têm a mesma
        # descrição (a trava da fila barra repetida).
        episodio = {
            "chave": f"emergencia-{video['nome'][:60]}",
            "video": video["url"],
            "legenda": (f"Comunicado do Pracinha — {video['nome']}\n\n"
                        + PEDIDO + "\n\n#emergencia #pracinha"),
            "serie": "emergencia",
            "quando": _proximo_horario(agora),
            "tema": "",
            "capa": "",
            "origem": "sentinela",
        }
        if fila.enfileirar(episodio):
            resumo["acao"] = "enfileirou"
            resumo["video"] = video["nome"]
            resumo["quando_post"] = episodio["quando"]
            if registro:
                registro.gravar("emergencia", "ENFILEIROU",
                                f"{video['nome']} -> {episodio['quando']}")
        else:
            resumo["acao"] = "ja_existia"
    except Exception as exc:
        resumo["erro"] = str(exc)[:200]
        if registro:
            registro.gravar("emergencia", "ERRO_ALTO", str(exc)[:300])
    return resumo
