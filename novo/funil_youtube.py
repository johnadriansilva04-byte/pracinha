"""Funil de comentários do YouTube: palavra-gatilho, resposta pública.

No YouTube não existe direct: quem comenta a palavra recebe a
resposta no próprio comentário, com o link liberado na hora. As
mesmas gatilhas do Instagram valem — vitrine pela palavra dela,
curso grátis pelo tema, produto pelo catálogo de vendas. Produto
com checkout Mercado Pago não solta link em comentário: o funil
direciona pro direct do Instagram, onde o checkout fecha.

Recibo por comentário no cofre (youtube-comentarios.json): thread
já respondida ou já registrada nunca recebe de novo (Lei 1).
"""
import json
import os
import random
import re
import threading
import time
import urllib.request
from datetime import datetime

import cofre
import vendas
import vitrine

from . import grade, youtube

OBJETO = "youtube-comentarios.json"
RESPOSTA_MAX_DIA = 60          # teto de respostas/dia: spam é ban
VARREDURA_SEG = 300

_RESPOSTAS_VITRINE = (
    "Vitrine liberada: {link}\nGarimpo de achadinho todo dia — e no "
    "Instagram @{ig} rola mais coisa.",
    "Toma o link da vitrine: {link}\nSeguindo o Pracinha no "
    "Instagram @{ig} você não perde nada.",
)
_RESPOSTAS_CURSOS = (
    "Curso grátis dos hackers do bem: {link}\nQuem quiser ir além, "
    "o Instagram @{ig} tem o resto.",
)
_RESPOSTAS_EBOOK = (
    "Ebook na mão: {link}\nO Método Pracinha — análise, conformidade "
    "e leitura de disputas. No Instagram @{ig} tem o bastidor.",
    "Tá aqui o ebook: {link}\nMétodo Pracinha completo. E no "
    "Instagram @{ig} rola conteúdo todo dia.",
)
_RESPOSTAS_PRODUTO = (
    "Boa! O checkout fecha no direct do Instagram — segue "
    "@{ig}, me chama lá e eu te mando o link de pagamento na hora.",
    "Quase lá: compra fecha no direct do Instagram. Segue @{ig} "
    "e escreve que eu já te mando o link.",
)
_RESPOSTAS_GENERICO = (
    "Valeu pelo comentário! Mais conteúdo toda semana no canal — "
    "e no Instagram @{ig} tem o bastidor.",
)


def _instagram() -> str:
    return (os.environ.get("INSTAGRAM_ARROBA")
            or os.environ.get("IG_USUARIO")
            or "el_john_john04").strip().lstrip("@")


def _links_estaticos() -> dict:
    """Gatilhos com link público direto: vitrine e curso grátis."""
    saida = {}
    for item in vitrine.vitrines():
        if item.get("link"):
            saida[item["palavra"].lower()] = item["link"]
            saida[item["nome"].lower()] = item["link"]
    hackers = (os.environ.get("HACKERS_LINK") or "").strip()
    if hackers:
        saida["hackers"] = hackers
        saida["curso gratis"] = hackers
        saida["curso gratuito"] = hackers
    # ebook tem página pública de venda: o link pode sair no comentário
    metodo = (os.environ.get("METODO_LINK")
              or "https://pracinha.online/metodo").strip()
    if metodo:
        for gatilho in ("metodo", "ebook", "manual", "apostila"):
            saida[gatilho] = metodo
    return saida


# Gatilhos que não têm link público: o funil responde direcionando
# pro direct do Instagram, onde a fila do beta e o checkout fecham.
_GATILHOS_DM = (
    "adota", "adocao", "adoção", "beta", "fila",
    "lista de espera", "inscricao", "inscrição", "codigo fonte",
)


def classificar(texto: str) -> tuple[str, str]:
    """(tipo, link) do que o comentário pediu. Vazio = não é funil."""
    baixo = " ".join(str(texto or "").lower().split())
    if not baixo:
        return "", ""
    # vitrine primeiro: palavra própria vale mais que intenção genérica
    nome_vitrine = vitrine.por_palavra(texto)
    if nome_vitrine:
        item = next((v for v in vitrine.vitrines()
                     if v["nome"] == nome_vitrine), None)
        if item and item.get("link"):
            return "vitrine", item["link"]
    for gatilho, link in _links_estaticos().items():
        if re.search(rf"\b{re.escape(gatilho)}\b", baixo):
            if "hackers" in gatilho or "curso" in gatilho:
                return "curso", link
            if gatilho in ("metodo", "ebook", "manual", "apostila"):
                return "ebook", link
            return "vitrine", link
    for gatilho in _GATILHOS_DM:
        if re.search(rf"\b{re.escape(gatilho)}\b", baixo):
            return "produto", ""
    # intenção de compra do catálogo (mesmas regras do direct)
    if vendas.detecta_intencao(texto):
        return "produto", ""
    return "", ""


