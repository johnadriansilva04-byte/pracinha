"""Publicar no Instagram e na Página, mesmo caminho Graph de antes.

Rótulo de IA LIGADO (is_ai_generated): sem ele o Instagram avisa
que o conteúdo "não pode ser recomendado para não seguidores
porque precisa de um rótulo de IA" (notificação conferida pelo
dono em 25/12/2026 23:09). Tirar o rótulo mata a recomendação;
com ele, os topos entregaram 381-419 views. Nada de frase na
legenda. Recibo por canal gravado na hora: retry
confere o recibo antes de repetir (Lei 1), nunca duplica.
"""
import json
import time
import urllib.parse
import urllib.request
from datetime import datetime

from . import aviso, grade, legenda, trava, tiktok, trial, youtube, pinterest


def _post(url, dados, cabecalhos=None, teto=180):
    corpo = urllib.parse.urlencode(dados).encode("utf-8")
    req = urllib.request.Request(
        url, data=corpo, method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded",
                 **(cabecalhos or {})})
    try:
        with urllib.request.urlopen(req, timeout=teto) as r:
            return r.status, json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        texto = exc.read().decode("utf-8", "replace")
        try:
            return exc.code, json.loads(texto or "{}")
        except Exception:
            return exc.code, {"erro": texto[:200]}


def _get(url, params, teto=30):
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params))
    with urllib.request.urlopen(req, timeout=teto) as r:
        return json.loads(r.read().decode("utf-8") or "{}")


