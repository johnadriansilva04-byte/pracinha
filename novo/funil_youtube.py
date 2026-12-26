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
import asyncio
import json
import os
import random
import re
import threading
import time
import urllib.request
from datetime import datetime

import brain
import cofre
import vendas
import vitrine

from . import grade, ofertas, webhook, youtube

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
    "Boa — é esse tipo de contradição que eu caço aqui todo dia. "
    "Quer o resto? Me chama no direct do Instagram @{ig} que eu "
    "te mando.",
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
    # palavra de série: a mesma do vídeo, com a oferta daquela série
    tipo_serie, link_serie = ofertas.para_palavra(texto)
    if tipo_serie:
        return tipo_serie, link_serie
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


# Frases de robô genérico que o cérebro soltava (26/12: "concordo
# plenamente", "tema importante", "posso te ajudar a encontrar
# informações") — resposta assim não converte ninguém.
_FRASES_FRACAS = (
    "concordo plenamente", "tema importante", "posso te ajudar",
    "posso ajudar", "obrigado pelo comentário",
    "vale pelo comentário", "valeu pelo comentário",
    "engenharia social por trás",
)


def _fecho(tipo: str, link: str) -> str:
    """Fecho garantido por código: o cérebro não decide se chama
    pro direct — quem comentou a palavra recebe o próximo passo."""
    ig = _instagram()
    if tipo in ("vitrine", "curso") and link:
        return f"Tá aqui: {link} — e no Instagram @{ig} tem mais."
    if tipo == "ebook":
        return (f"O Método tá aqui: {link or 'https://pracinha.online/metodo'} "
                f"— ou me chama no direct do Instagram @{ig}.")
    if tipo in ("produto", "cta"):
        return (f"Me chama no direct do Instagram @{ig} que eu te "
                "mando o link e fecho contigo por lá. Quer que eu "
                "te mande?")
    return (f"Quer o resto? Me chama no direct do Instagram @{ig} "
            "que eu te mando.")


def _fechar_resposta(texto: str, tipo: str, link: str) -> str:
    """Confere a saída do cérebro: sem bullet, sem frase fraca
    sozinha e com o fecho do funil sempre presente."""
    limpo = " ".join(
        linha.strip().lstrip("-• ").strip()
        for linha in str(texto or "").splitlines() if linha.strip())
    if not limpo or any(f in limpo.lower() for f in _FRASES_FRACAS):
        return resposta_para(tipo, link)
    fecho = _fecho(tipo, link)
    if _instagram().lower() in limpo.lower() or (link and link in limpo):
        return limpo
    return f"{limpo} {fecho}"


def _responder_texto(texto: str, tipo: str, link: str,
                     cta: str = "", palavra: str = "") -> str:
    """Lê o comentário e responde o que ele falou (cérebro da casa).

    Sem modelo ou com falha, cai na resposta de funil de sempre —
    e comentário sem gatilho nenhum fica sem resposta, como antes.
    """
    extra = ("Você está respondendo PUBLICAMENTE a um comentário no "
             "YouTube, em nome do Pracinha. Regras: 1 a 3 frases, "
             "tom da casa, responda ao que a pessoa disse de verdade, "
             "sem inventar fato, preço ou link. Proibido: bullet, "
             "'concordo plenamente', 'tema importante', 'posso te "
             "ajudar' e qualquer frase que sirva pra qualquer "
             "comentário. Primeira frase toma posição sobre o que "
             "ela falou; a última é pergunta respondível ou o "
             "chamado pro direct. ")
    if tipo == "vitrine" and link:
        extra += f"Ela pediu vitrine/produto: mande este link {link}. "
    elif tipo == "ebook":
        extra += "Ela pediu o método/ebook: preço R$ 49,99, checkout no Instagram. "
    elif tipo == "curso":
        extra += f"Ela pediu o curso: mande este link {link}. "
    elif tipo == "produto":
        extra += "Ela quer comprar: checkout no Instagram, nunca solta link de pagamento em comentário. "
    elif tipo == "cta":
        extra += (f"Ela comentou '{palavra}', a palavra que o vídeo "
                  f"pediu. A promessa era mandar isto: '{cta}'. No "
                  "YouTube não existe direct: entregue o material "
                  "direto na resposta, em no máximo 3 frases, e "
                  f"feche apontando o Instagram @{_instagram()} ou o "
                  "Método. ")
    else:
        extra += ("Se fizer sentido no fim, ofereça o Método Pracinha "
                  "ou a vitrine; se não fizer, responda só o comentário. ")
    try:
        bruto = asyncio.run(brain.generate_reply(
            texto, channel="youtube", extra=extra,
            recent=[resposta_para(tipo, link)] if tipo else None))
        return _fechar_resposta(bruto, tipo, link)
    except Exception as exc:
        print(f"[ytfunil] cérebro falhou, caindo no fixo: {exc}",
              flush=True)
        return resposta_para(tipo, link) if tipo else ""