def resposta_para(tipo: str, link: str = "") -> str:
    ig = _instagram()
    if tipo == "vitrine":
        return random.choice(_RESPOSTAS_VITRINE).format(
            link=link, ig=ig)
    if tipo == "curso":
        return random.choice(_RESPOSTAS_CURSOS).format(link=link, ig=ig)
    if tipo == "ebook":
        return random.choice(_RESPOSTAS_EBOOK).format(link=link, ig=ig)
    if tipo == "produto":
        return random.choice(_RESPOSTAS_PRODUTO).format(ig=ig)
    return random.choice(_RESPOSTAS_GENERICO).format(ig=ig)


class FunilYoutube:
    def __init__(self, cfg, fila, registro):
        self.cfg = cfg
        self.fila = fila
        self.registro = registro
        self._trava = threading.Lock()
        self._video_ids = set()
        self._video_ids_em = 0.0

    # --- recibos (cofre) ---
    def _ler(self) -> dict:
        dados = cofre.ler(self.cfg.posts_bucket, OBJETO, dict,
                          padrao={})
        return dados if isinstance(dados, dict) else {}

    def _gravar(self, dados: dict) -> None:
        cofre.gravar(self.cfg.posts_bucket, OBJETO, dados)

    def _respostas_hoje(self) -> int:
        hoje = datetime.now(grade.FUSO).date().isoformat()
        return sum(1 for r in self._ler().values()
                   if str(r.get("quando") or "")[:10] == hoje)

    # --- vídeos nossos: só o que a casa publicou ---
    def _ids_nossos(self) -> set:
        if time.time() - self._video_ids_em < 600 and self._video_ids:
            return self._video_ids
        ids = set()
        try:
            for item in (self.fila.publicados() or []):
                for marca in (item.get("recibos") or {}).values():
                    achado = re.search(r"v=([\w-]{6,})", str(marca or ""))
                    if achado:
                        ids.add(achado.group(1))
        except Exception as exc:
            self.registro.gravar("ytfunil", "ERRO_LEITURA",
                                 str(exc)[:200])
        # longos publicados moram em outro registro; o motor devolve
        # video_id — varre o objeto de roteiros também
        try:
            dados = cofre.ler(self.cfg.posts_bucket,
                              "longo-roteiros.json", list, padrao=[])
            for item in dados or []:
                if item.get("video_id"):
                    ids.add(str(item["video_id"]))
                achado = re.search(r"v=([\w-]{6,})",
                                   str(item.get("youtube") or ""))
                if achado:
                    ids.add(achado.group(1))
        except Exception:
            pass
        self._video_ids = ids
        self._video_ids_em = time.time()
        return ids

    def varrer(self) -> dict:
        """Uma passada: comentários novos -> resposta classificada."""
        resumo = {"comentarios": 0, "respondidos": 0, "ignorados": 0,
                  "erro": "", "quando":
                  datetime.now(grade.FUSO).isoformat(timespec="seconds")}
        try:
            if not youtube.autorizado():
                resumo["erro"] = "youtube sem autorização"
                return resumo
        except Exception as exc:
            resumo["erro"] = str(exc)[:200]
            return resumo
        try:
            threads = youtube.comentarios(maximo=30)
        except Exception as exc:
            resumo["erro"] = f"listar comentários: {exc}"[:300]
            self.registro.gravar("ytfunil", "ERRO_ALTO", resumo["erro"])
            return resumo
        nossos = self._ids_nossos()
        recibos = self._ler()
        respondidos_hoje = self._respostas_hoje()
        for thread in threads:
            resumo["comentarios"] += 1
            cid = str(thread.get("comentario_id") or "")
            tid = str(thread.get("thread_id") or "")
            if not cid or not tid:
                continue
            if cid in recibos or thread.get("respondeu"):
                resumo["ignorados"] += 1
                continue
            # só vídeo nosso: canal pode ter coisa de fora do Pracinha
            vid = str(thread.get("video_id") or "")
            if nossos and vid and vid not in nossos:
                resumo["ignorados"] += 1
                continue
            tipo, link = classificar(thread.get("texto") or "")
            if not tipo:
                resumo["ignorados"] += 1
                continue
            if respondidos_hoje >= RESPOSTA_MAX_DIA:
                resumo["erro"] = f"teto de {RESPOSTA_MAX_DIA} respostas/dia"
                break
            try:
                # parentId é o id do COMENTÁRIO, não do thread:
                # mandar thread_id aqui devolvia HTTP 400 sempre.
                youtube.responder(cid, resposta_para(tipo, link))
            except Exception as exc:
                self.registro.gravar(
                    "ytfunil", "ERRO_RESPOSTA",
                    f"{cid}: {exc}"[:300], cid)
                continue
            recibos[cid] = {
                "thread_id": tid, "video_id": vid, "tipo": tipo,
                "autor": thread.get("autor") or "",
                "texto": (thread.get("texto") or "")[:300],
                "quando": datetime.now(grade.FUSO)
                .isoformat(timespec="seconds")}
            respondidos_hoje += 1
            resumo["respondidos"] += 1
            self.registro.gravar("ytfunil", "RESPONDEU",
                                 f"{tipo} {cid}", cid)
        if resumo["respondidos"]:
            with self._trava:
                self._gravar(recibos)
        return resumo
