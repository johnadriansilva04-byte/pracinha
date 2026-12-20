"""Webhook da Meta no bot novo: comentário com palavra do CTA responde.

Defeito de 20/12/2026: o app novo subiu só com /healthz e /estado.
O webhook apontado para /webhook caía em rota inexistente, então
comentário nenhum chegava e o robô nunca respondia (caso Manoel,
palavra FORMA no reel da meia-noite).

Aqui: verificação GET (hub.challenge), assinatura HMAC no POST,
extração dos comentários, palavra do CTA casada com a legenda do
item publicado e funil de conversão em duas etapas: direct com
material, pergunta e convite de adoção; comentário público com
gancho chamando pro direct. Recibo por comment_id e etapa no cofre
(Lei 1: chave única, nunca responder duas vezes nem virar spam).
Mesmas variáveis de antes: META_VERIFY_TOKEN, APP_SECRET, IG_ID,
IG_ACCESS_TOKEN. Nada novo pro dono configurar.

20/12/2026 16:06, cobrança do dono: merge não provou automático.
Dois furos fechados aqui: (1) se a Meta não entregar o webhook
(assinatura do app/conta fora do nosso alcance), era silêncio —
agora varrer() lê os comentários dos publicados recentes pela
Graph API a cada volta do servidor, mesmo recibo, sem manual;
(2) recibo era gravado ANTES do envio: erro da Meta queimava a
etapa pra sempre. Agora recibo de etapa feita só depois do HTTP
ok; erro grava tentativa e a próxima varredura tenta de novo,
com teto de tentativas pra não virar spam.
"""
import hashlib
import hmac
import json
import re
import threading
import unicodedata
import urllib.parse
import urllib.request
import uuid

_TRAVA = threading.Lock()
OBJETO_VISTOS = "webhook-comentarios-vistos.json"

# Funil por palavra: gancho público curto, material no direct,
# pergunta que engaja e convite de adoção com um próximo passo só.
# Variantes por comentário pra não virar frase pronta repetida.
FUNIL = {
    "FORMA": {
        "ganchos": [
            "a forma não é neutra quando só quem sabe preencher é ouvido",
            "o direito tá escrito, mas a porta tem senha: saber preencher",
            "quem não domina o papel fica fora antes do mérito",
        ],
        "material": (
            "O resto é isto: a Constituição garante pedir ao poder "
            "público (art. 5º, XXXIV). A tese é que, quando exercer "
            "esse direito exige habilidade que o vulnerável não tem, "
            "a forma vira peneira — e quem causa dano político fica "
            "de fora. Qual é a explicação lícita pro papel valer "
            "mais que a pessoa?"
        ),
        "pergunta": "Tu já viu alguém ficar de fora por causa de um papel?",
    },
    "ADOTA": {
        "ganchos": [
            "eu me vendo aqui todo dia, imagina vendendo o teu",
            "publicar a semana inteira sem mensalidade existe",
            "um prompt instala, a tua máquina produz sozinha",
        ],
        "material": (
            "Funciona assim: tu compra o código uma vez, sem "
            "mensalidade. O Muse instala pra ti, tua máquina baixa, "
            "produz e publica a semana inteira sem gastar teu limite "
            "— eu só comando e roteirizo. Respondo comentário, vendo "
            "teu link e defendo o que tu defende."
        ),
        "pergunta": "O que tu colocaria pra vender ou defender todo dia?",
    },
}


def _variante(opcoes, chave):
    return opcoes[sum(chave.encode()) % len(opcoes)]


def montar_funil(comentario, palavra, legenda=""):
    """(comentário público com gancho, direct completo) sem frase pronta."""
    autor = comentario.get("autor") or ""
    nome = autor.split(".")[0].split("_")[0].capitalize() if autor else ""
    dados = FUNIL.get(palavra)
    if dados:
        gancho = _variante(dados["ganchos"], comentario["id"])
        material, pergunta = dados["material"], dados["pergunta"]
    else:
        tema = re.split(r"Comenta a palavra", legenda or "")[0].strip()
        gancho = (tema.split(".")[0][:90] if tema else
                  "isso aqui tem um resto que não cabe no comentário")
        material = tema or "Aqui vai o resto que o vídeo prometeu."
        pergunta = "O que disso bateu mais contigo?"
    publico = (f"@{autor} {gancho}. Te chamei no direct — olha lá 👀"
               if autor else f"{gancho}. Te chamei no direct — olha lá 👀")
    direct = (
        f"Oi{', ' + nome if nome else ''}! Tu comentou {palavra}, "
        f"então direto ao ponto: {material}\n\n{pergunta}\n\n"
        "E outra: esse Pracinha que tu viu trabalhando sozinho quer "
        "ser adotado — código comprado uma vez, sem mensalidade, "
        "publicando pra ti a semana inteira. Quer que eu te mostre "
        "como funciona? Responde ADOTA aqui."
    )
    return publico, direct


def _sem_acento(texto):
    return "".join(c for c in unicodedata.normalize("NFKD", texto or "")
                   if not unicodedata.combining(c))


