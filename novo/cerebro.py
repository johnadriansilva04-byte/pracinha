"""Cérebro: acorda, olha os 7 do dia; cheio dorme, faltou preenche.

Um vídeo por vez, vaga mais próxima primeiro, rumo ao estoque total.
O bot pesquisa e manda o roteiro aprovado pro motor (CORTES_URL);
o motor produz e devolve o episódio pronto; o bot enfileira e publica.
"""
import json
import urllib.error
import urllib.request
from datetime import datetime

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

    def acordar(self, agora=None, quantidade=1):
        agora = agora or datetime.now(grade.FUSO)
        self._remapear_grade(agora)
        # Desenho do dono (25/12): automática SÓ a partir dos roteiros
        # programados pelo assistente. Acabaram, a máquina pausa —
        # não inventa tema/roteiro. Inventar é só o caminho antigo,
        # atrás de PRODUCAO_AUTO=1.
        produzidos = self.programados.tick(agora)
        if produzidos or not self.cfg.producao_auto:
            if not produzidos:
                self.registro.gravar(
                    "cerebro", "PAUSADO",
                    self.programados.ultimo_estado.get("motivo", ""))
            return produzidos
        vagas = grade.vagas(agora)
        vivas = self.fila.chaves_vivas()
        prontos = len(self.fila.prontos())
        proximos7 = vagas[:7]
        faltando = [v for v in proximos7
                    if grade.chave_episodio(v["serie"], v["quando"]) not in vivas]
        self.registro.gravar(
            "cerebro", "ACORDOU",
            f"7 do dia: {7 - len(faltando)} prontos, {len(faltando)} faltando; "
            f"estoque {prontos}/{self.cfg.estoque_total}")
        if not faltando and prontos >= self.cfg.estoque_total:
            self.registro.gravar("cerebro", "DORMINDO", "grade cheia")
            return []
        produzidos = []
        falhas = 0
        for vaga in vagas:
            if len(produzidos) >= quantidade:
                break
            # Lei 1: estourou/falhou numa vaga, registra alto e pula pra
            # próxima. Uma série sem roteiro não pode travar as outras seis.
            # Teto de falhas por volta pra não varrer 4 dias de grade à toa.
            if falhas >= 7:
                break
            chave = grade.chave_episodio(vaga["serie"], vaga["quando"])
            if chave in vivas:
                continue
            try:
                episodio = self.produzir(vaga, chave)
            except Exception as exc:
                falhas += 1
                self.registro.gravar("cerebro", "ERRO_ALTO",
                                     f"{chave}: {exc}", chave)
                self._avisar("produzir", chave, exc)
                continue
            if self.fila.enfileirar(episodio):
                produzidos.append(episodio)
                vivas.add(chave)
                self._avisar("produzido", chave, episodio)
            else:
                # Motor devolveu algo que a fila já tinha: sem aviso, a
                # vaga ficaria vazia e o dono nunca saberia o motivo.
                self.registro.gravar("cerebro", "ERRO_ALTO",
                                     f"{chave}: fila recusou o episodio", chave)
                self._avisar("fila", chave, "episódio repetido na fila")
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