class FunilYoutube:
    def __init__(self, cfg, fila, registro):
        self.cfg = cfg
        self.fila = fila
        self.registro = registro
        self._trava = threading.Lock()
        self._video_ids = set()
        self._video_ids_em = 0.0
        self._canal_titulo = ""
        self._canal_em = 0.0
        self._legendas = {}

    def _legenda_video(self, video_id: str) -> str:
        """Descrição do vídeo (cache por id): é nela que mora a
        palavra prometida no 'Comenta a palavra X'."""
        if not video_id:
            return ""
        if video_id in self._legendas:
            return self._legendas[video_id]
        legenda = ""
        try:
            dados = youtube._get_api(
                "videos", {"part": "snippet", "id": video_id})
            itens = dados.get("items") or []
            legenda = str(((itens[0].get("snippet") or {})
                           .get("description") or "") if itens else "")
        except Exception:
            legenda = ""
        if len(self._legendas) > 200:
            self._legendas.clear()
        self._legendas[video_id] = legenda
        return legenda

    def _material_cta(self, palavra: str, legenda: str) -> str:
        """O 'resto' que o vídeo prometeu no direct — mesmo material
        que o funil do Instagram manda, aqui entregue em público."""
        dados = webhook.FUNIL.get(palavra)
        if dados:
            return str(dados.get("material") or "")
        tema = re.split(r"[Cc]omenta a palavra", legenda or "")[0].strip()
        return tema or "o resto que o vídeo prometeu"

    def _autor_e_nosso(self, autor: str) -> bool:
        """Autor é a conta do canal ou o dono? Compara com o título
        do canal e com a lista YT_SKIP_AUTORES (handle do dono)."""
        nome = (autor or "").strip().lower().lstrip("@")
        if not nome:
            return False
        pular = {a.strip().lower().lstrip("@")
                 for a in (os.environ.get("YT_SKIP_AUTORES") or "")
                 .split(",") if a.strip()}
        if nome in pular or any(p in nome for p in pular):
            return True
        if time.time() - self._canal_em > 600:
            try:
                dados = youtube._get_api(
                    "channels", {"part": "snippet", "mine": "true"})
                itens = dados.get("items") or []
                self._canal_titulo = str(
                    ((itens[0].get("snippet") or {}).get("title") or "")
                    if itens else "")
            except Exception:
                self._canal_titulo = ""
            self._canal_em = time.time()
        titulo = self._canal_titulo.strip().lower()
        return bool(titulo and titulo in nome)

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
            # Comentário da própria casa não recebe resposta do bot:
            # evita o Pracinha conversando consigo mesmo.
            if self._autor_e_nosso(thread.get("autor") or ""):
                resumo["ignorados"] += 1
                continue
            texto = thread.get("texto") or ""
            if len(texto.split()) < 2:
                resumo["ignorados"] += 1
                continue
            # Palavra prometida no vídeo vale mais que gatilho solto:
            # "Comenta a palavra NATAL" vira entrega do material.
            legenda = self._legenda_video(thread.get("video_id") or "")
            palavra = webhook.casou_cta(texto, legenda) if legenda else ""
            tipo, link = classificar(texto)
            cta, palavra_cta = "", ""
            if palavra:
                tipo = "cta"
                palavra_cta = palavra
                cta = self._material_cta(palavra, legenda)
            resposta = _responder_texto(texto, tipo, link,
                                        cta=cta, palavra=palavra_cta)
            if not resposta:
                resumo["ignorados"] += 1
                continue
            if respondidos_hoje >= RESPOSTA_MAX_DIA:
                resumo["erro"] = f"teto de {RESPOSTA_MAX_DIA} respostas/dia"
                break
            try:
                # parentId é o id do COMENTÁRIO, não do thread:
                # mandar thread_id aqui devolvia HTTP 400 sempre.
                youtube.responder(cid, resposta)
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