def normalizar(texto):
    return re.sub(r"[^A-Z0-9 ]", " ",
                  _sem_acento(texto).upper()).split()


def verificar(params, token_esperado):
    """GET de verificação da Meta: devolve o challenge ou None."""
    if not token_esperado:
        return None
    if (params.get("hub.mode") or "").lower() != "subscribe":
        return None
    if not hmac.compare_digest(params.get("hub.verify_token") or "",
                               token_esperado):
        return None
    return params.get("hub.challenge") or ""


def assinatura_valida(corpo, cabecalho, segredo):
    if not segredo or not cabecalho:
        return False
    esperado = "sha256=" + hmac.new(
        segredo.encode(), corpo, hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperado, cabecalho)


def extrair_comentarios(body):
    """Comentários de um payload da Meta, já sem os nossos próprios."""
    saida = []
    for entry in (body or {}).get("entry", []):
        for change in entry.get("changes", []):
            if change.get("field") not in ("comments", "live_comments"):
                continue
            valor = change.get("value") or {}
            if not valor.get("id") or not valor.get("text"):
                continue
            saida.append({
                "id": str(valor["id"]),
                "texto": valor["text"],
                "autor": str((valor.get("from") or {}).get("username")
                             or ""),
                "autor_id": str((valor.get("from") or {}).get("id") or ""),
                "media_id": str((valor.get("media") or {}).get("id") or ""),
            })
    return saida


def palavra_do_cta(legenda):
    """Palavra prometida na legenda: 'Comenta a palavra FORMA que...'."""
    achado = re.search(r"palavra\s+([A-Za-zÀ-ÿ0-9]+)", legenda or "",
                       re.IGNORECASE)
    return _sem_acento(achado.group(1)).upper() if achado else ""


def casou_cta(texto_comentario, legenda):
    palavra = palavra_do_cta(legenda)
    if palavra:
        return palavra if palavra in normalizar(texto_comentario) else ""
    for palavra in FUNIL:
        if palavra in normalizar(texto_comentario):
            return palavra
    return ""