class Publicador:
    def __init__(self, cfg, fila, registro):
        self.cfg = cfg
        self.fila = fila
        self.registro = registro
        self._token_pagina = ""
        # Episódio já conferido limpo (id -> assinatura): a
        # conferência antecipada não relê publicados/banidos do
        # cofre a cada volta de 30s. Trocou vídeo/legenda, confere
        # de novo; na vaga, publicar_item confere sempre.
        self._conferidos = {}

    def canais(self):
        canais = []
        if self.cfg.ig_id and self.cfg.ig_token:
            canais.append("instagram")
        if self.cfg.fb_page_id:
            canais.append("pagina")
        # YouTube entra na grade só depois do dono autorizar uma vez
        # (/youtube/auth): sem refresh token no cofre, não é canal.
        try:
            if youtube.autorizado():
                canais.append("youtube")
        except Exception as exc:
            # Canal some da lista sem aviso: o post sairia só nos outros.
            print(f"[publicador] ERRO_ALTO youtube fora da lista: {exc}",
                  flush=True)
            aviso.avisar_falha("canal", "youtube", exc)
        # Pinterest idem: só depois do /pinterest/auth do dono.
        try:
            if pinterest.autorizado():
                canais.append("pinterest")
        except Exception as exc:
            print(f"[publicador] ERRO_ALTO pinterest fora da lista: {exc}",
                  flush=True)
            aviso.avisar_falha("canal", "pinterest", exc)
        # TikTok idem: só depois do /tiktok/auth do dono.
        try:
            if tiktok.autorizado():
                canais.append("tiktok")
        except Exception as exc:
            print(f"[publicador] ERRO_ALTO tiktok fora da lista: {exc}",
                  flush=True)
            aviso.avisar_falha("canal", "tiktok", exc)
        return canais

    def _barrar(self, item, motivos, avisar=True):
        vezes = 1
        try:
            _, vezes = self.fila.registrar_bloqueio(item, motivos)
        except Exception as exc:
            # Historico de bloqueio falhando nao derruba a
            # publicacao dos outros nem publica o torto.
            self.registro.gravar("trava", "ERRO_REGISTRO",
                                 str(exc)[:300], item["id"])
        try:
            self.fila.marcar_barrado(item, motivos)
        except Exception as exc:
            self.registro.gravar("trava", "ERRO_REGISTRO",
                                 str(exc)[:300], item["id"])
        self.registro.gravar("trava", "BARROU",
                             "; ".join(motivos)[:300], item["id"])
        if avisar:
            _, erro_aviso = aviso.avisar_barrado(item, motivos, vezes)
            if erro_aviso:
                self.registro.gravar("trava", "ERRO_ALTO",
                                     erro_aviso, item["id"])
        return False

    def conferir_antecipado(self, agora=None):
        """Trava no próximo episódio ANTES da vaga, no laço do
        publicador (independente da produção).

        Antes a trava só rodava na hora de publicar: episódio
        torto em estoque horas antes só barrava às 19h30, sem
        tempo de refazer a mesma vaga (01/01/2027). Barrando
        antes, o roteiro produzido sem episódio vivo volta a
        pronto e o tick refaz a mesma vaga a tempo. Sem aviso
        ao dono aqui: refeito limpo é assunto interno; se barrar
        de novo na vaga, publicar_item avisa.
        """
        agora = agora or datetime.now(grade.FUSO)
        if not hasattr(self.fila, "prontos"):
            return []
        futuros = []
        for item in self.fila.prontos():
            try:
                quando = datetime.fromisoformat(
                    str(item.get("quando") or ""))
            except ValueError:
                continue
            if quando.tzinfo is None:
                quando = quando.replace(tzinfo=grade.FUSO)
            if quando > agora:
                futuros.append((quando, item))
        if not futuros:
            return []
        futuros.sort(key=lambda par: par[0])
        item = futuros[0][1]
        assinatura = (item.get("imagem") or item.get("video") or "",
                      item.get("legenda") or "",
                      str(item.get("conferencia") or ""))
        if self._conferidos.get(item["id"]) == assinatura:
            return []
        try:
            motivos = trava.conferir(item, self.fila.publicados(),
                                     self.fila.banidos())
        except Exception as exc:
            motivos = [f"trava nao conseguiu conferir: {exc}"]
        if not motivos:
            self._conferidos = {item["id"]: assinatura}
            return []
        self._conferidos.pop(item["id"], None)
        self._barrar(item, motivos, avisar=False)
        return [item["id"]]

    def publicar_devidos(self, agora=None):
        agora = agora or datetime.now(grade.FUSO)
        self.conferir_antecipado(agora)
        feitos = []
        for item in self.fila.devidos(agora):
            try:
                if self.publicar_item(item):
                    feitos.append(item["id"])
            except Exception as exc:
                # Um item quebrado nao segura os proximos da fila, mas
                # tambem nao pode sumir sem o dono saber.
                self.registro.gravar("publicar", "ERRO_ALTO",
                                     f"item {item.get('id')}: {exc}",
                                     item.get("id"))
                _, erro_aviso = aviso.avisar_falha("publicar", item.get("id"), exc)
                if erro_aviso:
                    self.registro.gravar("publicar", "ERRO_ALTO",
                                         erro_aviso, item.get("id"))
        return feitos

    def publicar_item(self, item, urgente_autorizado=False):
        if not item or not item.get("id"):
            return False
        # Janela da vaga: atrasado/grade velha não publica fora de
        # horário (comercial 27/12 saiu 29/12 18h28). Urgente só
        # explícito/autorizado.
        if not urgente_autorizado and not grade.pode_publicar(item):
            self.registro.gravar(
                "publicar", "FORA_JANELA",
                f"quando={item.get('quando')} serie={item.get('serie')}",
                item["id"])
            return False
        # Trava antes de qualquer canal: torto/repetido/banido/
        # descricao trocada/abertura solida nao vai ao ar, nem em
        # dry-run. Bloqueio com motivo concreto, vaga segurada.
        try:
            motivos = trava.conferir(item, self.fila.publicados(),
                                     self.fila.banidos())
        except Exception as exc:
            motivos = [f"trava nao conseguiu conferir: {exc}"]
        if motivos:
            return self._barrar(item, motivos)
        # Hashtags de alcance (#fyp e semelhantes, ordem do dono
        # 28/12/2026) entram na hora de publicar: vale pros próximos
        # e pros já na fila, sem duplicar bloco que já tenha.
        item = dict(item, legenda=legenda.com_hashtags(
            item.get("legenda") or "", item.get("serie") or "",
            item.get("quando") or ""))
        canais = self.canais()
        # Trial é só do Instagram (padrão desde 02/01/2027):
        # Facebook/YouTube/TikTok/Pinterest seguem normais.
        if not canais and not self.cfg.dry_run:
            raise RuntimeError("sem canal configurado (IG_ID/FB_PAGE_ID)")
        feitos = set(item.get("canais_ok") or [])
        recibos = dict(item.get("recibos") or {})
        erros = []
        for canal in canais:
            if canal in feitos:
                continue
            try:
                if self.cfg.dry_run:
                    marca = "dry-run"
                elif canal == "instagram":
                    marca = self._instagram(item)
                elif canal == "youtube":
                    marca = self._youtube(item)
                elif canal == "pinterest":
                    marca = self._pinterest(item)
                elif canal == "tiktok":
                    marca = self._tiktok(item)
                else:
                    marca = self._pagina(item)
                feitos.add(canal)
                recibos[canal] = marca
                # atualizar devolve None se o item saiu da fila no meio
                # (dedupe/remanejo): manter o item local, senao o proximo
                # canal quebra com 'NoneType' object is not subscriptable
                # (guerra-2026-12-30-1930, 29/12/2026).
                item = self.fila.atualizar(
                    item["id"], canais_ok=sorted(feitos), recibos=recibos,
                    vezes_reservado=int(item.get("vezes_reservado") or 0) + 1) or item
                self.registro.gravar("publicar", "CANAL_OK",
                                     f"{canal} {marca}", item["id"])
            except Exception as exc:
                erros.append(f"{canal}: {exc}")
                self.registro.gravar("publicar", "ERRO_ALTO",
                                     f"{canal}: {exc}", item["id"])
        if erros:
            self.fila.atualizar(item["id"], erro="; ".join(erros)[:300])
            # Saiu em algum canal e outro falhou: o dono precisa saber
            # agora, com o que faltou nomeado. O silêncio de antes (nada
            # no Telegram até tudo dar certo) escondia o Facebook no ar.
            if feitos:
                recibo, erro_aviso = aviso.avisar_parcial(
                    dict(item, canais_ok=sorted(feitos)),
                    erros)
                if recibo:
                    self.fila.atualizar(item["id"], aviso_parcial=recibo)
                if erro_aviso:
                    self.registro.gravar("publicar", "ERRO_ALTO",
                                         erro_aviso, item["id"])
            else:
                # Nenhum canal aceitou: sem isto a vaga passava calada.
                _, erro_aviso = aviso.avisar_falha(
                    "publicar", item.get("id"), "; ".join(erros))
                if erro_aviso:
                    self.registro.gravar("publicar", "ERRO_ALTO",
                                         erro_aviso, item["id"])
            return False
        if item.get("aviso_parcial") and not item.get("aviso_telegram"):
            # O dono já foi avisado do parcial; fechar o item quando o
            # canal que faltava sai da grade não manda aviso de novo.
            item["aviso_telegram"] = item["aviso_parcial"]
        item["status"] = "publicado"
        item["publicado_em"] = datetime.now(grade.FUSO).isoformat(timespec="seconds")
        item["canais_ok"] = sorted(feitos)
        item["recibos"] = recibos
        # Aviso no Telegram do dono, uma vez só, recibo no item
        # (Lei 1). Falha de aviso não desfaz publicação: erro alto
        # no registro e segue. Sem isto a máquina publicava calada.
        recibo_aviso, erro_aviso = aviso.avisar_publicado(item)
        if recibo_aviso:
            item["aviso_telegram"] = recibo_aviso
        if erro_aviso:
            item["aviso_erro"] = erro_aviso
            self.registro.gravar("publicar", "ERRO_ALTO",
                                 erro_aviso, item["id"])
        self.fila.marcar_publicado(item)
        self.registro.gravar("publicar", "PUBLICOU",
                             ",".join(sorted(feitos)), item["id"])
        return True

    def _instagram(self, item):
        cabecalhos = {"Authorization": f"Bearer {self.cfg.ig_token}"}
        eh_trial, estrategia = trial.normalizar(item)
        recibo_anterior = str(
            (item.get("recibos") or {}).get("instagram") or "")
        if eh_trial and recibo_anterior:
            # Lei 1: já saiu uma vez e a confirmação de trial ficou
            # pendente. Confere o MESMO recibo; nunca publica outro.
            return self._confirmar_trial(item, recibo_anterior)
        simples = {
            "media_type": "REELS",
            "video_url": item["imagem"],
            "caption": (item.get("legenda") or "")[:2200],
            "is_ai_generated": "true",
        }
        if eh_trial:
            # Content Publishing API: trial_params substitui
            # share_to_feed. Mandar os dois (ou cair pra VIDEO)
            # arrisca sair normal fingindo teste: fail-closed.
            simples["trial_params"] = json.dumps(
                {"graduation_strategy": estrategia})
        else:
            simples["share_to_feed"] = "true"
        variantes = [simples]
        if item.get("capa"):
            variantes.insert(0, {**simples, "cover_url": item["capa"]})
        if not eh_trial:
            variantes.append({**simples, "media_type": "VIDEO"})
        corpo, status = {}, 0
        for dados in variantes:
            status, corpo = _post(
                f"{self.cfg.graph_url}/{self.cfg.ig_id}/media",
                dados, cabecalhos)
            if status < 300 and corpo.get("id"):
                break
            self.registro.gravar(
                "publicar", "VARIANTE_RECUSADA",
                f"{dados.get('media_type')} HTTP {status}", item["id"])
        if not corpo.get("id"):
            raise RuntimeError(f"container recusado HTTP {status}: {corpo}")
        self._esperar_container(corpo["id"], cabecalhos)
        status, publicado = _post(
            f"{self.cfg.graph_url}/{self.cfg.ig_id}/media_publish",
            {"creation_id": corpo["id"]}, cabecalhos)
        if status >= 300:
            raise RuntimeError(f"publicação recusada HTTP {status}: {publicado}")
        media_id = str(publicado.get("id") or corpo["id"])
        if eh_trial:
            return self._confirmar_trial(item, media_id)
        return media_id

    def _confirmar_trial(self, item, media_id):
        """Só aceita trial com is_shared_to_feed=false confirmado.

        Se a Meta ignorar trial_params e compartilhar no feed, ou se
        a leitura não confirmar, grava o recibo no item (pra retry
        conferir o mesmo, sem duplicar) e levanta erro alto. Nunca
        chama reel normal de teste.
        """
        try:
            corpo = _get(
                f"{self.cfg.graph_url}/{media_id}",
                {"fields": "id,permalink,is_shared_to_feed",
                 "access_token": self.cfg.ig_token})
        except Exception as exc:
            corpo = {"erro_leitura": str(exc)[:200]}
        if corpo.get("is_shared_to_feed") is False:
            try:
                self.fila.atualizar(
                    item["id"], trial_status="confirmado",
                    trial_is_shared_to_feed=False,
                    trial_permalink=corpo.get("permalink") or "")
            except Exception:
                pass
            self.registro.gravar(
                "publicar", "TRIAL_CONFIRMADO",
                f"instagram {media_id} is_shared_to_feed=false",
                item["id"])
            return media_id
        recibos = dict(item.get("recibos") or {})
        recibos["instagram"] = media_id
        if corpo.get("is_shared_to_feed") is True:
            # A Meta ignorou trial_params (relato com Facebook
            # Login) e o reel saiu NORMAL. Não chama de teste, não
            # republica, não trava a grade: flag honesta no item,
            # erro alto no registro e aviso uma vez pro dono.
            try:
                self.fila.atualizar(
                    item["id"], recibos=recibos,
                    trial_status="nao_confirmado_saiu_normal",
                    trial_is_shared_to_feed=True,
                    trial_permalink=corpo.get("permalink") or "")
            except Exception:
                pass
            self.registro.gravar(
                "publicar", "ERRO_ALTO",
                f"trial ignorado pela Meta, saiu normal: {media_id}",
                item["id"])
            aviso.avisar_trial_saiu_normal(item, media_id,
                                           corpo.get("permalink") or "")
            return media_id
        # Leitura inconclusiva: recibo gravado, retry confere o
        # MESMO media_id (Lei 1), nunca publica outro.
        try:
            self.fila.atualizar(
                item["id"], recibos=recibos,
                trial_status="nao_confirmado",
                trial_is_shared_to_feed=corpo.get("is_shared_to_feed"),
                trial_permalink=corpo.get("permalink") or "")
        except Exception:
            pass
        raise RuntimeError(
            "trial reel nao confirmado: is_shared_to_feed="
            f"{corpo.get('is_shared_to_feed')!r} media={media_id} "
            f"resposta={corpo}")

    def _esperar_container(self, container, cabecalhos, segundos=300):
        limite = time.time() + segundos
        while time.time() < limite:
            try:
                corpo = _get(f"{self.cfg.graph_url}/{container}",
                             {"fields": "status_code,status",
                              "access_token": self.cfg.ig_token})
            except Exception:
                corpo = {}
            estado = (corpo.get("status_code") or "").upper()
            if estado == "FINISHED":
                return
            if estado in ("ERROR", "EXPIRED"):
                raise RuntimeError(f"Instagram recusou a mídia: {corpo}")
            time.sleep(4)
        raise RuntimeError(f"Instagram processando há mais de {segundos}s")

    def _token_da_pagina(self):
        if self.cfg.page_token:
            return self.cfg.page_token
        if self._token_pagina:
            return self._token_pagina
        corpo = _get(f"{self.cfg.graph_url}/{self.cfg.fb_page_id}",
                     {"fields": "access_token",
                      "access_token": self.cfg.ig_token})
        token = corpo.get("access_token") or ""
        if not token:
            raise RuntimeError("sem token da Página")
        self._token_pagina = token
        return token

    def _youtube(self, item):
        """Mesmo vídeo da grade, upload direto da URL do Supabase."""
        titulo = (item.get("tema") or item.get("serie")
                  or "Pracinha").strip()[:100]
        return youtube.publicar(item["imagem"], titulo,
                                item.get("legenda") or "")

    def _pinterest(self, item):
        """Capa do episódio como Pin; o link leva pro YouTube."""
        titulo = (item.get("tema") or item.get("serie")
                  or "Pracinha").strip()[:100]
        link = str((item.get("recibos") or {}).get("youtube") or "")
        return pinterest.publicar(item.get("capa") or "", titulo,
                                  item.get("legenda") or "", link=link)

    def _tiktok(self, item):
        """Mesmo episódio, via Content Posting API (PULL_FROM_URL)."""
        return tiktok.publicar(item["imagem"],
                               item.get("legenda") or "")

    def _pagina(self, item):
        dados = {
            "file_url": item["imagem"],
            "description": (item.get("legenda") or "")[:5000],
            "access_token": self._token_da_pagina(),
        }
        for tentativa in ({**dados, "is_ai_generated": "true"}, dados):
            status, corpo = _post(
                f"{self.cfg.graph_url}/{self.cfg.fb_page_id}/videos",
                tentativa)
            if status < 300 and corpo.get("id"):
                return str(corpo["id"])
        raise RuntimeError(f"Página recusou HTTP {status}: {corpo}")
