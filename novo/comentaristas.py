"""Tabelinha de quem comentou (ordem do dono 26/12/2026).

Quem comentou num vídeo e depois chama no direct/Telegram tem
que ser conhecido: plataforma, usuário, vídeo/tema, palavra,
comentário, resposta dada e ofertas já recebidas — pra
personalizar a abertura e nunca repetir oferta.

Mora no cofre (comentaristas.json), mesmo caminho dos recibos.
Backfill automático a partir dos recibos que já existem
(youtube-comentarios.json / webhook-comentarios-vistos.json):
os comentários de hoje entram sozinhos na primeira volta.
"""
import os
import re
import threading
import unicodedata
from datetime import datetime, timezone

import cofre

OBJETO = "comentaristas.json"
_TRAVA = threading.Lock()
_MAX_HISTORICO = 20


def _bucket(bucket=""):
    return bucket or os.environ.get("POSTS_BUCKET", "docs")


def normalizar_usuario(usuario):
    return str(usuario or "").strip().lstrip("@").lower()


def chave(plataforma, usuario):
    return f"{str(plataforma or '').strip().lower()}:" \
           f"{normalizar_usuario(usuario)}"


def _agora():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def aplicar(dados, plataforma, usuario, video="", tema="",
            palavra="", comentario="", resposta="", oferta="",
            comentario_id="", quando=""):
    """Registra na tabelinha (puro, testável). Idempotente por
    comentario_id: o mesmo comentário nunca entra duas vezes."""
    dados = dados if isinstance(dados, dict) else {}
    usuario_norm = normalizar_usuario(usuario)
    if not usuario_norm:
        return dados, False
    k = chave(plataforma, usuario)
    entrada = dados.get(k) or {
        "plataforma": str(plataforma or "").strip().lower(),
        "usuario": usuario_norm, "historico": [], "ofertas": []}
    historico = entrada.setdefault("historico", [])
    if comentario_id and any(
            h.get("comentario_id") == comentario_id
            for h in historico):
        dados[k] = entrada
        return dados, False
    historico.append({
        "comentario_id": str(comentario_id or ""),
        "video": str(video or ""), "tema": str(tema or "")[:160],
        "palavra": str(palavra or "").upper(),
        "comentario": str(comentario or "")[:300],
        "resposta": str(resposta or "")[:500],
        "quando": quando or _agora()})
    entrada["historico"] = historico[-_MAX_HISTORICO:]
    ofertas = entrada.setdefault("ofertas", [])
    if oferta and oferta not in ofertas:
        ofertas.append(oferta)
    entrada["ultimo_em"] = quando or _agora()
    dados[k] = entrada
    return dados, True


def ler(bucket=""):
    dados = cofre.ler(_bucket(bucket), OBJETO, dict, padrao={})
    return dados if isinstance(dados, dict) else {}


def registrar(plataforma, usuario, bucket="", **campos):
    """Grava no cofre depois da resposta confirmada. Falha de
    cofre não derruba o funil: devolve False e segue."""
    try:
        with _TRAVA:
            dados, novo = aplicar(ler(bucket), plataforma, usuario,
                                  **campos)
            if novo:
                cofre.gravar(_bucket(bucket), OBJETO, dados)
            return novo
    except Exception as exc:
        print(f"[comentaristas] registrar falhou: {exc}", flush=True)
        return False


def buscar(usuario, bucket="", plataforma=""):
    """Entrada de quem comentou, por usuário (qualquer plataforma
    se não disser qual — quem comentou no YouTube chama no IG)."""
    alvo = normalizar_usuario(usuario)
    if not alvo:
        return None
    dados = ler(bucket)
    if plataforma:
        return dados.get(chave(plataforma, usuario))
    for entrada in dados.values():
        if isinstance(entrada, dict) and \
                normalizar_usuario(entrada.get("usuario")) == alvo:
            return entrada
    return None


def reconhecimento(entrada):
    """Frase curta pra abertura personalizada, ou ''."""
    if not entrada:
        return ""
    historico = entrada.get("historico") or []
    if not historico:
        return ""
    ultimo = historico[-1]
    palavra = ultimo.get("palavra") or ""
    tema = ultimo.get("tema") or ""
    onde = f" no vídeo de {tema}" if tema else ""
    if palavra:
        return f"tu comentou {palavra}{onde}"
    return f"tu comentou{onde}"


def ja_recebeu_oferta(entrada, oferta):
    return bool(entrada and oferta
                and oferta in (entrada.get("ofertas") or []))


def respostas_recentes(bucket="", video="", tema="", limite=8):
    """Formulações já usadas (mesmo vídeo/tema primeiro) — a
    geração de incógnita exclui repetição a partir daqui."""
    saida = []
    for entrada in ler(bucket).values():
        if not isinstance(entrada, dict):
            continue
        for h in entrada.get("historico") or []:
            if not h.get("resposta"):
                continue
            mesmo = (video and h.get("video") == video) or \
                    (tema and h.get("tema") == tema)
            (saida.insert(0, h["resposta"]) if mesmo
             else saida.append(h["resposta"]))
    return saida[:limite]


def backfill(bucket="", recibos_youtube=None, vistos_instagram=None):
    """Importa os recibos antigos pra tabelinha, sem duplicar.
    Devolve quantos entraram."""
    entraram = 0
    try:
        with _TRAVA:
            dados = ler(bucket)
            for cid, r in (recibos_youtube or {}).items():
                if not isinstance(r, dict) or not r.get("autor"):
                    continue
                dados, novo = aplicar(
                    dados, "youtube", r["autor"],
                    video=r.get("video_id") or "",
                    palavra=(r.get("palavra") or r.get("tipo") or ""),
                    comentario=r.get("texto") or "",
                    resposta=r.get("resposta") or "",
                    comentario_id=str(cid),
                    quando=r.get("quando") or "")
                entraram += int(novo)
            for v in vistos_instagram or []:
                if not isinstance(v, dict) or not v.get("autor"):
                    continue
                dados, novo = aplicar(
                    dados, "instagram", v["autor"],
                    palavra=v.get("palavra") or "",
                    comentario=v.get("texto") or "",
                    resposta=v.get("resposta") or "",
                    comentario_id=str(v.get("id") or ""),
                    quando=v.get("quando") or "")
                entraram += int(novo)
            if entraram:
                cofre.gravar(_bucket(bucket), OBJETO, dados)
    except Exception as exc:
        print(f"[comentaristas] backfill falhou: {exc}", flush=True)
    return entraram


def _sem_acento(texto):
    return "".join(c for c in unicodedata.normalize(
        "NFKD", str(texto or "")) if not unicodedata.combining(c))


def mesma_formulacao(a, b):
    """True se duas formulações são a mesma pergunta repetida."""
    def norm(t):
        return re.sub(r"[^a-z0-9 ]", " ",
                      _sem_acento(t).lower()).split()
    ta, tb = set(norm(a)), set(norm(b))
    if not ta or not tb:
        return False
    return len(ta & tb) / max(len(ta), len(tb)) >= 0.7