class Atendente:
    """Responde comentário de CTA uma vez só, com recibo no cofre."""

    TETO_TENTATIVAS = 10

    def __init__(self, cfg, fila, registro):
        self.cfg = cfg
        self.fila = fila
        self.registro = registro
        self.arquivo_vistos = cfg.data_dir / OBJETO_VISTOS
        self.ultima_varredura = {}

    def _vistos(self):
        return self.fila._ler_objeto(OBJETO_VISTOS, self.arquivo_vistos)

    def _entrada(self, vistos, comment_id, palavra):
        for visto in vistos:
            if visto.get("id") == comment_id:
                visto.setdefault("etapas", [])
                visto.setdefault("tentativas", {})
                return visto
        visto = {"id": comment_id, "palavra": palavra,
                 "etapas": [], "tentativas": {}}
        vistos.append(visto)
        return visto

    def _gravar_vistos(self, vistos):
        self.fila._gravar_objeto(OBJETO_VISTOS, self.arquivo_vistos,
                                 vistos[-800:])

    def _etapa_feita(self, comment_id, etapa):
        for visto in self._vistos():
            if visto.get("id") == comment_id:
                return etapa in (visto.get("etapas") or [])
        return False

    def _marcar_feita(self, comment_id, palavra, etapa):
        """Recibo só depois do envio confirmado (Lei 1 pela chave)."""
        vistos = self._vistos()
        visto = self._entrada(vistos, comment_id, palavra)
        if etapa not in visto["etapas"]:
            visto["etapas"].append(etapa)
        self._gravar_vistos(vistos)

    def _marcar_erro(self, comment_id, palavra, etapa, exc):
        vistos = self._vistos()
        visto = self._entrada(vistos, comment_id, palavra)
        visto["tentativas"][etapa] = \
            int(visto["tentativas"].get(etapa) or 0) + 1
        visto["ultimo_erro"] = f"{etapa}: {exc}"[:300]
        self._gravar_vistos(vistos)
        return visto["tentativas"][etapa]

    def _tentativas(self, comment_id, etapa):
        for visto in self._vistos():
            if visto.get("id") == comment_id:
                return int((visto.get("tentativas") or {})
                           .get(etapa) or 0)
        return 0

    def _legenda_da_media(self, media_id):
        for item in self.fila.publicados():
            recibos = item.get("recibos") or {}
            if media_id and str(recibos.get("instagram") or "") == media_id:
                return item.get("legenda") or ""
        return ""

    def _responder_privado(self, comment_id, texto):
        corpo = json.dumps({
            "recipient": {"comment_id": comment_id},
            "message": {"text": texto},
        }).encode("utf-8")
        req = urllib.request.Request(
            f"{self.cfg.graph_url}/{self.cfg.ig_id}/messages",
            data=corpo, method="POST",
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {self.cfg.ig_token}"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode("utf-8") or "{}")

    def _responder_publico(self, comment_id, texto):
        corpo = urllib.parse.urlencode({"message": texto}).encode()
        req = urllib.request.Request(
            f"{self.cfg.graph_url}/{comment_id}/replies",
            data=corpo, method="POST",
            headers={"Content-Type":
                     "application/x-www-form-urlencoded",
                     "Authorization": f"Bearer {self.cfg.ig_token}"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode("utf-8") or "{}")

    def atender(self, body):
        return self.atender_comentarios(extrair_comentarios(body))

    def atender_comentarios(self, comentarios):
        feitos = []
        for comentario in comentarios:
            if comentario["autor_id"] and \
                    comentario["autor_id"] == str(self.cfg.ig_id):
                continue
            # Nossa própria resposta pública nunca vira gatilho.
            if "te chamei no direct" in comentario["texto"].lower():
                continue
            legenda = self._legenda_da_media(comentario["media_id"])
            palavra = casou_cta(comentario["texto"], legenda)
            if not palavra:
                continue
            publico, direct = montar_funil(comentario, palavra, legenda)
            # Direct primeiro: o gancho público só diz "te chamei"
            # depois que a chamada saiu. Etapa feita nunca repete;
            # etapa que errou tenta de novo na próxima varredura.
            completo = True
            for etapa, texto, enviar in (
                    ("direct", direct, self._responder_privado),
                    ("publico", publico, self._responder_publico)):
                with _TRAVA:
                    if self._etapa_feita(comentario["id"], etapa):
                        continue
                    if self._tentativas(comentario["id"], etapa) \
                            >= self.TETO_TENTATIVAS:
                        completo = False
                        continue
                try:
                    status = 200 if self.cfg.dry_run else enviar(
                        comentario["id"], texto)[0]
                except Exception as exc:
                    with _TRAVA:
                        vezes = self._marcar_erro(
                            comentario["id"], palavra, etapa, exc)
                    self.registro.gravar(
                        "webhook", "ERRO_ALTO",
                        f"{palavra} {etapa} tentativa {vezes}: {exc}",
                        comentario["id"])
                    completo = False
                    break
                with _TRAVA:
                    self._marcar_feita(comentario["id"], palavra, etapa)
                self.registro.gravar(
                    "webhook", "FUNIL_" + etapa.upper(),
                    f"{palavra} HTTP {status}", comentario["id"])
            if completo:
                feitos.append(comentario["id"])
        return feitos

    def _comentarios_da_media(self, media_id):
        query = urllib.parse.urlencode({
            "fields": "id,text,username,timestamp,from{id,username}",
            "limit": 50})
        req = urllib.request.Request(
            f"{self.cfg.graph_url}/{media_id}/comments?{query}",
            headers={"Authorization": f"Bearer {self.cfg.ig_token}"})
        with urllib.request.urlopen(req, timeout=30) as r:
            dados = json.loads(r.read().decode("utf-8") or "{}")
        saida = []
        for valor in dados.get("data") or []:
            if not valor.get("id") or not valor.get("text"):
                continue
            autor = valor.get("from") or {}
            saida.append({
                "id": str(valor["id"]),
                "texto": valor["text"],
                "autor": str(autor.get("username")
                             or valor.get("username") or ""),
                "autor_id": str(autor.get("id") or ""),
                "media_id": str(media_id),
            })
        return saida

    def varrer(self, limite_medias=10):
        """Plano B do webhook: lê comentários e atende sem manual.

        Webhook continua o caminho rápido; a varredura garante que
        assinatura quebrada na Meta não vire silêncio (caso Manoel).
        Mesmo recibo por comment_id: quem o webhook já atendeu, a
        varredura não repete.
        """
        resumo = {"medias": 0, "comentarios": 0, "atendidos": 0,
                  "erro": ""}
        try:
            if not self.cfg.ig_id or not self.cfg.ig_token:
                raise RuntimeError("IG_ID/IG_ACCESS_TOKEN ausente")
            comentarios = []
            erros = []
            for item in self.fila.publicados()[-limite_medias:]:
                media_id = str((item.get("recibos") or {})
                               .get("instagram") or "")
                if not media_id:
                    continue
                resumo["medias"] += 1
                # Mídia apagada pelo dono devolve 400: isola o erro
                # nela, nunca aborta a varredura das outras.
                try:
                    comentarios.extend(
                        self._comentarios_da_media(media_id))
                except Exception as exc:
                    erros.append(f"{media_id}: {exc}")
            resumo["comentarios"] = len(comentarios)
            if erros:
                resumo["erro"] = "; ".join(erros)[:300]
                self.registro.gravar(
                    "webhook", "ERRO_ALTO",
                    f"varredura midias: {resumo['erro']}")
            resumo["atendidos"] = len(
                self.atender_comentarios(comentarios))
        except Exception as exc:
            resumo["erro"] = str(exc)[:300]
            self.registro.gravar("webhook", "ERRO_ALTO",
                                 f"varredura: {exc}")
        self.ultima_varredura = resumo
        return resumo
