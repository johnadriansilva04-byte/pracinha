"""Extensão do Muse: a porta única que ele chama para operar o Pracinha.

O Muse não baixa filme, não corta e não renderiza: ele manda a
requisição para cá. O pesado roda no motor, na máquina do cliente; a
fila e a publicação ficam no bot. Toda ação exige a chave do Muse, e
publicar exige aprovação explícita (`"aprovar": true`).

Contrato legível em `EXTENSAO-MUSE.md`; o manifesto vivo sai em
`GET /muse/ferramentas`.
"""
import json
import os
import threading
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path

from . import emergencia, grade, presenca, trava, trial

TETOS = {"pesquisar": 240, "baixar": 420, "cortar": 1800, "editar": 1800,
         "imagem": 300}
CAMPOS_EPISODIO = ("chave", "serie", "quando", "video", "legenda")


class MotorRecusou(Exception):
    """O motor disse 422: o pedido está errado, a IA corrige e repete.

    Sem isso o Muse só veria "HTTP 422" dentro de um 500 e repetiria o
    mesmo payload, queimando token à toa.
    """

    def __init__(self, ferramenta: str, corpo: dict):
        self.ferramenta = ferramenta
        self.corpo = corpo if isinstance(corpo, dict) else {}
        super().__init__(str(self.corpo.get("erro") or f"motor {ferramenta} recusou"))

    def resposta(self) -> dict:
        return {"ok": False, "ferramenta": self.ferramenta, **self.corpo}


