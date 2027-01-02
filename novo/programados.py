"""Roteiros programados: a esteira automática SÓ produz a partir
dos roteiros que o assistente escreveu e inseriu (ordem do dono
em 25/12/2026).

O assistente programa os roteiros até um dia definido; a máquina
pesquisa, puxa material e produz sozinha a partir deles, vaga mais
próxima primeiro. Acabaram os roteiros programados, a máquina PARA
(pausa) esperando roteiro novo — nunca inventa tema nem roteiro.
Preencher vaga vazia sem roteiro é o cérebro, com
PRODUCAO_AUTO ligado (padrão desde 01/01/2027), só na vaga
mais próxima até 24h — nunca por cima de roteiro daqui.

Estoque em `roteiros-programados.json` no cofre (só texto).
Status: pronto -> producao -> produzido/erro (5 tentativas).
Mesma chave (série+horário) com roteiro novo substitui o antigo
enquanto não produziu; produzido nunca é mexido (Lei 1).
"""
import json
import threading
import urllib.request
from datetime import datetime, timedelta

import cofre

from . import aviso, grade, trial
from . import mundo
from .roteiros import aprovar

OBJETO = "roteiros-programados.json"
MAX_TENTATIVAS = 5
# O bot espera o motor por ate 60 min (teto_trabalho) e o render no
# hardware fraco passa disso. Recuperar aos 45 min declarava "preso"
# um render VIVO: alerta de retomado + producao duplicada do zero
# (26/12/2026). So e resto de processo morto bem depois do teto, e
# mesmo assim so se o motor nao estiver ocupado renderizando.
TRAVADO_MIN = 150
# Producao sem thread viva neste processo = orfa de deploy/queda:
# mesmo desenho do longo (TRAVA_ORFA_MIN). Sem isto o roteiro
# ficava preso 150 min e o aviso pingava o dono (26/12).
ORFA_MIN = 15
# Retomada que se cura sozinha com a vaga longe nao pinga: so
# avisa se a vaga esta perto/passada e ha risco real de faltar.
AVISO_RISCO_H = 2


