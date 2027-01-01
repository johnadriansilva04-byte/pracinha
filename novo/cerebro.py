"""Cérebro: acorda, vaga mais próxima primeiro; cheio dorme.

Um vídeo por vez. Roteiro programado é o caminho normal; vaga
vazia sem roteiro (até 24h) é preenchida pelo automático.
O bot pesquisa e manda o roteiro aprovado pro motor (CORTES_URL);
o motor produz e devolve o episódio pronto; o bot enfileira e publica.
"""
import json
import urllib.error
import urllib.request
from datetime import datetime, timedelta

from . import aviso, grade, legenda, programados, roteiros
from .config import Config
from .fila import Fila
from .registro import Registro


class Cerebro:
    def __init__(self, cfg=None):
        self.cfg = cfg or Config()
        self.registro = Registro(self.cfg.data_dir)
        self.fila = Fila(self.cfg, self.registro)
        self.programados = programados.Programados(
            self.cfg, self.registro, fila=self.fila)

    def _remapear_grade(self, agora):
        """Grade nova (28/12/2026): fila pronta e roteiros da grade
        velha (8h/15h/18h) são recolocados na vaga predestinada da
        série (6h30/11h30/19h30), sem duplicar nem perder episódio.
        Idempotente: item já na vaga certa não mexe."""
        try:
            itens = self.fila.itens()
            if grade.remapear(itens, agora, ("fila",)):
                self.fila._gravar_objeto(
                    self.cfg.posts_objeto, self.fila.arquivo, itens)
                self.registro.gravar(
                    "grade", "REMAPEOU_FILA",
                    "fila endireitada pra grade 6h30/11h30/19h30")
            ocupados = [i.get("quando") for i in itens
                        if i.get("status") == "fila"]
            roteiros_itens = self.programados.listar()
            if grade.remapear(roteiros_itens, agora,
                              ("pronto", "erro"), ocupados):
                self.programados._gravar(roteiros_itens)
                self.registro.gravar(
                    "grade", "REMAPEOU_ROTEIROS",
                    "roteiros endireitados pra grade "
                    "6h30/11h30/19h30")
        except Exception as exc:
            # Cofre ilegível não trava a produção nem grava por cima:
            # erro alto e a próxima volta tenta de novo.
            self.registro.gravar("grade", "ERRO_REMAPEAR", str(exc))

    def _vaga_vazia_sem_roteiro(self, agora):
        """Vaga vazia mais próxima (até 24h) sem roteiro programado.

        01/01/2027: vagas de hoje vazias, fila só com futuro e o
        tick pausado na janela de 24h (próximo roteiro era amanhã)
        — motor livre e grade vazia. Vaga com roteiro pronto/
        produção/produzido é do tick (refaz a mesma vaga se o
        episódio barrar); vaga com episódio vivo já está cheia.
        Urgente pronto fura tudo: devolve None e o tick assume.
        """
        roteiros = self.programados.listar()
        if any(i.get("urgente") and i.get("status") in
               ("pronto", "producao") for i in roteiros):
            return None
        com_roteiro = {i.get("id") for i in roteiros
                       if i.get("status") in
                       ("pronto", "producao", "produzido")}
        vivas = self.fila.chaves_vivas()
        limite = agora + timedelta(hours=24)
        for vaga in grade.vagas(agora, dias=2):
            quando = datetime.fromisoformat(vaga["quando"])
            if quando > limite:
                break
            chave = grade.chave_episodio(vaga["serie"], vaga["quando"])
            if chave in com_roteiro:
                # Roteiro na vaga mais próxima pendente é do tick:
                # preencher vaga posterior antes dele inverteria a
                # prioridade de novo.
                return None
            if chave not in vivas:
                return vaga
        return None

    def _preencher_vaga(self, vaga):
        chave = grade.chave_episodio(vaga["serie"], vaga["quando"])
        try:
            episodio = self.produzir(vaga, chave)
        except Exception as exc:
            self.registro.gravar("cerebro", "ERRO_ALTO",
                                 f"{chave}: {exc}", chave)
            self._avisar("produzir", chave, exc)
            return []
        if not self.fila.enfileirar(episodio):
            # Lei 1: já existe vivo/publicado com essa identidade.
            self.registro.gravar(
                "cerebro", "ERRO_ALTO",
                f"{chave}: fila recusou o episodio", chave)
            self._avisar("fila", chave, "episódio repetido na fila")
            return []
        self._avisar("produzido", chave, episodio)
        return [episodio]

    def acordar(self, agora=None, quantidade=1):
        agora = agora or datetime.now(grade.FUSO)
        self._remapear_grade(agora)
        # Ordem do dono (01/01/2027): motor gera limpo e publica a
        # grade sem duplicar/manual. Vaga vazia mais próxima sem
        # roteiro tem prioridade absoluta sobre estoque futuro —
        # produzir amanhã com hoje vazio foi o defeito. Com roteiro
        # programado, quem produz é o tick, na mesma vaga.
        if self.cfg.producao_auto:
            alvo = self._vaga_vazia_sem_roteiro(agora)
            if alvo is not None:
                return self._preencher_vaga(alvo)
        produzidos = self.programados.tick(agora)
        if not produzidos:
            self.registro.gravar(
                "cerebro", "PAUSADO",
                self.programados.ultimo_estado.get("motivo", ""))
        return produzidos

    def _avisar(self, etapa, chave, dado):
        """Aviso de etapa nunca derruba a produção; falha vira erro alto."""
        try:
            if etapa == "produzido":
                _, erro = aviso.avisar_produzido(dado)
            else:
                _, erro = aviso.avisar_falha(etapa, chave, dado)
        except Exception as exc:
            erro = str(exc)[:300]
        if erro:
            self.registro.gravar("cerebro", "ERRO_ALTO", erro, chave)

    def produzir(self, vaga, chave):
        serie = vaga["serie"]
        roteiro = roteiros.escolher(self.cfg, serie,
                                    self.fila.temas_usados(), self.registro)
        self.registro.gravar("produzir", "ROTEIRO_OK",
                             f"{serie}: {roteiro['tema']}", chave)
        corpo = json.dumps({"vaga": vaga, "chave": chave,
                            "roteiro": roteiro}).encode("utf-8")
        cabecalhos = {"Content-Type": "application/json"}
        if self.cfg.cortes_chave:
            cabecalhos["X-Cortes-Chave"] = self.cfg.cortes_chave
        req = urllib.request.Request(
            f"{self.cfg.cortes_url}/produzir", data=corpo, method="POST",
            headers=cabecalhos)
        try:
            with urllib.request.urlopen(
                    req, timeout=self.cfg.teto_trabalho) as r:
                episodio = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detalhe = exc.read().decode("utf-8", "replace")[:300]
            raise RuntimeError(f"motor recusou {chave}: HTTP {exc.code} {detalhe}")
        if episodio.get("chave") != chave or not episodio.get("video"):
            raise RuntimeError(f"motor devolveu episódio inválido: {episodio}")
        episodio["legenda"] = legenda.montar(
            roteiro["tema"], roteiro["roteiro"], serie, vaga.get("quando", ""))
        self.registro.gravar("produzir", "PRONTO",
                             f"{chave} {episodio.get('duracao_s')}s", chave)
        return episodio
