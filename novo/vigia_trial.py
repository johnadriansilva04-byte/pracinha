"""Vigia do Reel de teste: mede, decide e registra — sem duplicar.

Ordem do dono (02/01/2027): todo Reel do Instagram nasce trial; o
script soma views do Instagram + Facebook do mesmo episódio e, ao
bater 1.000, o trial é compartilhado pra todo mundo, uma vez só.
YouTube segue normal e entra só como acompanhamento.

Limite provado da API: não existe chamada pra graduar trial MANUAL
(só o botão "Share to everyone" no app). A graduação automática é
SS_PERFORMANCE, da própria Meta, se performar em 72h. Então o vigia:

- consulta insights no máximo a cada 30 min por episódio (sem spam);
- soma IG (insights ``views``) + FB (``total_video_views`` da Página);
- limiar dinâmico: base 1.000, comentário ou 10 curtidas -> 500,
  5 curtidas -> 800 (menor aplicável, curtidas/comentários IG+FB);
- detectou ``is_shared_to_feed=true``: graduado, registra e avisa
  uma vez;
- bateu 1.000 sem graduar: marca pronto_pra_compartilhar e avisa o
  dono UMA vez pra tocar em "Share to everyone" (único passo que a
  API não faz); continua conferindo a virada sem repetir aviso;
- 24h: registra o marco; 72h sem limiar: expirado, sem pingar;
- erro de leitura: registra e tenta na próxima janela, nunca
  republica nem compartilha de novo (não há ação de compartilhar
  aqui pra duplicar — o estado é a chave única, Lei 1).
"""
import json
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

import cofre

from . import aviso, grade, trial

OBJETO = "trial-vigia.json"
ESPERA = 900


def _get(url, params, teto=30):
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params))
    with urllib.request.urlopen(req, timeout=teto) as r:
        return json.loads(r.read().decode("utf-8") or "{}")


def _views_insights(corpo, metrica):
    for bloco in (corpo or {}).get("data") or []:
        if bloco.get("name") != metrica:
            continue
        for valor in bloco.get("values") or []:
            try:
                return int(valor.get("value") or 0)
            except (TypeError, ValueError):
                return 0
    return None


