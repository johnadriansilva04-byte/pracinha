"""Webhook da Meta no bot novo: comentário com palavra do CTA responde.

Defeito de 20/12/2026: o app novo subiu só com /healthz e /estado.
O webhook apontado para /webhook caía em rota inexistente, então
comentário nenhum chegava e o robô nunca respondia (caso Manoel,
palavra FORMA no reel da meia-noite).

Aqui: verificação GET (hub.challenge), assinatura HMAC no POST,
extração dos comentários, palavra do CTA casada com a legenda do
item publicado e resposta privada no direct, com recibo por
comment_id no cofre (Lei 1: chave única, nunca responder duas vezes).
Mesmas variáveis de antes: META_VERIFY_TOKEN, APP_SECRET, IG_ID,
IG_ACCESS_TOKEN. Nada novo pro dono configurar.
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

# Material entregue por palavra quando a legenda não traz o resto.
MATERIAL = {
    "FORMA": (
        "Aqui vai o resto: fato é que a Constituição garante pedir ao "
        "poder público (art. 5º, XXXIV). A tese é outra coisa: quando "
        "reivindicar esse direito exige habilidade que o vulnerável não "
        "tem, a forma vira peneira e quem causa dano político fica de "
        "fora. A pergunta que fica: qual é a explicação lícita para o "
        "papel valer mais que a pessoa? A pesquisa inteira tá em "
        "pracinha.online"
    ),
}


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
    for palavra in MATERIAL:
        if palavra in normalizar(texto_comentario):
            return palavra
    return ""


class Atendente:
    """Responde comentário de CTA uma vez só, com recibo no cofre."""

    def __init__(self, cfg, fila, registro):
        self.cfg = cfg
        self.fila = fila
        self.registro = registro
        self.arquivo_vistos = cfg.data_dir / OBJETO_VISTOS

    def _vistos(self):
        return self.fila._ler_objeto(OBJETO_VISTOS, self.arquivo_vistos)

    def _marcar_visto(self, comment_id, palavra):
        vistos = self._vistos()
        vistos.append({"id": comment_id, "palavra": palavra})
        self.fila._gravar_objeto(OBJETO_VISTOS, self.arquivo_vistos,
                                 vistos[-800:])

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

    def atender(self, body):
        feitos = []
        for comentario in extrair_comentarios(body):
            if comentario["autor_id"] and \
                    comentario["autor_id"] == str(self.cfg.ig_id):
                continue
            legenda = self._legenda_da_media(comentario["media_id"])
            palavra = casou_cta(comentario["texto"], legenda)
            if not palavra:
                continue
            with _TRAVA:
                if any(v.get("id") == comentario["id"]
                       for v in self._vistos()):
                    continue
                # Recibo antes do envio: timeout não prova falha, e
                # repetir às cegas duplicaria a resposta (Lei 1).
                self._marcar_visto(comentario["id"], palavra)
            texto = MATERIAL.get(palavra) or (
                "Recebido. O resto tá em pracinha.online")
            try:
                if self.cfg.dry_run:
                    status = 200
                else:
                    status, _ = self._responder_privado(
                        comentario["id"], texto)
                self.registro.gravar(
                    "webhook", "CTA_RESPONDIDO",
                    f"{palavra} HTTP {status}", comentario["id"])
                feitos.append(comentario["id"])
            except Exception as exc:
                self.registro.gravar(
                    "webhook", "ERRO_ALTO",
                    f"{palavra}: {exc}", comentario["id"])
        return feitos
