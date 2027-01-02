"""Histórias longas: o Muse programa os roteiros, o bot dispara um
por dia pro motor e o vídeo sobe direto no YouTube — sem passar
pelo cofre de arquivos.

O roteiro mora em `longo-roteiros.json` no bucket do cofre (só
texto, nunca vídeo). Status: pronto -> producao -> publicado/erro.
Uma produção por vez; falha volta pra `pronto` e tenta no dia
seguinte, até 5 tentativas — depois fica `erro` pra revisão.
"""
import hashlib
import json
import re
import threading
import urllib.error
import urllib.request
from datetime import datetime, time as hora_do_dia

import cofre

from . import aviso, grade, legenda, mundo, youtube

OBJETO = "longo-roteiros.json"
TETO_LONGO_SEG = 10800         # história real passa de 1h com downloads
MAX_TENTATIVAS = 5
TRAVA_PRODUCAO_H = 6           # producao mais velha que isso = travada
TRAVA_ORFA_MIN = 15            # producao sem thread viva = órfã de deploy
# Formato longo vigente no motor (5 = cama/efeito filtrados +
# deslize anti-congelamento, 28/12/2026). Bot em 4 com motor em 5
# regerava o estoque pronto em loop (Rosalind 29/12) e travava a
# grade: versao daqui tem que acompanhar FORMATO_VERSAO do motor.
# Estoque aguardando em versão velha regera antes da vaga; chegou
# a hora, o motor reconfere o guardado no arquivo antes de
# publicar e, reprovando, regera/segura com erro alto — nunca
# publica torto pra proteger a vaga.
FORMATO_LONGO_VERSAO = 7  # 7 = subtitulo narrado+brasao+transicao+fecho
# Itens que a conferência do longo tem que provar; ausência reprova.
ITENS_LONGO_OBRIGATORIOS = ("audio_estereo_48k",
                            "filme_movimento_real",
                            "audio_lufs_-14_aprox", "sem_chiado",
                            "sem_marca_fonte", "sem_congelamento",
                            "capa_existe", "vinheta_mundo",
                            "pauta_mesmo_mundo")


def _conferencia_longo_ok(resultado) -> list:
    """Motivos se o resultado do motor não prova chiado/capa/marca."""
    conferencia = (resultado or {}).get("conferencia") or {}
    itens = conferencia.get("itens") or {}
    return [f"conferencia do longo sem {nome} (ausencia reprova)"
            if nome not in itens else
            f"conferencia do longo reprovou: {nome}"
            for nome in ITENS_LONGO_OBRIGATORIOS if not itens.get(nome)]