class VigiaTrial:
    def __init__(self, cfg, fila, registro):
        self.cfg = cfg
        self.fila = fila
        self.registro = registro
        self._token_pagina = ""

    # --- estado no cofre (chave única por episódio) ---
    def _ler(self) -> dict:
        dados = cofre.ler(self.cfg.posts_bucket, OBJETO, dict, {})
        return dados if isinstance(dados, dict) else {}

    def _gravar(self, dados: dict) -> None:
        cofre.gravar(self.cfg.posts_bucket, OBJETO, dados)

    def resumo(self) -> dict:
        registros = sorted(self._ler().values(),
                           key=lambda r: r.get("publicado_em") or "")
        return {"limiar_views": trial.limiar_views(),
                "janela_horas": trial.JANELA_HORAS,
                "acompanhando": registros[-20:]}

    def _token_da_pagina(self):
        if getattr(self.cfg, "page_token", ""):
            return self.cfg.page_token
        if self._token_pagina:
            return self._token_pagina
        corpo = _get(f"{self.cfg.graph_url}/{self.cfg.fb_page_id}",
                     {"fields": "access_token",
                      "access_token": self.cfg.ig_token})
        self._token_pagina = str(corpo.get("access_token") or "")
        return self._token_pagina

    def _medir(self, item, media_id):
        """Views IG + FB do episódio e se já compartilhou."""
        midia = _get(f"{self.cfg.graph_url}/{media_id}",
                     {"fields": "permalink,is_shared_to_feed,"
                                "like_count,comments_count",
                      "access_token": self.cfg.ig_token})
        ig = _get(f"{self.cfg.graph_url}/{media_id}/insights",
                  {"metric": "views,reach",
                   "access_token": self.cfg.ig_token})
        views_ig = _views_insights(ig, "views")
        views_fb = None
        curtidas_fb = comentarios_fb = 0
        pagina_id = str((item.get("recibos") or {}).get("pagina") or "")
        if pagina_id and getattr(self.cfg, "fb_page_id", ""):
            try:
                token_pagina = self._token_da_pagina()
                fb = _get(
                    f"{self.cfg.graph_url}/{pagina_id}/video_insights",
                    {"metric": "total_video_views",
                     "access_token": token_pagina})
                views_fb = _views_insights(fb, "total_video_views")
                social = _get(
                    f"{self.cfg.graph_url}/{pagina_id}",
                    {"fields": "likes.summary(true),"
                               "comments.summary(true)",
                     "access_token": token_pagina})
                curtidas_fb = int(((social.get("likes") or {})
                                   .get("summary") or {})
                                  .get("total_count") or 0)
                comentarios_fb = int(((social.get("comments") or {})
                                      .get("summary") or {})
                                     .get("total_count") or 0)
            except Exception as exc:
                views_fb = None
                self.registro.gravar(
                    "trial", "FB_INSIGHTS_FALHOU", str(exc)[:200],
                    item.get("id") or "")
        return {
            "permalink": midia.get("permalink") or "",
            "compartilhado": midia.get("is_shared_to_feed") is True,
            "views_instagram": views_ig,
            "views_facebook": views_fb,
            "curtidas": int(midia.get("like_count") or 0) + curtidas_fb,
            "comentarios": int(midia.get("comments_count") or 0)
            + comentarios_fb,
        }

    def tick(self, agora=None) -> dict:
        agora = agora or datetime.now(grade.FUSO)
        if getattr(self.cfg, "dry_run", False) or not getattr(
                self.cfg, "ig_token", ""):
            return {"acompanhando": 0, "motivo": "sem token/dry-run"}
        estado = self._ler()
        limiar = trial.limiar_views()
        mudou = False
        itens = {}
        for item in (self.fila.publicados() + self.fila.itens()):
            if isinstance(item, dict) and item.get("id"):
                itens[item["id"]] = item
        for chave, item in itens.items():
            recibo = str((item.get("recibos") or {}).get("instagram")
                         or "")
            # So acompanha quem nasceu trial (marca ou status do
            # publicador). Reel antigo normal, sem o campo, nao
            # vira "graduado" falso no primeiro tick do vigia.
            if not recibo or not (
                    item.get("trial_reel") is True
                    or item.get("trial_status")):
                continue
            if item.get("trial_status") in (
                    "nao_confirmado_saiu_normal",):
                continue
            reg = estado.get(chave) or {
                "chave": chave, "media_id": recibo,
                "status": "acompanhando",
                "publicado_em": item.get("publicado_em")
                or item.get("quando") or "",
                "limiar_views": limiar,
                "youtube": str((item.get("recibos") or {}).get("youtube")
                               or ""),
            }
            if reg.get("status") in ("graduado", "expirado"):
                estado[chave] = reg
                continue
            ultima = reg.get("ultima_consulta") or ""
            if ultima:
                try:
                    quando_ultima = datetime.fromisoformat(ultima)
                    if (agora - quando_ultima).total_seconds() < \
                            trial.INTERVALO_CONSULTA_S:
                        estado[chave] = reg
                        continue
                except ValueError:
                    pass
            reg["limiar_views"] = limiar
            reg["ultima_consulta"] = agora.isoformat(timespec="seconds")
            try:
                medida = self._medir(item, recibo)
            except Exception as exc:
                reg["ultimo_erro"] = str(exc)[:200]
                estado[chave] = reg
                mudou = True
                continue
            reg["ultimo_erro"] = ""
            reg["permalink"] = medida["permalink"] or reg.get("permalink", "")
            reg["views_instagram"] = medida["views_instagram"]
            reg["views_facebook"] = medida["views_facebook"]
            reg["views_total"] = (medida["views_instagram"] or 0) + \
                (medida["views_facebook"] or 0)
            reg["curtidas"] = medida["curtidas"]
            reg["comentarios"] = medida["comentarios"]
            limiar = trial.limiar_dinamico(medida["curtidas"],
                                           medida["comentarios"])
            reg["limiar_views"] = limiar
            try:
                publicado = datetime.fromisoformat(
                    str(reg.get("publicado_em") or "").replace("Z", "+00:00"))
                idade_h = (agora - publicado).total_seconds() / 3600
            except ValueError:
                idade_h = 0
            reg["idade_horas"] = round(idade_h, 1)
            if idade_h >= 24 and "views_24h" not in reg:
                reg["views_24h"] = reg["views_total"]
            if medida["compartilhado"]:
                reg["status"] = "graduado"
                reg["graduado_em"] = agora.isoformat(timespec="seconds")
                self.registro.gravar(
                    "trial", "GRADUADO",
                    f"IG+FB={reg['views_total']} limiar={limiar}", chave)
                aviso.avisar_trial_graduado(reg)
            elif reg["views_total"] >= limiar:
                if reg.get("status") != "pronto_pra_compartilhar":
                    reg["status"] = "pronto_pra_compartilhar"
                    reg["limiar_em"] = agora.isoformat(timespec="seconds")
                    self.registro.gravar(
                        "trial", "LIMIAR_BATIDO",
                        f"IG+FB={reg['views_total']} limiar={limiar}",
                        chave)
                    recibo_aviso, _ = aviso.avisar_trial_pronto(reg)
                    if recibo_aviso:
                        reg["aviso_limiar"] = recibo_aviso
            elif idade_h >= trial.JANELA_HORAS:
                reg["status"] = "expirado"
                self.registro.gravar(
                    "trial", "EXPIRADO_72H",
                    f"IG+FB={reg['views_total']} limiar={limiar}", chave)
            estado[chave] = reg
            mudou = True
        if mudou:
            self._gravar(estado)
        return {"acompanhando": len(estado), "limiar_views": limiar}
