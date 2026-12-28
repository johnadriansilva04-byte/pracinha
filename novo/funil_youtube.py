"""Funil de comentários do YouTube: palavra-gatilho, resposta pública.

Regra do dono 26/12/2026, todas as séries sem exceção: resposta
pública NÃO vende. Primeiro pergunta específica do tema, engaja,
manda seguir e chamar no direct do Instagram — oferta, preço e
link só vêm depois, no direct, quando a pessoa chamar.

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

from . import comentaristas, grade, ofertas, webhook, youtube

OBJETO = "youtube-comentarios.json"
RESPOSTA_MAX_DIA = 60          # teto de respostas/dia: spam é ban
VARREDURA_SEG = 300

# Resposta fixa de reserva: pergunta do tema + seguir + chamar no
# direct. Sem oferta, preço ou link em público (regra 26/12/2026).
_PERGUNTA_TIPO = {
    "vitrine": "O que tu tá procurando pra resolver primeiro?",
    "curso": "Tu quer aprender isso pra usar onde?",
    "ebook": "Tu já ficou sem resposta com a prova na mão?",
    "produto": "O que tu colocaria pra vender ou defender todo dia?",
    "cta": "O que disso bateu mais contigo?",
    "": "O que disso bateu mais contigo?",
}


def _pergunta(palavra: str = "", tipo: str = "",
              legenda: str = "", semente: str = "") -> str:
    # Incógnita NOVA coerente com o tema DAQUELE vídeo, gatilho
    # próprio de cada série — nunca repete a legenda nem as
    # formulações recentes (ordem do dono 26/12/2026).
    if legenda:
        return webhook.incognita(
            legenda, palavra, semente=semente,
            evitar=comentaristas.respostas_recentes(
                tema=webhook._tema_legenda(legenda)))
    dados = webhook.FUNIL.get(palavra) or webhook.FUNIL.get(
        webhook.CTA_PALAVRA.get(palavra, ""))
    if dados and dados.get("pergunta"):
        return dados["pergunta"]
    return _PERGUNTA_TIPO.get(tipo, _PERGUNTA_TIPO[""])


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
    codigo = (os.environ.get("CODIGO_LINK")
              or "https://pracinha.online/codigo").strip()
    for gatilho in ("codigo", "fila", "adota"):
        saida[gatilho] = codigo
    saida["loja"] = "https://collshp.com/pracinhafeb?view=storefront"
    saida["vitrine"] = saida["loja"]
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
            if gatilho in ("codigo", "fila", "adota"):
                return "fila", link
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


def _direcao_loja(palavra: str = "") -> str:
    # Link em comentário de Shorts não é clicável (regra do YouTube
    # desde 2023): nada de URL morta no comentário. O caminho que
    # clica é a página de links no perfil do canal, ou o direct do
    # Instagram com a palavra, onde o link chega clicável.
    palavra = (palavra or "LOJA").strip().upper() or "LOJA"
    o_que = {"LOJA": "da vitrine", "VITRINE": "da vitrine",
             "ADOTA": "da fila do Código", "CODIGO": "da fila do Código",
             "FILA": "da fila do Código", "METODO": "do ebook"}.get(
                 palavra, "da vitrine")
    return (f"O link {o_que} tá na página de links do perfil do "
            "canal — aqui no comentário ele não clica. Segue o "
            f"Pracinha no Instagram @{_instagram()} e me chama no "
            f"direct com a palavra {palavra} que eu te mando o link "
            "clicável lá.")


def resposta_para(tipo: str, link: str = "", palavra: str = "",
                  legenda: str = "", semente: str = "") -> str:
    # link fica fora de propósito: público não recebe oferta/link.
    if tipo in ("vitrine", "fila", "ebook") or palavra.strip().upper() in ("LOJA", "ADOTA", "CODIGO", "FILA", "METODO"):
        return (f"{_pergunta(palavra, tipo, legenda, semente)} "
                f"{_direcao_loja(palavra)}")
    return (f"{_pergunta(palavra, tipo, legenda, semente)} Vem pesquisar "
            "comigo e ver a prova. Segue o Pracinha no "
            f"Instagram @{_instagram()} e me chama no direct "
            "que eu te mando o resto.")


# Frases de robô genérico que o cérebro soltava (26/12: "concordo
# plenamente", "tema importante", "posso te ajudar a encontrar
# informações") — resposta assim não converte ninguém.
_FRASES_FRACAS = (
    "concordo plenamente", "tema importante", "posso te ajudar",
    "posso ajudar", "obrigado pelo comentário",
    "vale pelo comentário", "valeu pelo comentário",
    "engenharia social por trás",
)


def _fecho(tipo: str, link: str, palavra: str = "",
           legenda: str = "", semente: str = "") -> str:
    """Fecho garantido por código: incógnita do episódio +
    pesquisar junto + seguir + direct. Oferta só no direct."""
    if tipo in ("vitrine", "fila", "ebook") or palavra.strip().upper() in ("LOJA", "ADOTA", "CODIGO", "FILA", "METODO"):
        return (f"{_pergunta(palavra, tipo, legenda, semente)} "
                f"{_direcao_loja(palavra)}")
    return (f"{_pergunta(palavra, tipo, legenda, semente)} Vem pesquisar "
            "comigo e ver a prova. Segue o Pracinha no "
            f"Instagram @{_instagram()} e me chama no direct "
            "que eu te mando o resto.")


def _fechar_resposta(texto: str, tipo: str, link: str,
                     palavra: str = "", legenda: str = "",
                     semente: str = "") -> str:
    """Confere a saída do cérebro: sem bullet, sem frase fraca
    sozinha e com o fecho do funil sempre presente."""
    limpo = " ".join(
        linha.strip().lstrip("-• ").strip()
        for linha in str(texto or "").splitlines() if linha.strip())
    # Cérebro vendeu em público (link/preço/oferta): descarta e cai
    # no formato certo. Público nunca recebe oferta.
    vendeu = bool(re.search(
        r"https?://|r\$\s*\d|checkout|compre|comprar agora",
        limpo.lower()))
    # Cérebro copiou a legenda/pergunta de fecho ou repetiu
    # formulação recente: descarta e cai na incógnita nova.
    proibidas = webhook._perguntas_legenda(legenda) + \
        comentaristas.respostas_recentes(
            tema=webhook._tema_legenda(legenda))
    copiou = any(comentaristas.mesma_formulacao(limpo, p)
                 for p in proibidas if p)
    if not limpo or vendeu or copiou or any(
            f in limpo.lower() for f in _FRASES_FRACAS):
        return resposta_para(tipo, link, palavra, legenda, semente)
    fecho = _fecho(tipo, link, palavra, legenda, semente)
    baixo = limpo.lower()
    if (tipo in ("vitrine", "fila", "ebook")
            or palavra.strip().upper() in ("LOJA", "ADOTA", "CODIGO", "FILA", "METODO")) \
            and "perfil do canal" not in baixo:
        # Cérebro não pode deixar a pessoa sem caminho clicável.
        if "?" in limpo:
            return f"{limpo} {_direcao_loja(palavra)}"
        return f"{limpo} {fecho}"
    if "direct" in baixo and "segue" in baixo and "?" in limpo:
        if "pesquisar" not in baixo:
            limpo += " Vem pesquisar comigo e ver a prova."
        return limpo
    if "direct" in baixo:  # completa sem repetir o direct
        return (f"{limpo} {_pergunta(palavra, tipo, legenda, semente)} "
                "Vem pesquisar comigo e ver a prova. "
                f"Segue o Pracinha no Instagram @{_instagram()}.")
    return f"{limpo} {fecho}"


def _responder_texto(texto: str, tipo: str, link: str,
                     cta: str = "", palavra: str = "",
                     legenda: str = "", semente: str = "") -> str:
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
             "ela falou; depois faça UMA pergunta-incógnita "
             "coerente com o tema DAQUELE vídeo publicado (não "
             "genérica): vendemos um método de enfrentamento de "
             "teses e cada série tem seu gatilho — injustiça/"
             "corrupção é só o exemplo; Ciência, Personagens, "
             "Guerra, Comercial, Máquinas e Brasil têm a sua. "
             "Chame a pessoa pra pesquisar junto e ver a prova, "
             "sem entregar a resposta pronta. PROIBIDO vender "
             "em público: "
             "nada de oferta, preço, link ou empurrar o Método — "
             "a oferta só vem no direct, quando ela chamar. "
             "Feche mandando seguir e chamar no direct do "
             f"Instagram @{_instagram()}. ")
    if tipo == "vitrine":
        extra += ("Ela pediu vitrine/LOJA: NÃO mande URL (link em "
                  "comentário de Shorts não clica); direcione pro "
                  "link no perfil do canal e pro direct do "
                  "Instagram com a palavra LOJA, onde o link chega "
                  "clicável. ")
    elif tipo == "ebook":
        extra += "Ela pediu o método: NÃO venda nem fale preço; pergunte do tema e chame pro direct. "
    elif tipo == "curso":
        extra += "Ela pediu o curso: NÃO mande link; pergunte pra que ela quer e chame pro direct. "
    elif tipo == "produto":
        extra += "Ela quer comprar: NÃO venda em público; pergunte do tema e chame pro direct. "
    elif tipo == "cta":
        extra += (f"Ela comentou '{palavra}', a palavra que o vídeo "
                  f"pediu. NÃO entregue material nem oferta em "
                  "público: faça uma pergunta específica desse tema "
                  "e feche mandando seguir e chamar no direct do "
                  f"Instagram @{_instagram()}, onde o resto chega. ")
    else:
        extra += ("Nada de oferta: incógnita do tema, pesquisar "
                  "junto, seguir e chamar no direct. ")
    if legenda:
        extra += ("Tema do episódio publicado (base da incógnita; "
                  "PROIBIDO repetir o que foi falado/escrito no "
                  "vídeo ou a pergunta de fecho da legenda — a "
                  "incógnita tem que ser nova e criativa): "
                  + webhook._tema_legenda(legenda) + " ")
        recentes = comentaristas.respostas_recentes(
            tema=webhook._tema_legenda(legenda))
        if recentes:
            extra += ("Não repita estas formulações já usadas: "
                      + " | ".join(r[:120] for r in recentes[:4])
                      + " ")
    try:
        bruto = asyncio.run(brain.generate_reply(
            texto, channel="youtube", extra=extra,
            recent=[resposta_para(tipo, link, palavra, legenda)]
            if tipo else None))
        return _fechar_resposta(bruto, tipo, link, palavra, legenda, semente)
    except Exception as exc:
        print(f"[ytfunil] cérebro falhou, caindo no fixo: {exc}",
              flush=True)
        return (resposta_para(tipo, link, palavra, legenda, semente)
                if tipo else "")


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
        # Backfill: comentários já respondidos (os de hoje
        # inclusive) entram na tabelinha sozinhos.
        comentaristas.backfill(bucket=self.cfg.posts_bucket,
                               recibos_youtube=recibos)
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
            resposta = _responder_texto(
                texto, tipo, link, cta=cta, palavra=palavra_cta,
                legenda=legenda, semente=cid)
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
                "palavra": palavra_cta, "resposta": resposta[:500],
                "tema": webhook._tema_legenda(legenda),
                "quando": datetime.now(grade.FUSO)
                .isoformat(timespec="seconds")}
            # Tabelinha: quem comentou fica conhecido pra DM.
            comentaristas.registrar(
                "youtube", thread.get("autor") or "",
                bucket=self.cfg.posts_bucket, video=vid,
                tema=webhook._tema_legenda(legenda),
                palavra=palavra_cta,
                comentario=thread.get("texto") or "",
                resposta=resposta, comentario_id=cid)
            respondidos_hoje += 1
            resumo["respondidos"] += 1
            self.registro.gravar("ytfunil", "RESPONDEU",
                                 f"{tipo} {cid}", cid)
        if resumo["respondidos"]:
            with self._trava:
                self._gravar(recibos)
        return resumo