class Programados:
    def __init__(self, cfg, registro, produzir=None, fila=None):
        self.cfg = cfg
        self.registro = registro
        self.fila = fila
        self._trava = threading.Lock()
        self.ultimo_estado = {"pausado": True,
                              "motivo": "sem roteiro programado"}
        if produzir is None:
            from .manual import produzir_pedido
            produzir = produzir_pedido
        self._produzir = produzir
        self._vivos = set()

    def _ler(self) -> list:
        dados = cofre.ler(self.cfg.posts_bucket, OBJETO, list, padrao=[],
                          estrito=True)
        itens = dados if isinstance(dados, list) else []
        # Grade predestinada: futuro da grade velha migra uma vez
        # só; roteiro de vaga passada NAO remapeia pra vaga futura
        # (produz/publica atrasado ou erro real) e mesmo tema nao
        # ganha segunda vaga (duplicado marcado) — 29/12/2026.
        # Pauta única: roteiro futuro ainda não produzido entra no
        # padrão na leitura, mesma chave/vaga, sem duplicar. Kids
        # sai pelo remapear (série fora da grade).
        adaptou = False
        for item in itens:
            if item.get("status") in ("pronto", "erro") and item.get("serie") != "kids":
                novo = mundo.adaptar_roteiro(item.get("roteiro") or {})
                if novo != item.get("roteiro"):
                    item["roteiro"] = novo
                    adaptou = True
        guardioes = []
        if self.fila is not None:
            try:
                guardioes = [i for i in
                             self.fila.itens() + self.fila.publicados()
                             if i.get("status") in
                             ("fila", "publicando", "publicado")]
            except Exception:
                guardioes = []
        if grade.remapear(itens, datetime.now(grade.FUSO),
                          grade.STATUS_VIVOS,
                          guardioes_ext=guardioes) or adaptou:
            self._gravar(itens)
        return itens

    def _gravar(self, itens: list) -> None:
        cofre.gravar(self.cfg.posts_bucket, OBJETO, itens)

    def adicionar(self, serie: str, quando: str,
                  roteiro: dict, trial_reel=None,
                  trial_graduation_strategy=None) -> tuple[dict, bool]:
        """Programa um roteiro pra uma vaga. Valida antes de guardar:
        roteiro reprovado não entra no estoque."""
        serie = str(serie or "").strip().lower()
        quando = str(quando or "").strip()
        if not serie or len(quando) < 16:
            raise ValueError("programado precisa de serie e quando ISO")
        # Serie so na vaga predestinada dela: futura fora da vaga
        # e erro real na entrada, sem remapear em silencio depois.
        grade.validar_vaga_futura(serie, quando)
        # Marca de trial pode vir na entrada ou dentro do roteiro
        # (antes do aprovar, que só guarda campos do roteiro); o que
        # vale é o par canônico guardado no programado.
        bruto = dict(roteiro or {})
        marca = dict(bruto)
        if trial_reel is not None:
            marca["trial_reel"] = trial_reel
        if trial_graduation_strategy:
            marca["trial_graduation_strategy"] = \
                trial_graduation_strategy
        trial_reel, estrategia = trial.normalizar(marca)
        roteiro = aprovar(bruto, serie)
        chave = grade.chave_episodio(serie, quando)
        agora = datetime.now(grade.FUSO).isoformat(timespec="seconds")
        with self._trava:
            itens = self._ler()
            # Mesmo tema ja programado/produzido em outra vaga nao
            # duplica (Cuba urgente duplicada em 11/01): devolve o
            # dono existente, Lei 1. Erro/duplicado nao bloqueia.
            candidato = {"serie": serie,
                         "tema": roteiro.get("tema") or ""}
            dono = grade.duplicado_de(
                candidato,
                [i for i in itens
                 if i.get("id") != chave
                 and i.get("status") in ("pronto", "producao",
                                         "produzido")])
            if dono is not None:
                return dono, False
            for item in itens:
                if item.get("id") == chave:
                    if item.get("status") == "producao":
                        return item, False
                    if item.get("status") == "produzido":
                        # Mesmo tema = Lei 1, nao duplica. Tema novo =
                        # episodio novo na vaga (o produzido ja saiu e
                        # foi remapeado por engano, Guerra 30/12/2026):
                        # substitui e volta a pronto pra produzir.
                        tema_velho = (item.get("roteiro") or {}).get("tema")
                        if not roteiro.get("tema") or roteiro.get("tema") == tema_velho:
                            return item, False
                    if (item.get("roteiro") == roteiro
                            and item.get("trial_reel") is trial_reel
                            and item.get("trial_graduation_strategy")
                            == estrategia):
                        return item, False
                    item.update(roteiro=roteiro, status="pronto",
                                trial_reel=trial_reel,
                                trial_graduation_strategy=estrategia,
                                tentativas=0, erro="",
                                atualizado_em=agora)
                    self._gravar(itens)
                    return item, False
            item = {"id": chave, "serie": serie, "quando": quando,
                    "roteiro": roteiro, "status": "pronto",
                    "trial_reel": trial_reel,
                    "trial_graduation_strategy": estrategia,
                    "tentativas": 0, "erro": "", "criado_em": agora}
            itens.append(item)
            self._gravar(itens)
        return item, True

    def adicionar_urgente(self, chave, serie, roteiro):
        """Noticia pesada: fura grade, pausa o resto, publica ja."""
        serie=str(serie or "").strip().lower(); chave=str(chave or "").strip()
        if not chave or not serie: raise ValueError("urgente precisa chave e serie")
        roteiro=aprovar(dict(roteiro or {}), serie)
        agora=datetime.now(grade.FUSO).isoformat(timespec="seconds")
        with self._trava:
            itens=self._ler()
            for item in itens:
                if item.get("id")==chave: return item, False
            dono=grade.duplicado_de({"serie":serie,"tema":roteiro.get("tema") or ""},[i for i in itens if i.get("status") in ("pronto","producao","produzido")])
            if dono is not None: return dono, False
            item={"id":chave,"serie":serie,"quando":agora,"roteiro":roteiro,"status":"pronto","tentativas":0,"erro":"","criado_em":agora,"urgente":True}
            itens.append(item); self._gravar(itens)
        self.pausar_motor()
        return item, True

    def pausar_motor(self):
        try:
            req=urllib.request.Request(f"{self.cfg.cortes_url}/pausar",data=b"{}",method="POST",headers={"Content-Type":"application/json",**({"X-Cortes-Chave":self.cfg.cortes_chave} if self.cfg.cortes_chave else {})})
            with urllib.request.urlopen(req,timeout=5) as r:
                return json.loads(r.read().decode("utf-8") or "{}")
        except Exception as exc:
            return {"ok": False, "erro": str(exc)[:200]}

    def curtos_hoje_faltantes(self, agora=None) -> list:
        """Vagas de hoje ainda sem curto pronto e bonito.

        Regra do dono (02/01/2027): sem os tres horarios de hoje
        prontos, o motor nem vai pro longo. Pronto e bonito =
        episodio VIVO na vaga (fila/publicando/publicado, ja
        passou na conferencia do motor). Roteiro sozinho nao
        conta e programado "produzido" tambem nao: episodio
        barrado/reprovado ou sumido da fila deixa o programado
        produzido ate a reconciliacao, mas a vaga esta torta e
        precisa refazer -- contar isso abria o gate pro longo
        roubar o motor da vaga que falta. Fila ausente/ilegivel
        = todas faltando (fail-closed)."""
        agora = agora or datetime.now(grade.FUSO)
        hoje = agora.date().isoformat()
        prontas = set()
        if self.fila is not None:
            try:
                episodios = self.fila.itens() + self.fila.publicados()
            except Exception:
                episodios = []
            for ep in episodios:
                quando = str(ep.get("quando") or "")
                if quando[:10] == hoje and ep.get("status") in (
                        "fila", "publicando", "publicado"):
                    prontas.add(quando[11:16])
        return [h for h in grade.VAGAS_HORAS if h not in prontas]

    def tres_curtos_hoje_prontos(self, agora=None) -> bool:
        return not self.curtos_hoje_faltantes(agora)

    def tem_urgente(self):
        return any(i.get("urgente") and i.get("status") in ("pronto","producao") for i in self._ler())

    def remover(self, rid: str) -> bool:
        """Exclui um roteiro programado não produzido (ordem do dono:
        substituto direto publicado fora não pode duplicar quando a
        máquina voltar). Produzido nunca é mexido (Lei 1)."""
        with self._trava:
            itens = self._ler()
            restantes = [i for i in itens
                         if not (i.get("id") == rid
                                 and i.get("status") != "produzido")]
            if len(restantes) == len(itens):
                return False
            self._gravar(restantes)
            return True

    def listar(self) -> list:
        return sorted(self._ler(), key=lambda i: i.get("quando") or "")

    def resumo(self) -> dict:
        itens = self.listar()
        por_status = {}
        for item in itens:
            por_status[item.get("status") or "?"] = \
                por_status.get(item.get("status") or "?", 0) + 1
        prontos = [i for i in itens if i.get("status") == "pronto"]
        return {"total": len(itens), "por_status": por_status,
                "pausado": not prontos,
                "proximo": ({"id": prontos[0]["id"],
                             "quando": prontos[0].get("quando")}
                            if prontos else None),
                "ultimo_programado": (itens[-1].get("quando")
                                      if itens else "")}

    def _motor_ocupado(self) -> bool:
        """Motor renderizando = producao viva, nao roteiro preso."""
        try:
            with urllib.request.urlopen(
                    f"{self.cfg.cortes_url}/saude", timeout=5) as r:
                return bool(json.loads(r.read().decode("utf-8"))
                            .get("ocupado"))
        except Exception:
            return False

    def _recuperar_travados(self, itens, agora) -> bool:
        """Devolve pra fila o que ficou preso em produção por processo morto."""
        if self._motor_ocupado():
            return False
        mudou = False
        for item in itens:
            if item.get("status") != "producao":
                continue
            try:
                marcado = datetime.fromisoformat(str(item.get("disparado_em") or ""))
            except ValueError:
                marcado = None
            idade_min = ((agora - marcado).total_seconds() / 60
                         if marcado is not None else TRAVADO_MIN + 1)
            orfa = item.get("id") not in self._vivos and idade_min > ORFA_MIN
            if idade_min < TRAVADO_MIN and not orfa:
                continue
            item.update(status="pronto", erro="",
                        disparado_em="",
                        tentativas=max(int(item.get("tentativas") or 0) - 1, 0))
            self.registro.gravar(
                "programados", "RETOMOU",
                f"{item['id']}: produção anterior não terminou", item["id"])
            try:
                vaga = datetime.fromisoformat(str(item.get("quando") or ""))
            except ValueError:
                vaga = None
            if vaga is not None and vaga.tzinfo is None:
                vaga = vaga.replace(tzinfo=grade.FUSO)
            if vaga is None or (vaga - agora).total_seconds() <= AVISO_RISCO_H * 3600:
                aviso.avisar_recuperado(
                    item["id"], "a produção anterior não terminou (deploy ou queda); "
                                "o roteiro voltou pra fila")
            mudou = True
        return mudou


    def _reconciliar_produzidos(self, itens) -> bool:
        """Produzido sem episodio vivo/publicado volta a pronto.

        Episodio barrado na trava (ou sumido da fila) fechava o
        roteiro como produzido pra sempre: a vaga cancelava em
        silencio (Comercial/Voz 29/12). Barrado nao e publicado:
        o mesmo roteiro refaz a mesma vaga, sem remapear. Teto de
        tentativas evita loop de material que sempre barra.
        Fila ilegivel = nao mexe (fail-closed, Lei 1)."""
        if self.fila is None:
            return False
        try:
            episodios = self.fila.itens() + self.fila.publicados()
        except Exception:
            return False
        vivos = set()
        for ep in episodios:
            if ep.get("status") not in ("fila", "publicando",
                                        "publicado"):
                continue
            for campo in ("id", "chave_idempotencia",
                          "chave_original"):
                if ep.get(campo):
                    vivos.add(str(ep[campo]))
            if ep.get("serie") and ep.get("quando"):
                vivos.add(grade.chave_episodio(
                    ep["serie"], ep["quando"]))
        mudou = False
        for item in itens:
            if item.get("status") != "produzido":
                continue
            if item.get("id") in vivos:
                continue
            tentativas = int(item.get("tentativas") or 0) + 1
            item.update(
                status="erro" if tentativas >= MAX_TENTATIVAS
                else "pronto",
                tentativas=tentativas,
                erro="episodio barrado/sumido da fila: refazendo "
                     "a mesma vaga sem remapear")
            self.registro.gravar(
                "programados", "REFAZ_VAGA",
                f"{item['id']}: produzido sem episodio vivo, "
                f"volta a pronto (tentativa {tentativas})",
                item["id"])
            mudou = True
        return mudou

    def tick(self, agora=None) -> list:
        """Uma volta: produz o programado mais próximo, ou PAUSA.

        Sem roteiro programado pronto, não produz nada e não inventa:
        devolve [] com o estado pausado registrado.
        """
        agora = agora or datetime.now(grade.FUSO)
        with self._trava:
            itens = self._ler()
            if self._recuperar_travados(itens, agora):
                self._gravar(itens)
            if self._reconciliar_produzidos(itens):
                self._gravar(itens)
            # Um render por vez: com producao viva neste processo,
            # nao dispara o proximo. Em 28/12/2026 o tick disparou
            # kids 08:30 e 09:00 ao mesmo tempo, duplicando a vaga
            # das 8h e prendendo o motor. Orfa de deploy (sem
            # thread viva) quem recupera e _recuperar_travados.
            if any(i.get("urgente") and i.get("status")=="pronto" for i in itens):
                self.pausar_motor()
            if any(i.get("status") == "producao" and not i.get("urgente")
                   and i.get("id") in self._vivos for i in itens) and not any(i.get("urgente") and i.get("status")=="pronto" for i in itens):
                self.ultimo_estado = {
                    "pausado": True,
                    "motivo": "producao em curso — um render por vez"}
                return []
            candidatos = []
            for i in itens:
                if i.get("status") != "pronto":
                    continue
                try:
                    vaga = datetime.fromisoformat(
                        str(i.get("quando") or ""))
                except ValueError:
                    continue
                if vaga.tzinfo is None:
                    vaga = vaga.replace(tzinfo=grade.FUSO)
                # So grade vigente: vaga predestinada futura ou
                # AINDA NA JANELA dela (refazer a mesma vaga torta/
                # vazia a tempo de publicar). O vaga > agora antigo
                # excluía a janela: barrado às 19h30 nunca refazia,
                # mesmo com 20min de janela sobrando (01/01/2027).
                # Passou a janela, resto velho nao produz nem tranca.
                na_janela = (agora - vaga).total_seconds() \
                    <= grade.JANELA_PUBLICACAO_MIN * 60
                if i.get("urgente") or (na_janela and grade.vaga_predestinada(str(i.get("serie") or ""), vaga)):
                    candidatos.append(i)
            if not candidatos:
                self.ultimo_estado = {
                    "pausado": True,
                    "motivo": "sem roteiro programado — máquina parada "
                              "esperando roteiro do assistente"}
                return []
            candidatos.sort(key=lambda i: (not i.get("urgente"), i.get("quando") or ""))
            # Janela de estoque: curto só produz até 24h antes da
            # vaga. Sem isso a esteira torra o motor em vídeo de
            # depois de amanhã e o longo (vaga vencida) fica faminto
            # no 409 pra sempre (25/12/2026 23:55).
            limite = (agora + timedelta(hours=24)).isoformat()
            if not candidatos[0].get("urgente") and str(candidatos[0].get("quando") or "") > limite:
                self.ultimo_estado = {
                    "pausado": True,
                    "motivo": "estoque cheio na janela de 24h — "
                              "motor livre pro longo"}
                return []
            item = candidatos[0]
            item.update(status="producao",
                        disparado_em=agora.isoformat(timespec="seconds"),
                        erro="")
            self._gravar(itens)
            self._vivos.add(item["id"])
            item = dict(item)
        self.ultimo_estado = {"pausado": False,
                              "motivo": f"produzindo {item['id']}"}
        try:
            try:
                # Roteiro legado (antes do trial) nao tem o campo:
                # ausente e trial por padrao, nunca False. So o
                # trial_reel=false explicito sai normal no IG.
                episodio = self._produzir(item["serie"], item["quando"], item["roteiro"], cfg=self.cfg, chave=item["id"], urgente=bool(item.get("urgente")), trial_reel=item.get("trial_reel"), trial_graduation_strategy=item.get("trial_graduation_strategy"))
            except TypeError:
                if item.get("trial_reel") is not False:
                    # Produtor velho sem trial: repetir sem a marca
                    # publicaria normal fingindo teste. Fail-closed.
                    raise
                episodio = self._produzir(item["serie"], item["quando"], item["roteiro"], cfg=self.cfg)
        except Exception as exc:
            if "chave do motor" in str(exc) or "403" in str(exc):
                # Chave divergente bot x motor não é erro do roteiro:
                # PAUSA sem queimar tentativa (teto 5) e sem avançar
                # pro próximo — senão a esteira torra o lote inteiro
                # em minutos esperando o agente local alinhar o .env.
                self._marcar(item["id"], status="pronto", erro=str(exc)[:400])
                self.ultimo_estado = {
                    "pausado": True,
                    "motivo": "chave do motor divergente — produção "
                              "pausada sem queimar tentativa"}
                aviso.avisar_falha("motor", "CORTES_CHAVE", exc)
                return []
            if "pausad" in str(exc).lower() or "409" in str(exc) or "motor ocupado" in str(exc).lower():
                # Motor ocupado produzindo outro episódio não é erro do
                # roteiro: PAUSA sem queimar tentativa (teto 5) e sem
                # avançar pro próximo. Em 25/12/2026 o tick torrou 3
                # roteiros em erro só com 409 enquanto o motor renderizava.
                self._marcar(item["id"], status="pronto", erro=str(exc)[:400])
                self.ultimo_estado = {
                    "pausado": True,
                    "motivo": "motor ocupado — produção pausada sem "
                              "queimar tentativa"}
                return []
            if aviso.eh_transitorio(exc):
                # Timeout/conexão caída não prova falha (Lei 1):
                # render no hardware fraco passa de 30 min e deploy
                # derruba a conexão no meio. Pausa sem queimar
                # tentativa e sem alerta; próximo ciclo confere pela
                # chave (fila/motor ocupado) antes de repetir.
                self._marcar(item["id"], status="pronto", erro=str(exc)[:400])
                self.ultimo_estado = {
                    "pausado": True,
                    "motivo": "transitório esperando o motor — produção "
                              "pausada sem queimar tentativa"}
                return []
            if "já existe na fila" in str(exc):
                # Lei 1: já produzido/enfileirado — não duplica.
                self._marcar(item["id"], status="produzido", erro="")
                return []
            tentativas = int(item.get("tentativas") or 0) + 1
            status = "erro" if tentativas >= MAX_TENTATIVAS else "pronto"
            self._marcar(item["id"], status=status,
                         tentativas=tentativas, erro=str(exc)[:400])
            self.registro.gravar(
                "programados", "ERRO",
                f"{item['id']} tentativa {tentativas}: {exc}",
                item["id"])
            aviso.avisar_falha(
                "produzir", item["id"], exc,
                nota=(f"Desisti deste roteiro depois de {tentativas} "
                      "tentativas." if status == "erro" else ""))
            return []
        self._marcar(item["id"], status="produzido", erro="",
                     produzido_em=datetime.now(grade.FUSO)
                     .isoformat(timespec="seconds"))
        self.registro.gravar("programados", "PRODUZIU",
                             item["id"], item["id"])
        self._avisar_grade_se_cheia(item)
        return [episodio]

    def _avisar_grade_se_cheia(self, item):
        """Grade do dia inteira produzida = um aviso pequeno só
        (ordem do dono em 25/12/2026), nada de aviso por vídeo."""
        dia = str(item.get("quando") or "")[:10]
        if not dia:
            return
        do_dia = [i for i in self.listar()
                  if str(i.get("quando") or "")[:10] == dia]
        horas = {str(i.get("quando"))[11:16] for i in do_dia
                 if i.get("status") == "produzido"}
        if not set(grade.VAGAS_HORAS) <= horas:
            return
        vagas = [(h, grade.NOME.get(
            next(i["serie"] for i in do_dia
                 if str(i.get("quando"))[11:16] == h), "?"))
            for h in grade.VAGAS_HORAS]
        aviso.avisar_grade_preenchida(dia, vagas)

    def _marcar(self, rid: str, **campos):
        self._vivos.discard(rid)
        with self._trava:
            itens = self._ler()
            for item in itens:
                if item.get("id") == rid:
                    item.update(campos)
                    self._gravar(itens)
                    return item
        return None