class Longo:
    def __init__(self, cfg, registro):
        self.cfg = cfg
        self.registro = registro
        self._trava = threading.Lock()
        self._vivos = set()      # ids com thread de produção rodando
        self.ultimo_estado = {}

    # --- estoque de roteiros (cofre) ---
    def _ler(self) -> list:
        dados = cofre.ler(self.cfg.posts_bucket, OBJETO, list,
                          padrao=[], estrito=True)
        itens = dados if isinstance(dados, list) else []
        mudou = False
        for item in itens:
            if item.get("status") in ("pronto", "erro", "aguardando"):
                novo = mundo.adaptar_longo(item.get("roteiro") or {})
                if novo != item.get("roteiro"):
                    item["roteiro"] = novo
                    item["descricao"] = novo.get("descricao") or ""
                    mudou = True
        if mudou:
            self._gravar(itens)
        return itens

    def _gravar(self, itens: list) -> None:
        cofre.gravar(self.cfg.posts_bucket, OBJETO, itens)

    def _marcar(self, rid: str, **campos):
        with self._trava:
            itens = self._ler()
            for item in itens:
                if item.get("id") == rid:
                    item.update(campos)
                    self._gravar(itens)
                    return item
        return None

    def adicionar(self, roteiro: dict, roteiro_id: str = "") -> tuple[dict, bool]:
        """Guarda um roteiro pronto pra fila diária. Idempotente por id.

        Mesmo id com roteiro novo SUBSTITUI o antigo quando ele ainda
        não publicou (pronto/erro): roteiro velho reprovado pelo dono
        não pode bloquear a fila pra sempre sem rota de troca. Item em
        produção ou publicado nunca é mexido (Lei 1: não duplicar).
        """
        roteiro = mundo.adaptar_longo(dict(roteiro or {}))
        titulo = str(roteiro.get("titulo") or "").strip()
        cenas = roteiro.get("cenas")
        if not titulo or not isinstance(cenas, list) or not cenas:
            raise ValueError("roteiro longo precisa de titulo e cenas")
        for i, cena in enumerate(cenas):
            cena = cena if isinstance(cena, dict) else {}
            if not str(cena.get("fala") or "").strip():
                raise ValueError(f"cena {i + 1} sem fala")
            if not (cena.get("busca") or []):
                raise ValueError(f"cena {i + 1} sem busca")
        rid = re.sub(r"[^A-Za-z0-9._-]+", "-",
                     str(roteiro_id or roteiro.get("id") or titulo))
        rid = (rid[:80].strip("-")
               or hashlib.sha1(titulo.encode()).hexdigest()[:12])
        with self._trava:
            itens = self._ler()
            for item in itens:
                if item.get("id") == rid:
                    if item.get("status") in ("producao", "publicado"):
                        return item, False
                    if item.get("roteiro") == roteiro and \
                            item.get("status") != "erro":
                        return item, False
                    item.update(
                        titulo=titulo,
                        tema=str(roteiro.get("tema") or ""),
                        descricao=str(roteiro.get("descricao") or ""),
                        roteiro=roteiro, status="pronto",
                        tentativas=0, erro="", ultimo_disparo="",
                        atualizado_em=datetime.now(grade.FUSO)
                        .isoformat(timespec="seconds"))
                    self._gravar(itens)
                    return item, False
            item = {
                "id": rid,
                "titulo": titulo,
                "tema": str(roteiro.get("tema") or ""),
                "descricao": str(roteiro.get("descricao") or ""),
                "roteiro": roteiro,
                "status": "pronto",
                "tentativas": 0,
                "erro": "",
                "criado_em": datetime.now(grade.FUSO)
                .isoformat(timespec="seconds"),
            }
            itens.append(item)
            self._gravar(itens)
        return item, True

    def listar(self) -> list:
        return sorted(self._ler(), key=lambda i: i.get("criado_em") or "")

    # --- disparo diário ---
    def _hora_limite(self, agora: datetime) -> datetime:
        try:
            h, m = (int(x) for x in str(self.cfg.longo_hora).split(":"))
        except Exception:
            h, m = 22, 0
        return agora.replace(hour=h, minute=m, second=0, microsecond=0)

    def _motor_ocupado_com(self, rid: str) -> bool:
        """O motor ainda está renderizando este roteiro?

        Deploy reinicia o bot e mata a thread, mas o render continua
        lá dentro. Devolver o item para a fila nesse momento só troca
        "produção em andamento" por tentativa gasta.
        """
        try:
            with urllib.request.urlopen(
                    f"{self.cfg.cortes_url}/saude", timeout=5) as r:
                dados = json.loads(r.read().decode("utf-8") or "{}")
        except Exception:
            return False
        return bool(dados.get("ocupado")) and \
            str(dados.get("ultima_chave") or "") == rid

    def _resgatar_travadas(self, agora: datetime) -> None:
        with self._trava:
            itens = self._ler()
            mudou = False
            for item in itens:
                if item.get("status") != "producao":
                    continue
                try:
                    disparo = datetime.fromisoformat(
                        item.get("disparado_em") or "")
                except Exception:
                    disparo = agora
                idade_s = (agora - disparo).total_seconds()
                if idade_s > TRAVA_PRODUCAO_H * 3600:
                    item.update(status="pronto",
                                erro="produção travada há mais de "
                                f"{TRAVA_PRODUCAO_H}h")
                    mudou = True
                    continue
                if item.get("id") in self._vivos:
                    continue
                if idade_s <= TRAVA_ORFA_MIN * 60:
                    continue
                if self._motor_ocupado_com(str(item.get("id"))):
                    item["disparado_em"] = agora.isoformat(
                        timespec="seconds")
                    mudou = True
                    continue
                # Devolve para a fila hoje mesmo: o motor devolve o
                # `resultado.json` do vídeo que já subiu, sem subir de novo.
                item.update(status="pronto", erro="produção órfã",
                            ultimo_disparo="")
                mudou = True
            if mudou:
                self._gravar(itens)

    # Erro cuja causa era código e já foi corrigido na main não pode
    # travar o roteiro pra sempre esperando disparo manual (dono,
    # 25/12/2026 23:55: voz edge com rate inválido queimou as 5
    # tentativas). Revive sozinho pra produção em estoque, uma vez
    # por causa: se falhar de novo pelo mesmo motivo, o contador
    # volta a subir e o teto protege.
    # 26/12/2026: ganho de musica por faixa e cena alargando a busca
    # (motor 20c7d0c) corrigiram musica_audivel_stem (agi) e fontes
    # somaram 0s (Henrietta); sem entrar aqui, os dois ficavam em
    # erro pra sempre mesmo com o motor consertado.
    _CAUSAS_CORRIGIDAS = ("voz edge", "invalid rate", "validate_string_param",
                         "nenhuma fonte cobriu", "sem youtube",
                         "musica_audivel_stem", "fontes somaram")

    def _reviver_erro_de_codigo(self) -> None:
        with self._trava:
            itens = self._ler()
            mudou = False
            for item in itens:
                if item.get("status") != "erro":
                    continue
                erro = str(item.get("erro") or "").lower()
                if any(c in erro for c in self._CAUSAS_CORRIGIDAS):
                    item.update(status="pronto", tentativas=0, erro="",
                                ultimo_disparo="")
                    mudou = True
                    self.registro.gravar(
                        "longo", "REVIVEU", item.get("id") or "",
                        item.get("id") or "")
            if mudou:
                self._gravar(itens)

    def _reservar(self, agora: datetime, manual: bool = False,
                  roteiro_id: str = ""):
        """Pega o próximo pronto e já marca produção, na mesma trava.

        Tick do relógio e disparo do Muse podem chegar juntos: conferir
        e marcar em dois passos deixava os dois levarem o mesmo roteiro
        e duas produções escreverem na mesma pasta.

        `manual` ignora a regra de um por dia: o dono clicando é para
        tentar de novo agora, não amanhã.
        """
        with self._trava:
            itens = self._ler()
            for item in itens:
                if item.get("status") != "pronto":
                    continue
                if roteiro_id and item.get("id") != roteiro_id:
                    continue
                # Vaga: hoje se ainda não publicou hoje; senão amanhã.
                # Produzir é antecipado (estoque), publicar é na vaga.
                hoje = agora.date()
                publicou_hoje = any(
                    (i.get("publicado_em") or "")[:10]
                    == hoje.isoformat() for i in itens)
                from datetime import timedelta
                vaga = hoje + timedelta(days=1) if publicou_hoje else hoje
                item.update(status="producao", vaga=vaga.isoformat(),
                            disparado_em=agora.isoformat(timespec="seconds"),
                            erro="")
                self._gravar(itens)
                return dict(item)
        return None

    def tick(self, agora: datetime | None = None,
             tres_curtos_hoje_prontos: bool = False) -> dict:
        """Relógio do longo (correção do dono em 25/12/2026): às 22h
        o vídeo tem que estar PRONTO, não começar a produzir.
        Roteiro inserido produz na primeira janela livre do motor,
        horas antes, e fica em estoque (`aguardando`); às 22h só
        publica. Ocupado/timeout/chave retenta sozinho sem torrar.
        Às 20h sem estoque pronto pra vaga de hoje = erro real."""
        agora = agora or datetime.now(grade.FUSO)
        estado = {"disparou": "", "motivo": ""}
        self.ultimo_estado = estado
        if not getattr(self.cfg, "longo_ativo", True):
            estado["motivo"] = "LONGO_ATIVO=0"
            return estado
        try:
            if not youtube.autorizado():
                estado["motivo"] = "youtube sem autorização"
                return estado
        except Exception as exc:
            estado["motivo"] = f"youtube: {exc}"[:200]
            return estado
        self._resgatar_travadas(agora)
        self._reviver_erro_de_codigo()
        for item in self._ler():
            if item.get("status") == "publicado" and not item.get("youtube"):
                self._marcar(item["id"], status="pronto", tentativas=0,
                             publicado_em="", vaga="",
                             erro="publicado sem youtube, volta pra fila")
        itens = self._ler()
        if any(i.get("status") == "producao"
               or i.get("id") in self._vivos for i in itens):
            estado["motivo"] = "produção em andamento"
            return estado
        hoje = agora.date().isoformat()
        aguardando = next((i for i in itens
                           if i.get("status") == "aguardando"), None)
        if aguardando:
            vaga = aguardando.get("vaga") or hoje
            na_hora = vaga < hoje or (
                vaga == hoje and agora >= self._hora_limite(agora))
            if not na_hora and tres_curtos_hoje_prontos and aguardando.get(
                    "formato_versao") != FORMATO_LONGO_VERSAO:
                # Estoque nasceu no formato velho e ainda há folga:
                # regera no formato vigente pra mesma vaga.
                self._marcar(aguardando["id"], status="pronto",
                             erro="formato velho: regerando")
                item = self._reservar(
                    agora, roteiro_id=aguardando["id"])
                if item:
                    self._disparar(item, publicar=False)
                    estado.update(disparou=item["id"],
                                  motivo="regerando estoque formato novo")
                    return estado
            if na_hora:
                item = self._marcar(aguardando["id"], status="producao",
                                    disparado_em=agora.isoformat(
                                        timespec="seconds"), erro="")
                self._disparar(item, publicar=True)
                estado.update(disparou=item["id"], motivo="publicando")
                return estado
            estado["motivo"] = f"estoque pronto, vaga {vaga} 22h"
            return estado
        if not tres_curtos_hoje_prontos:
            # Regra exata do dono (02/01/2027): sem os tres
            # pequenos de hoje prontos, motor nao faz longo de
            # hoje nem futuro. Publicar estoque ja pronto as 22h
            # (acima) nao e produzir e nao e segurado. Antes do
            # alerta das 20h: sem gate aberto nao ha "produzindo
            # agora" pra anunciar.
            estado["motivo"] = (
                "aguardando os tres curtos de hoje prontos -- "
                "longo nao dispara")
            return estado
        # alerta das 20h: vaga de hoje sem estoque pronto
        publicou_hoje = any((i.get("publicado_em") or "")[:10] == hoje
                            for i in itens)
        if (agora.hour >= 20 and not publicou_hoje
                and any(i.get("status") == "pronto" for i in itens)):
            try:
                aviso.avisar_falha(
                    "longo", "estoque-20h",
                    "20h e o longo de hoje ainda não está pronto em "
                    "estoque; produzindo agora, publicação pode atrasar")
            except Exception:
                pass  # alerta nunca derruba o relógio
        item = self._reservar(agora)
        if not item:
            estado["motivo"] = "sem roteiro pronto"
            return estado
        self._disparar(item, publicar=False)
        estado.update(disparou=item["id"], motivo="produzindo estoque")
        return estado

    def disparar_agora(self, roteiro_id: str = "",
                       tres_curtos_hoje_prontos: bool = False) -> dict:
        """Disparo manual (Muse/dono): ignora o horário, respeita
        uma produção por vez e o teto de tentativas. Com id, dispara
        aquele roteiro — nunca o primeiro da fila por engano.
        Manual nao fura a regra dos tres curtos (02/01/2027):
        produzir longo novo sem os tres de hoje prontos e bonito
        barra aqui tambem; publicar estoque ja pronto nao e
        produzir e segue liberado."""
        agora = datetime.now(grade.FUSO)
        self._resgatar_travadas(agora)
        with self._trava:
            rodando = [i for i in self._ler()
                       if i.get("status") == "producao"
                       or i.get("id") in self._vivos]
        if rodando:
            return {"ok": False, "erro": "produção em andamento"}
        aguardando = next(
            (i for i in self._ler() if i.get("status") == "aguardando"
             and (not roteiro_id or i.get("id") == roteiro_id)), None)
        if aguardando:
            item = self._marcar(aguardando["id"], status="producao",
                                erro="")
            self._disparar(item, publicar=True)
            return {"ok": True, "id": item["id"],
                    "titulo": item.get("titulo")}
        if not tres_curtos_hoje_prontos:
            return {"ok": False,
                    "erro": "aguardando os tres curtos de hoje "
                            "prontos -- longo nao dispara"}
        item = self._reservar(agora, manual=True,
                              roteiro_id=str(roteiro_id or ""))
        if not item:
            return {"ok": False, "erro": "sem roteiro pronto"}
        self._disparar(item, publicar=False)
        return {"ok": True, "id": item["id"],
                "titulo": item.get("titulo")}

    def _disparar(self, item: dict, publicar: bool = False) -> None:
        """Só sobe a thread: o item já vem reservado por `_reservar`."""
        rid = item["id"]
        self._vivos.add(rid)
        threading.Thread(target=self._produzir,
                         args=(item, publicar),
                         daemon=True).start()
        self.registro.gravar("longo", "DISPAROU",
                             f"{rid} {item.get('titulo')}", rid)

    def _motor(self, dados: dict) -> dict:
        corpo = json.dumps(dados, ensure_ascii=False).encode("utf-8")
        cabecalhos = {"Content-Type": "application/json"}
        if self.cfg.cortes_chave:
            cabecalhos["X-Cortes-Chave"] = self.cfg.cortes_chave
        req = urllib.request.Request(
            f"{self.cfg.cortes_url}/longo", data=corpo, method="POST",
            headers=cabecalhos)
        try:
            with urllib.request.urlopen(req, timeout=TETO_LONGO_SEG) as r:
                return json.loads(r.read().decode("utf-8") or "{}")
        except urllib.error.HTTPError as exc:
            detalhe = exc.read().decode("utf-8", "replace")[:800]
            raise RuntimeError(f"motor /longo HTTP {exc.code}: {detalhe}")
        except Exception as exc:
            raise RuntimeError(f"motor /longo não respondeu: {exc}")

    def _produzir(self, item: dict, publicar: bool = False) -> None:
        rid = item["id"]
        try:
            roteiro = dict(item.get("roteiro") or {})
            roteiro = mundo.adaptar_longo(roteiro)
            roteiro["descricao"] = legenda.com_hashtags(
                str(roteiro.get("descricao")
                    or item.get("descricao") or ""),
                "documentario", item.get("vaga") or "")
            resultado = self._motor({
                "roteiro": roteiro,
                "chave": rid,
                "serie": "documentario",
                "titulo": item.get("titulo") or "",
                "publicar": publicar,
            })
            if resultado.get("pausado"):
                # Pausa pra curto de hoje entrar nao e erro nem
                # queima tentativa; checkpoint fica no motor.
                self._marcar(rid, status="pronto", ultimo_disparo="",
                             erro=str(resultado.get("erro") or
                                      "longo pausado")[:400])
                self.registro.gravar("longo", "PAUSADO", rid, rid)
                return
            motivos = _conferencia_longo_ok(resultado)
            if motivos:
                raise RuntimeError(
                    "longo sem prova de chiado/capa/marca: "
                    + "; ".join(motivos))
            if resultado.get("pronto") and not publicar:
                self._marcar(
                    rid, status="aguardando",
                    formato_versao=resultado.get("formato_versao"),
                    duracao_s=resultado.get("duracao_s"),
                    pronto_em=datetime.now(grade.FUSO)
                    .isoformat(timespec="seconds"), erro="")
                self.registro.gravar("longo", "ESTOQUE_PRONTO",
                                     rid, rid)
                return
            if not resultado.get("youtube"):
                raise RuntimeError(
                    f"motor devolveu sem youtube: {str(resultado)[:300]}")
            self._marcar(
                rid, status="publicado",
                formato_versao=resultado.get("formato_versao"),
                youtube=resultado.get("youtube") or "",
                video_id=resultado.get("video_id") or "",
                duracao_s=resultado.get("duracao_s"),
                publicado_em=datetime.now(grade.FUSO)
                .isoformat(timespec="seconds"),
                erro="")
            recibo, erro_aviso = aviso.avisar_longo_publicado({
                "titulo": item.get("titulo") or rid,
                "tema": item.get("tema") or "",
                "youtube": resultado.get("youtube") or "",
                "duracao_s": resultado.get("duracao_s"),
            })
            if recibo:
                self._marcar(rid, aviso_telegram=recibo)
            if erro_aviso:
                self.registro.gravar("longo", "ERRO_ALTO",
                                     erro_aviso, rid)
            self.registro.gravar("longo", "PUBLICOU",
                                 resultado.get("youtube") or "", rid)
        except Exception as exc:
            texto = str(exc).lower()
            if (aviso.eh_transitorio(exc)
                    or "chave do motor" in texto or "403" in texto
                    or "voz edge" in texto):
                # Espera/chave não é erro do roteiro: pausa sem queimar
                # tentativa E sem marcar o dia (correção do dono em
                # 25/12/2026: 409/timeout/chave não é disparo; o
                # relógio retenta sozinho no próximo ciclo, no mesmo
                # dia, até o motor liberar — nada de disparo manual
                # como solução nem de torrar a lista um por ciclo).
                # ultimo_disparo só fica quando o motor aceitou de
                # verdade (publicou ou erro real do roteiro). Lei 1:
                # a chave é o id; se o motor já produziu num timeout,
                # ele devolve o resultado gravado sem subir de novo.
                self._marcar(
                    rid,
                    status="aguardando" if publicar else "pronto",
                    ultimo_disparo="", erro=str(exc)[:400])
                self.registro.gravar("longo", "PAUSA", f"{rid}: {exc}", rid)
                return
            tentativas = int(item.get("tentativas") or 0) + 1
            status = "erro" if tentativas >= MAX_TENTATIVAS else "pronto"
            self._marcar(rid, status=status, tentativas=tentativas,
                         erro=str(exc)[:400])
            self.registro.gravar("longo", "ERRO",
                                 f"{rid} tentativa {tentativas}: {exc}", rid)
            if status == "erro":
                aviso.avisar_longo_erro({
                    "titulo": item.get("titulo") or rid,
                    "erro": str(exc)[:300],
                    "tentativas": tentativas})
        finally:
            self._vivos.discard(rid)

    def resumo(self) -> dict:
        itens = self.listar()
        por_status = {}
        for item in itens:
            por_status[item.get("status") or "?"] = \
                por_status.get(item.get("status") or "?", 0) + 1
        return {"total": len(itens), "por_status": por_status,
                "pausado": not any(
                    i.get("status") in ("pronto", "producao")
                    for i in itens),
                "proximo": next(
                    (i.get("titulo") for i in itens
                     if i.get("status") == "pronto"), "")}