class Extensao:
    def __init__(self, cfg, cerebro, publicador, estado=None, longo=None):
        self.cfg = cfg
        self.cerebro = cerebro
        self.publicador = publicador
        self.longo = longo
        self.estado_servidor = estado if estado is not None else {}
        self._trava = threading.Lock()
        self._arquivo = cfg.data_dir / "extensao-trabalhos.json"
        self._trabalhos: dict[str, dict] = {}
        self._carregar_trabalhos()

    # --- chave e manifesto ---
    def chave(self) -> str:
        return self.cfg.muse_chave

    def chaves(self) -> set:
        """Senhas do dono que abrem a API do Muse: a dedicada mais as
        que o conector pode ter salvado antes (a do motor e a do
        painel) — conector com senha velha não pode ficar de fora."""
        return {k for k in (
            self.cfg.muse_chave, self.cfg.cortes_chave,
            (os.environ.get("PAINEL_SENHA") or "").strip(),
            (os.environ.get("SENTINELA_CHAVE") or "").strip()) if k}

    def autorizado(self, pedida: str) -> bool:
        chaves = self.chaves()
        if not chaves:
            return False
        return (pedida or "").strip() in chaves

    def ferramentas(self) -> dict:
        return {
            "nome": "pracinha-muse",
            "versao": "1",
            "descricao": (
                "Extensão local do Pracinha, feita para você operar sem "
                "gastar token: você pensa, escolhe e aprova; baixar, "
                "cortar, narrar, montar e publicar rodam na máquina do "
                "cliente por requisição sua. Comece por /muse/estado "
                "para ver fila, vagas e saúde do motor antes de agir."
            ),
            "chave": "X-Muse-Chave",
            "fluxo": [
                "pesquisar", "baixar", "cortar", "editar",
                "enfileirar", "publicar",
            ],
            "regras": [
                "Roteiro programado por você vem primeiro; com PRODUCAO_AUTO ligado (padrão) a máquina só preenche vaga vazia sem roteiro até 24h, sem duplicar a sua.",
                "Trabalho longo não se segura na conversa: dispare /muse/baixar, /muse/cortar ou /muse/editar e consulte /muse/trabalho/{id} até pronto|erro — a resposta já traz o id.",
                "Não baixe o filme inteiro no chat: use /muse/baixar e /muse/cortar; clipes de 3-5s bastam para escolher a janela.",
                "Confira os clipes antes de /muse/editar; clipe errado volta requisição, não vai pra fila.",
                "Confira a conferencia do /muse/editar antes de enfileirar; a trava confere de novo e barra o que reprovar.",
                "Chave de episódio é idempotente: reenviar o mesmo episódio não duplica — pode retentar sem medo depois de timeout.",
                "Publicar só com \"aprovar\": true depois da sua conferência.",
                "Chave e contas ficam na máquina do cliente; nunca no chat.",
            ],
            "ferramentas": [
                {"nome": "estado", "metodo": "GET", "rota": "/muse/estado",
                 "entrada": {}, "saida": {"fila": "lista", "proximas_vagas": "lista",
                                          "motor": "objeto"}},
                {"nome": "pesquisar", "metodo": "POST", "rota": "/muse/pesquisar",
                 "entrada": {"roteiro": "objeto aprovado"},
                 "saida": {"candidatos": "lista"}},
                {"nome": "baixar", "metodo": "POST", "rota": "/muse/baixar",
                 "entrada": {"candidato": "item de /muse/pesquisar", "roteiro": "objeto"},
                 "saida": {"trabalho": "id para /muse/trabalho/{id}"}},
                {"nome": "cortar", "metodo": "POST", "rota": "/muse/cortar",
                 "entrada": {"identificador": "id", "roteiro": "objeto",
                             "segundos": "50", "tamanho": "4", "maximo": "16"},
                 "saida": {"trabalho": "id"}},
                {"nome": "editar", "metodo": "POST", "rota": "/muse/editar",
                 "entrada": {"identificador": "id", "roteiro": "objeto",
                             "clipes": "índices escolhidos", "serie": "texto",
                             "quando": "ISO", "chave": "id do episódio", "nome": "texto"},
                 "saida": {"trabalho": "id"}},
                {"nome": "imagem", "metodo": "POST", "rota": "/muse/imagem",
                 "entrada": {"prompt": "o que desenhar", "largura": "1080",
                             "altura": "1920", "seed": "opcional"},
                 "saida": {"trabalho": "id — imagem única gerada do zero; "
                           "o resultado traz url pública pra conferir e usar"}},
                {"nome": "trabalho", "metodo": "GET", "rota": "/muse/trabalho/{id}",
                 "entrada": {"id": "id devolvido"}, "saida": {"estado": "rodando|pronto|erro"}},
                {"nome": "enfileirar", "metodo": "POST", "rota": "/muse/enfileirar",
                 "entrada": {"episodio": "saida de /muse/editar; "
                             "Instagram nasce Reel de teste por "
                             "padrao (SS_PERFORMANCE), trial_reel=false "
                             "e o opt-out normal; Facebook/YouTube "
                             "seguem normais"},
                 "saida": {"ok": "bool", "id": "chave"}},
                {"nome": "pausar", "metodo": "POST", "rota": "/muse/pausar",
                 "entrada": {}, "saida": {"ok": "bool"}},
                {"nome": "publicar", "metodo": "POST", "rota": "/muse/publicar",
                 "entrada": {"id": "chave", "aprovar": True},
                 "saida": {"ok": "bool", "id": "chave"}},
                {"nome": "longo", "metodo": "POST", "rota": "/muse/longo",
                 "entrada": {"roteiro": "{titulo, tema?, descricao?, "
                             "cenas:[{fala, busca, termos?, visual?}]} "
                             "ou roteiros:[...] para lote",
                             "id": "chave estável opcional"},
                 "saida": {"ok": "bool", "ids": "lista de roteiros "
                           "guardados pra fila diária do YouTube"}},
                {"nome": "longo-lista", "metodo": "GET",
                 "rota": "/muse/longo",
                 "entrada": {},
                 "saida": {"roteiros": "lista com status "
                           "pronto|producao|publicado|erro"}},
                {"nome": "programados", "metodo": "POST",
                 "rota": "/muse/programados",
                 "entrada": {"roteiros": "lote [{serie, quando, roteiro, "
                             "trial_reel?, trial_graduation_strategy?}] "
                             "programados pelo assistente até um dia; "
                             "a máquina produz sozinha a partir deles e "
                             "PARA quando acabam; Instagram nasce "
                             "Reel de teste por padrao e o vigia soma "
                             "views IG+FB ate o limiar de 1000"},
                 "saida": {"ok": "bool", "ids": "lista", "resumo": "estoque"}},
                {"nome": "programados-lista", "metodo": "GET",
                 "rota": "/muse/programados",
                 "entrada": {},
                 "saida": {"roteiros": "lista", "resumo": "pausado quando "
                           "não há roteiro programado pronto"}},
                {"nome": "reprovar", "metodo": "POST", "rota": "/muse/reprovar",
                 "entrada": {"id": "chave", "motivos": "lista"},
                 "saida": {"ok": "bool"}},
                {"nome": "abordagem", "metodo": "GET",
                 "rota": "/muse/abordagem",
                 "entrada": {},
                 "saida": {"resumo": "alvos por status, último lote",
                           "lembretes": "vencidos sem resposta"}},
                {"nome": "abordagem-alvos", "metodo": "POST",
                 "rota": "/muse/abordagem/alvos",
                 "entrada": {"alvos": "lista [{usuario, nome, ramo, "
                             "seguidores, posts_30d, dias_sem_postar}] "
                             "— muito seguidor, pouca postagem"},
                 "saida": {"entraram": "lista", "resumo": "objeto"}},
                {"nome": "abordagem-lote", "metodo": "POST",
                 "rota": "/muse/abordagem/lote",
                 "entrada": {"limite": "5 a 7"},
                 "saida": {"lote": "pronto pra abordagem manual "
                           "assistida, texto sem link por alvo; "
                           "sem aprovação e sem disparo frio"}},
                {"nome": "abordagem-aprovar", "metodo": "POST",
                 "rota": "/muse/abordagem/aprovar",
                 "entrada": {"id": "lote (AAAA-MM-DD)"},
                 "saida": {"ok": "bool — libera o lote pronto; "
                           "não dispara nada"}},
                {"nome": "abordagem-envio", "metodo": "POST",
                 "rota": "/muse/abordagem/envio",
                 "entrada": {"chave": "plataforma:usuario",
                             "canal": "instagram|whatsapp",
                             "sender_id": "id no direct, se houver",
                             "origem": "manual|interacao|opt_in"},
                 "saida": {"ok": "bool — registra contato feito "
                           "pelo caminho seguro; frio automático "
                           "é recusado"}},
                {"nome": "abordagem-grupo", "metodo": "POST",
                 "rota": "/muse/abordagem/grupo",
                 "entrada": {"link": "convite do grupo de WhatsApp "
                             "dos compradores (fica no cofre da "
                             "máquina, nunca no código)"},
                 "saida": {"ok": "bool",
                           "grupo_configurado": "bool — o "
                           "pós-pagamento passa a mandar o link"}},
                {"nome": "trocar", "metodo": "POST", "rota": "/muse/trocar",
                 "entrada": {"id": "chave", "video": "url nova conferida",
                             "duracao_s": "numero", "conferencia": "objeto"},
                 "saida": {"ok": "bool", "id": "chave"}},
            ],
        }

    # --- trabalhos longos: baixar/cortar/editar não seguram a conversa ---
    def _carregar_trabalhos(self):
        try:
            if self._arquivo.exists():
                dados = json.loads(self._arquivo.read_text(encoding="utf-8"))
                if isinstance(dados, list):
                    self._trabalhos = {
                        str(t["id"]): t for t in dados if t.get("id")
                    }
        except Exception:
            self._trabalhos = {}

    def _gravar_trabalhos(self):
        with self._trava:
            recentes = sorted(
                self._trabalhos.values(),
                key=lambda t: t.get("criado_em") or "",
            )[-100:]
            try:
                self._arquivo.parent.mkdir(parents=True, exist_ok=True)
                self._arquivo.write_text(
                    json.dumps(recentes, ensure_ascii=False), encoding="utf-8"
                )
            except OSError as exc:
                print(f"[muse] ERRO_ALTO gravando trabalhos: {exc}", flush=True)

    def _atualizar_trabalho(self, trabalho_id: str, **campos):
        with self._trava:
            trabalho = self._trabalhos.get(trabalho_id) or {"id": trabalho_id}
            trabalho.update(campos)
            self._trabalhos[trabalho_id] = trabalho
        self._gravar_trabalhos()
        return trabalho

    def _motor(self, ferramenta: str, dados: dict) -> dict:
        url = f"{self.cfg.cortes_url}/{ferramenta}"
        corpo = json.dumps(dados, ensure_ascii=False).encode("utf-8")
        cabecalhos = {"Content-Type": "application/json"}
        if self.cfg.cortes_chave:
            cabecalhos["X-Cortes-Chave"] = self.cfg.cortes_chave
        req = urllib.request.Request(
            url, data=corpo, method="POST", headers=cabecalhos
        )
        try:
            with urllib.request.urlopen(
                req, timeout=TETOS.get(ferramenta, 600)
            ) as resposta:
                texto = resposta.read().decode("utf-8")
                status = resposta.status
        except urllib.error.HTTPError as exc:
            detalhe = exc.read().decode("utf-8", errors="replace")[:2000]
            if exc.code == 422:
                try:
                    recusa = json.loads(detalhe)
                except ValueError:
                    recusa = {"erro": detalhe[:500]}
                raise MotorRecusou(ferramenta, recusa) from exc
            raise RuntimeError(f"motor {ferramenta} HTTP {exc.code}: {detalhe[:500]}") from exc
        except Exception as exc:
            raise RuntimeError(f"motor {ferramenta} não respondeu: {exc}") from exc
        if status >= 300:
            raise RuntimeError(f"motor {ferramenta} HTTP {status}: {texto[:500]}")
        try:
            return json.loads(texto or "{}")
        except ValueError as exc:
            raise RuntimeError(f"motor {ferramenta} devolveu json inválido") from exc

    def _criar_trabalho(self, ferramenta: str, dados: dict) -> dict:
        trabalho_id = uuid.uuid4().hex[:12]
        trabalho = {
            "id": trabalho_id,
            "ferramenta": ferramenta,
            "estado": "rodando",
            "criado_em": datetime.now(grade.FUSO).isoformat(timespec="seconds"),
            "resultado": None,
            "erro": "",
        }
        with self._trava:
            self._trabalhos[trabalho_id] = trabalho
        self._gravar_trabalhos()

        def rodar():
            try:
                resultado = self._motor(ferramenta, dados)
                self._atualizar_trabalho(
                    trabalho_id, estado="pronto", resultado=resultado,
                    terminado_em=datetime.now(grade.FUSO).isoformat(timespec="seconds"),
                )
            except MotorRecusou as exc:
                self._atualizar_trabalho(
                    trabalho_id, estado="erro", erro=str(exc)[:500],
                    recusa=exc.resposta(),
                    terminado_em=datetime.now(grade.FUSO).isoformat(timespec="seconds"),
                )
            except Exception as exc:
                self._atualizar_trabalho(
                    trabalho_id, estado="erro", erro=str(exc)[:500],
                    terminado_em=datetime.now(grade.FUSO).isoformat(timespec="seconds"),
                )

        threading.Thread(target=rodar, daemon=True).start()
        return {"ok": True, "trabalho": trabalho_id,
                "consulta": f"/muse/trabalho/{trabalho_id}"}

    def _recuperar_trabalhos_orfaos(self):
        """Trabalho rodando alem do teto da ferramenta e orfao de
        deploy/queda: a thread morreu com o processo e o registro
        persistido ficava rodando pra sempre (editar preso desde
        03:02 em 28/12/2026). Marca erro conferivel pela chave;
        nao repete as cegas (Lei 1)."""
        agora = datetime.now(grade.FUSO)
        mudou = False
        with self._trava:
            for t in self._trabalhos.values():
                if t.get("estado") != "rodando":
                    continue
                try:
                    criado = datetime.fromisoformat(
                        str(t.get("criado_em") or ""))
                except ValueError:
                    continue
                teto = TETOS.get(t.get("ferramenta"), 600) + 300
                if (agora - criado).total_seconds() <= teto:
                    continue
                t.update(estado="erro",
                         erro="trabalho orfao: processo caiu no meio "
                              "(deploy/queda); confira pela chave "
                              "antes de repetir",
                         terminado_em=agora.isoformat(timespec="seconds"))
                mudou = True
        if mudou:
            self._gravar_trabalhos()

    def trabalho(self, trabalho_id: str) -> tuple[int, dict]:
        with self._trava:
            trabalho = self._trabalhos.get(trabalho_id)
        if not trabalho:
            return 404, {"ok": False, "erro": "trabalho não existe"}
        return 200, {"ok": True, **trabalho}

    # --- fila e publicação ---
    def _item(self, item_id: str) -> dict | None:
        for item in self.cerebro.fila.prontos():
            if item.get("id") == item_id:
                return item
        return None

    def enfileirar(self, dados: dict) -> tuple[int, dict]:
        episodio = dados.get("episodio") or dados
        faltando = [c for c in CAMPOS_EPISODIO if not episodio.get(c)]
        if faltando:
            return 422, {"ok": False, "erro": "campos faltando",
                         "campos": faltando}
        try:
            marca_trial = trial.campos(episodio)
        except ValueError as exc:
            return 422, {"ok": False, "erro": str(exc)}
        episodio = {**episodio, **marca_trial}
        item = {
            **marca_trial,
            "id": episodio["chave"],
            "chave_idempotencia": episodio["chave"],
            "imagem": episodio["video"],
            "legenda": episodio["legenda"],
            "serie": episodio["serie"],
            "quando": episodio["quando"],
            "tema": episodio.get("tema") or "",
            "filme": episodio.get("filme") or "",
            "formato": episodio.get("formato") or "",
            "conferencia": episodio.get("conferencia") or {},
        }
        try:
            grade.validar_vaga_futura(episodio.get("serie"),
                                      episodio.get("quando"))
        except ValueError as exc:
            return 422, {"ok": False, "erro": str(exc)}
        try:
            motivos = trava.conferir(
                item, self.cerebro.fila.publicados(), self.cerebro.fila.banidos()
            )
        except Exception as exc:
            motivos = [f"trava não conseguiu conferir: {exc}"]
        if motivos:
            return 422, {"ok": False, "erro": "trava barrou", "motivos": motivos}
        try:
            entrou = self.cerebro.fila.enfileirar(episodio)
        except ValueError as exc:
            return 422, {"ok": False, "erro": str(exc)}
        return 200, {
            "ok": True, "id": episodio["chave"], "entrou": entrou,
            "ja_existe": not entrou,
        }

    def pausar(self, dados: dict) -> tuple[int, dict]:
        """Pausa render longo entre cenas pra grade de hoje entrar."""
        resultado = self.cerebro.programados.pausar_motor()
        return (200 if resultado.get("ok") else 502), resultado

    def publicar(self, dados: dict) -> tuple[int, dict]:
        if dados.get("aprovar") is not True:
            return 422, {"ok": False,
                         "erro": "publicar exige aprovação explícita do Muse (aprovar: true)"}
        item_id = str(dados.get("id") or dados.get("chave") or "")
        item = self._item(item_id)
        if not item:
            return 404, {"ok": False, "erro": "item não está na fila pronta"}
        publicado = self.publicador.publicar_item(
            item, urgente_autorizado=dados.get("urgente") is True)
        return 200, {
            "ok": publicado, "id": item_id,
            "canais": item.get("canais_ok") or [],
            "erro": "" if publicado else item.get("erro") or "",
        }

    def trocar(self, dados: dict) -> tuple[int, dict]:
        """Substitui o video de um item da fila na mesma chave.

        Redublagem/refacao conferida entra sem duplicar vaga e sem
        mexer em legenda, capa, serie ou quando. A escrita e da
        maquina (trava da fila), nao um POST externo no cofre que
        os loops daqui sobrescrevem com leitura velha.
        """
        item_id = str(dados.get("id") or dados.get("chave") or "")
        item = self._item(item_id)
        if not item:
            return 404, {"ok": False, "erro": "item não está na fila pronta"}
        video = str(dados.get("video") or dados.get("imagem") or "")
        if not video.startswith("https://"):
            return 422, {"ok": False, "erro": "video precisa ser URL https"}
        if item.get("imagem") == video:
            return 200, {"ok": True, "id": item_id, "ja_trocado": True}
        # Trocar o vídeo exige conferência NOVA e limpa (28/12):
        # antes a conferência velha ficava e lavava vídeo torto com
        # prova de outro arquivo. Sem prova de chiado/capa/marca do
        # vídeo novo, não troca.
        conferencia = dados.get("conferencia")
        if not isinstance(conferencia, dict) or not conferencia:
            return 422, {"ok": False, "erro": "trocar exige "
                         "conferencia nova do video (chiado/capa/marca)"}
        candidato = {**item, "imagem": video,
                     "conferencia": conferencia,
                     "formato": dados.get("formato")
                     or item.get("formato") or ""}
        try:
            motivos = trava.conferir(
                candidato, self.cerebro.fila.publicados(),
                self.cerebro.fila.banidos())
        except Exception as exc:
            motivos = [f"trava não conseguiu conferir: {exc}"]
        if motivos:
            return 422, {"ok": False, "erro": "trava barrou",
                         "motivos": motivos}
        campos = {"imagem": video, "erro": "",
                  "conferencia": conferencia}
        if dados.get("duracao_s"):
            campos["duracao_s"] = dados["duracao_s"]
        if dados.get("formato"):
            campos["formato"] = dados["formato"]
        if dados.get("origem"):
            campos["origem"] = dados["origem"]
        atualizado = self.cerebro.fila.atualizar(item_id, **campos)
        if not atualizado:
            return 404, {"ok": False, "erro": "item sumiu da fila"}
        return 200, {"ok": True, "id": item_id,
                     "imagem": atualizado.get("imagem")}

    def reprovar(self, dados: dict) -> tuple[int, dict]:
        item_id = str(dados.get("id") or dados.get("chave") or "")
        item = self._item(item_id)
        if not item:
            return 404, {"ok": False, "erro": "item não está na fila pronta"}
        motivos = [str(m) for m in (dados.get("motivos") or []) if str(m).strip()]
        if not motivos:
            motivos = ["reprovado pelo Muse"]
        _, vezes = self.cerebro.fila.registrar_bloqueio(item, motivos)
        self.cerebro.fila.marcar_barrado(item, motivos)
        return 200, {"ok": True, "id": item_id, "vezes": vezes,
                     "motivos": motivos}

    # --- estado ---
    def _saude_motor(self) -> dict:
        try:
            req = urllib.request.Request(
                f"{self.cfg.cortes_url}/saude",
                headers={"X-Cortes-Chave": self.cfg.cortes_chave}
                if self.cfg.cortes_chave else {},
            )
            with urllib.request.urlopen(req, timeout=8) as resposta:
                return json.loads(resposta.read().decode("utf-8") or "{}")
        except Exception as exc:
            return {"ok": False, "erro": str(exc)[:200]}

    def estado(self) -> dict:
        self._recuperar_trabalhos_orfaos()
        fila = self.cerebro.fila.prontos()
        auto = bool(self.cfg.producao_auto)
        return {
            "ok": True,
            "fila": fila,
            "publicados": self.cerebro.fila.publicados()[-20:],
            "proximas_vagas": grade.vagas(datetime.now(grade.FUSO))[:7],
            "motor": self._saude_motor(),
            "comandantes": {
                "producao_auto": auto,
                # Auto ligado é o desenho (01/01/2027), não briga:
                # roteiro programado primeiro, automático só vaga
                # vazia sem roteiro. Desligado explícito é que
                # deixa vaga sem roteiro vazia — isso sim avisa.
                "aviso": "" if auto else (
                    "PRODUCAO_AUTO desligado: vaga vazia sem roteiro "
                    "programado fica vazia (programado segue produzindo)"),
            },
            "trabalhos": sorted(
                self._trabalhos.values(),
                key=lambda t: t.get("criado_em") or "",
            )[-10:],
            "trial": self.estado_servidor.get("trial") or {},
            "ultimo_erro": self.estado_servidor.get("ultimo_erro") or "",
            "ultima_volta": self.estado_servidor.get("ultima_volta") or "",
        }

    # --- roteador ---
    def responder(self, metodo: str, caminho: str, corpo: dict,
                  chave: str = "") -> tuple[int, dict]:
        try:
            return self._despachar(metodo, caminho, corpo, chave)
        except MotorRecusou as exc:
            print(f"[muse] PEDIDO_RECUSADO {metodo} {caminho}: {exc}", flush=True)
            return 422, exc.resposta()
        except Exception as exc:
            print(f"[muse] ERRO_ALTO {metodo} {caminho}: {exc}", flush=True)
            return 500, {"ok": False, "erro": str(exc)[:500]}

    def _despachar(self, metodo: str, caminho: str, corpo: dict,
                   chave: str = "") -> tuple[int, dict]:
        metodo = (metodo or "GET").upper()
        caminho = (caminho or "/").rstrip("/") or "/"
        if caminho == "/muse/ferramentas" and metodo == "GET":
            return 200, self.ferramentas()
        if caminho == "/muse" and metodo == "GET":
            return 200, self.ferramentas()
        if not self.chaves():
            return 503, {"ok": False,
                         "erro": "MUSE_CHAVE ausente na máquina do cliente"}
        if not self.autorizado(chave):
            try:
                import hashlib
                digital = (hashlib.sha256(chave.encode()).hexdigest()[:8]
                           if chave else "vazia")
                self.cerebro.registro.gravar(
                    "muse", "ACESSO_NEGADO",
                    f"{metodo} {caminho} len={len(chave or '')} "
                    f"sha={digital}", "")
            except Exception:
                pass
            return 403, {"ok": False, "erro": "chave do Muse não confere"}

        if caminho == "/muse/estado" and metodo == "GET":
            return 200, self.estado()
        if caminho == "/muse/longo" and metodo == "GET":
            if self.longo is None:
                return 503, {"ok": False, "erro": "formato longo desligado"}
            faltantes = (self.cerebro.programados
                         .curtos_hoje_faltantes())
            return 200, {"ok": True,
                         "roteiros": self.longo.listar(),
                         "resumo": self.longo.resumo(),
                         "tres_curtos_hoje_prontos": not faltantes,
                         "curtos_hoje_faltantes": faltantes}
        if caminho == "/muse/programados" and metodo == "GET":
            prog = self.cerebro.programados
            return 200, {"ok": True, "roteiros": prog.listar(),
                         "resumo": prog.resumo()}
        if caminho == "/muse/sentinela" and metodo == "GET":
            return 200, {"ok": True,
                         "presenca": presenca.estado(),
                         "emergencia": emergencia.estado()}
        if caminho == "/muse/abordagem" and metodo == "GET":
            from . import abordagem
            return 200, {"ok": True, "resumo": abordagem.resumo(),
                         "lembretes": abordagem.lembretes_vencidos()}
        if caminho == "/muse/achadinhos" and metodo == "GET":
            from . import achadinhos
            return 200, {"ok": True, "fila": achadinhos.listar_fila(),
                         "pendentes": achadinhos.pendentes()}
        if caminho.startswith("/muse/trabalho/") and metodo == "GET":
            return self.trabalho(caminho.rsplit("/", 1)[-1])
        if metodo != "POST":
            return 405, {"ok": False, "erro": "método não permitido"}

        if caminho == "/muse/pesquisar":
            try:
                return 200, {"ok": True, "resultado": self._motor(
                    "pesquisar", {"roteiro": corpo.get("roteiro") or corpo})}
            except MotorRecusou:
                raise
            except Exception as exc:
                return 502, {"ok": False, "erro": str(exc)[:500]}
        if caminho == "/muse/baixar":
            dados = {
                "candidato": corpo.get("candidato") or {},
                "roteiro": corpo.get("roteiro") or {},
            }
            if not dados["candidato"].get("identificador") and not dados["candidato"].get("identifier"):
                return 422, {"ok": False, "erro": "candidato sem identificador"}
            return 202, self._criar_trabalho("baixar", dados)
        if caminho == "/muse/cortar":
            dados = {
                "identificador": str(corpo.get("identificador") or ""),
                "roteiro": corpo.get("roteiro") or {},
                "segundos": int(corpo.get("segundos") or 50),
                "tamanho": float(corpo.get("tamanho") or 4.0),
                "maximo": int(corpo.get("maximo") or 16),
            }
            if not dados["identificador"]:
                return 422, {"ok": False, "erro": "identificador vazio"}
            return 202, self._criar_trabalho("cortar", dados)
        if caminho == "/muse/editar":
            dados = {
                "identificador": str(corpo.get("identificador") or ""),
                "roteiro": corpo.get("roteiro") or {},
                "clipes": corpo.get("clipes") or [],
                "serie": str(corpo.get("serie") or ""),
                "quando": str(corpo.get("quando") or ""),
                "chave": str(corpo.get("chave") or ""),
                "nome": str(corpo.get("nome") or ""),
            }
            if not dados["identificador"]:
                return 422, {"ok": False, "erro": "identificador vazio"}
            return 202, self._criar_trabalho("editar", dados)
        if caminho == "/muse/imagem":
            prompt = str(corpo.get("prompt") or corpo.get("texto") or "")
            if not prompt.strip():
                return 422, {"ok": False, "erro": "prompt vazio"}
            dados = {"prompt": prompt,
                     "largura": int(corpo.get("largura") or 1080),
                     "altura": int(corpo.get("altura") or 1920)}
            if corpo.get("seed") is not None:
                dados["seed"] = int(corpo["seed"])
            return 202, self._criar_trabalho("imagem", dados)
        if caminho == "/muse/longo":
            if self.longo is None:
                return 503, {"ok": False, "erro": "formato longo desligado"}
            lote = corpo.get("roteiros")
            if isinstance(lote, list) and lote:
                entradas = [(r, str(r.get("id") or ""))
                            for r in lote if isinstance(r, dict)]
            else:
                roteiro = corpo.get("roteiro") or corpo
                entradas = [(roteiro, str(corpo.get("id") or ""))]
            if not entradas:
                return 422, {"ok": False,
                             "erro": "mande roteiro ou roteiros"}
            ids, erros_roteiro = [], []
            for roteiro, rid in entradas:
                try:
                    item, novo = self.longo.adicionar(roteiro, rid)
                    ids.append({"id": item["id"], "novo": novo,
                                "titulo": item.get("titulo")})
                except Exception as exc:
                    erros_roteiro.append(str(exc)[:200])
            if not ids:
                return 422, {"ok": False, "erros": erros_roteiro}
            return 200, {"ok": True, "ids": ids,
                         "erros": erros_roteiro}
        if caminho == "/muse/longo/disparar":
            if self.longo is None:
                return 503, {"ok": False, "erro": "formato longo desligado"}
            return 200, self.longo.disparar_agora(
                str(corpo.get("id") or ""),
                tres_curtos_hoje_prontos=(
                    self.cerebro.programados
                    .tres_curtos_hoje_prontos()))
        if caminho == "/muse/urgente":
            try:
                item,novo=self.cerebro.programados.adicionar_urgente(corpo.get("chave") or corpo.get("id") or "", corpo.get("serie") or "guerra", corpo.get("roteiro") or {})
            except Exception as exc:
                return 422,{"ok":False,"erro":str(exc)[:300]}
            return 200,{"ok":True,"id":item["id"],"novo":novo,"urgente":True}
        if caminho == "/muse/programados/remover":
            prog = self.cerebro.programados
            rid = str(corpo.get("id") or corpo.get("chave") or "")
            if not rid:
                return 422, {"ok": False, "erro": "remover precisa de id"}
            removido = prog.remover(rid)
            return (200 if removido else 404), {
                "ok": removido, "id": rid, "resumo": prog.resumo()}
        if caminho == "/muse/programados":
            prog = self.cerebro.programados
            lote = corpo.get("roteiros")
            entradas = lote if isinstance(lote, list) and lote else [corpo]
            ids, erros_prog = [], []
            for entrada in entradas:
                if not isinstance(entrada, dict):
                    erros_prog.append("entrada não é objeto")
                    continue
                try:
                    marca_trial = trial.campos(
                        {**(entrada.get("roteiro") or {}), **entrada})
                    item, novo = prog.adicionar(
                        entrada.get("serie") or "",
                        entrada.get("quando") or "",
                        entrada.get("roteiro") or {},
                        trial_reel=marca_trial["trial_reel"],
                        trial_graduation_strategy=marca_trial[
                            "trial_graduation_strategy"])
                    ids.append({"id": item["id"], "novo": novo,
                                "quando": item.get("quando"),
                                "trial_reel": trial.campos(
                                    item)["trial_reel"],
                                "trial_graduation_strategy": item.get(
                                    "trial_graduation_strategy")})
                except Exception as exc:
                    erros_prog.append(str(exc)[:200])
            if not ids:
                return 422, {"ok": False, "erros": erros_prog}
            return 200, {"ok": True, "ids": ids, "erros": erros_prog,
                         "resumo": prog.resumo()}
        if caminho == "/muse/achadinho":
            from . import achadinhos
            return 202, {"ok": True, **achadinhos.agendar(corpo)}
        if caminho == "/muse/emergencia":
            acao = str(corpo.get("acao") or "").strip().lower()
            motivo = str(corpo.get("motivo") or "")
            if acao == "ligar":
                return 200, {"ok": True,
                             "estado": emergencia.ligar(motivo, "muse")}
            if acao == "desligar":
                return 200, {"ok": True,
                             "estado": emergencia.desligar()}
            if acao == "retomar":
                return 200, {"ok": True,
                             "estado": presenca.retomar()}
            if acao == "encerrar":
                return 200, {"ok": True,
                             "estado": presenca.encerrar(motivo)}
            if acao == "verificar":
                return 200, {"ok": True,
                             "estado": presenca.verificar()}
            if acao == "configurar":
                return 200, {"ok": True,
                             "config": presenca.configurar(
                                 **{k: v for k, v in corpo.items()
                                    if k != "acao"})}
            return 422, {"ok": False,
                         "erro": "acao: ligar|desligar|retomar|"
                                 "encerrar|verificar|configurar"}
        if caminho.startswith("/muse/abordagem/"):
            from . import abordagem
            acao = caminho.rsplit("/", 1)[-1]
            if acao == "alvos":
                alvos = corpo.get("alvos")
                if not isinstance(alvos, list) or not alvos:
                    return 422, {"ok": False,
                                 "erro": "mande alvos: lista de perfis"}
                return 200, {"ok": True,
                             **abordagem.adicionar_alvos(alvos)}
            if acao == "lote":
                return 200, {"ok": True, "lote": abordagem.lote_do_dia(
                    corpo.get("limite") or 7)}
            if acao == "aprovar":
                resultado = abordagem.aprovar_lote(
                    str(corpo.get("id") or ""))
                return (200 if resultado.get("ok") else 404), resultado
            if acao == "grupo":
                resultado = abordagem.definir_link_grupo(
                    str(corpo.get("link") or ""))
                return (200 if resultado.get("ok") else 422), resultado
            if acao == "envio":
                resultado = abordagem.registrar_envio(
                    str(corpo.get("chave") or ""),
                    str(corpo.get("canal") or ""),
                    str(corpo.get("sender_id") or ""),
                    origem=str(corpo.get("origem") or "manual"))
                return (200 if resultado.get("ok") else 422), resultado
            return 404, {"ok": False, "erro": "ação de abordagem "
                         "não existe: alvos|lote|aprovar|envio|grupo"}
        if caminho == "/muse/enfileirar":
            return self.enfileirar(corpo)
        if caminho == "/muse/pausar":
            return self.pausar(corpo)
        if caminho == "/muse/publicar":
            return self.publicar(corpo)
        if caminho == "/muse/reprovar":
            return self.reprovar(corpo)
        if caminho == "/muse/trocar":
            return self.trocar(corpo)
        return 404, {"ok": False, "erro": "rota do Muse não existe"}
