"""Fila do Pracinha novo: mesmo cofre e mesmo formato de item de antes.

O item guarda id (= chave única do episódio), imagem (URL pública do
vídeo), legenda, série, quando, status, capa, canais_ok e recibos.
Lei 1: chave estável por episódio; retry confere antes de repetir.
"""
import json
import re
import threading
import time
import urllib.request
import uuid
from datetime import datetime

from . import grade

_TRAVA = threading.Lock()


class Fila:
    def __init__(self, cfg, registro):
        self.cfg = cfg
        self.registro = registro
        cfg.data_dir.mkdir(parents=True, exist_ok=True)
        self.arquivo = cfg.data_dir / "fila.json"
        self.publicados_arquivo = cfg.data_dir / "publicados.json"
        self.banidos_arquivo = cfg.data_dir / "material-banido.json"
        self.bloqueios_arquivo = cfg.data_dir / "trava-bloqueios.json"

    # --- cofre (Supabase Storage, mesmo caminho do código anterior) ---
    def _cabecalhos(self):
        return {"apikey": self.cfg.supabase_key,
                "Authorization": f"Bearer {self.cfg.supabase_key}"}

    def _com_retry(self, fazer):
        """Consegue de primeira: retry interno imediato com backoff
        curto antes de declarar ilegivel (ordem do dono 25/12).
        So depois de esgotar e erro real."""
        ultimo = None
        for espera in (0, 0.5, 1.5, 3.0):
            if espera:
                time.sleep(espera)
            try:
                return fazer()
            except Exception as exc:
                ultimo = exc
                if "400" in str(exc) or "404" in str(exc):
                    raise
        raise ultimo

    def _ler_objeto(self, objeto, arquivo, opcional=False):
        if self.cfg.cofre_ligado:
            try:
                url = (f"{self.cfg.supabase_url}/storage/v1/object/"
                       f"{self.cfg.posts_bucket}/{objeto}?t={uuid.uuid4().hex}")
                def _ler():
                    req = urllib.request.Request(url, headers=self._cabecalhos())
                    with urllib.request.urlopen(req, timeout=30) as r:
                        return json.loads(r.read().decode("utf-8"))
                dados = self._com_retry(_ler)
                if isinstance(dados, list):
                    return [i for i in dados if isinstance(i, dict)]
            except Exception as exc:
                if opcional and ("400" in str(exc) or "404" in str(exc)):
                    # Registro opcional que ainda nao existe no cofre
                    # (trava-bloqueios.json nunca gravado): vazio, nao
                    # erro. Derrubar a volta por historico ausente
                    # segurava a fila inteira (21/12/2026).
                    return []
                # Cofre ligado e leitura falhou: o arquivo local só
                # entra se for RECENTE. O _gravar_objeto grava o
                # arquivo ANTES da nuvem em toda escrita, então ele
                # nunca é mais velho que a última gravação deste bot
                # — diferente do acidente de 20/12, quando a cópia
                # local era de antes do cofre existir. Sem frescor
                # não usa: falha fechada, erro alto, volta tenta.
                try:
                    if arquivo.exists() and                             time.time() - arquivo.stat().st_mtime < 7 * 86400:
                        dados = json.loads(
                            arquivo.read_text(encoding="utf-8"))
                        itens = dados if isinstance(dados, list) else []
                        self.registro.gravar(
                            "fila", "COFRE_FORA_USA_LOCAL", str(exc))
                        return [i for i in itens
                                if isinstance(i, dict)]
                except Exception:
                    pass
                self.registro.gravar("fila", "ERRO_LEITURA_COFRE", str(exc))
                raise RuntimeError(
                    f"cofre ilegivel ({objeto}), nao uso copia local: {exc}")
        if arquivo.exists():
            try:
                dados = json.loads(arquivo.read_text(encoding="utf-8"))
                return dados if isinstance(dados, list) else []
            except Exception:
                return []
        return []

    def _gravar_objeto(self, objeto, arquivo, itens):
        corpo = json.dumps(itens, ensure_ascii=False).encode("utf-8")
        try:
            arquivo.write_bytes(corpo)
        except OSError as exc:
            self.registro.gravar("fila", "ERRO_LOCAL", str(exc))
        if not self.cfg.cofre_ligado:
            return
        url = (f"{self.cfg.supabase_url}/storage/v1/object/"
               f"{self.cfg.posts_bucket}/{objeto}")
        req = urllib.request.Request(
            url, data=corpo, method="POST",
            headers={**self._cabecalhos(), "Content-Type": "application/json",
                     "x-upsert": "true"})
        with self._com_retry(lambda: urllib.request.urlopen(req, timeout=30)) as r:
            if r.status >= 300:
                raise RuntimeError(f"cofre recusou {objeto}: HTTP {r.status}")

    def itens(self):
        itens = self._ler_objeto(self.cfg.posts_objeto, self.arquivo)
        # Publicado parcial (Pinterest Trial 403) ficava na fila e o
        # remapeamento empurrava o mesmo episodio pra vaga futura,
        # duplicando (Guerra 28/12 -> 30/12, recibos preenchidos).
        # Recibo nos canais principais = publicado: arquiva em
        # publicados (acervo intacto) e sai da fila, nunca republica.
        principais = {"instagram", "pagina", "youtube"}
        recibados = [i for i in itens if isinstance(i, dict)
                     and i.get("status") == "fila"
                     and principais <= set(i.get("canais_ok") or [])
                     and principais <= set((i.get("recibos") or {}).keys())]
        if recibados:
            publicados = self.publicados()
            ids_pub = {p.get("id") for p in publicados}
            for i in recibados:
                i["status"] = "publicado"
                i["publicado_em"] = i.get("publicado_em") or i.get("criado_em") or ""
                i["erro"] = ""
                if i.get("id") not in ids_pub:
                    publicados.append(i)
            itens = [i for i in itens if i not in recibados]
            self._gravar_objeto(self.cfg.publicados_objeto,
                                self.publicados_arquivo, publicados)
            self._gravar_objeto(self.cfg.posts_objeto, self.arquivo,
                                itens)
        # Grade predestinada: futuro da grade velha migra uma vez
        # só; vaga passada pronta NAO remapeia (publica atrasado)
        # e mesmo tema/video nao ganha segunda vaga (duplicado
        # marcado, acervo intacto) — 29/12/2026. Mudou, grava já:
        # o any(remapear_item) antigo nunca gravava e o lote por id
        # resetava na cópia duplicada, que ganhava vaga futura.
        if grade.remapear(itens, datetime.now(grade.FUSO),
                          grade.STATUS_VIVOS):
            self._gravar_objeto(self.cfg.posts_objeto, self.arquivo,
                                itens)
        return itens

    def publicados(self):
        itens = self._ler_objeto(self.cfg.publicados_objeto,
                                 self.publicados_arquivo)
        # Publicado remapeado por engano (Guerra 28/12 -> 30/12)
        # guarda a chave original: restaura id/quando dela, senao a
        # chave da vaga futura fica queimada e o episodio novo da
        # vaga nao enfileira (JA_EXISTE). Acervo intacto, so a
        # identidade volta pra data em que ele realmente saiu.
        mudou = False
        for i in itens:
            m = re.search(r"(\d{4})-(\d{2})-(\d{2})-(\d{2})(\d{2})",
                          str(i.get("chave_original") or ""))
            if not m or not i.get("recibos"):
                continue
            quando = (f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
                      f"T{m.group(4)}:{m.group(5)}:00-03:00")
            if i.get("quando") != quando:
                i["quando"] = quando
                i["id"] = i["chave_original"]
                i["chave_idempotencia"] = i["chave_original"]
                mudou = True
        if mudou:
            self._gravar_objeto(self.cfg.publicados_objeto,
                                self.publicados_arquivo, itens)
        return itens

    def _ler_dict(self, objeto, arquivo):
        if self.cfg.cofre_ligado:
            try:
                url = (f"{self.cfg.supabase_url}/storage/v1/object/"
                       f"{self.cfg.posts_bucket}/{objeto}?t={uuid.uuid4().hex}")
                def _ler():
                    req = urllib.request.Request(url, headers=self._cabecalhos())
                    with urllib.request.urlopen(req, timeout=30) as r:
                        return json.loads(r.read().decode("utf-8"))
                dados = self._com_retry(_ler)
                if isinstance(dados, dict):
                    return dados
            except Exception as exc:
                # Banido ilegivel nao vira liberado: erro alto e o
                # chamador barra (fail-closed na trava).
                raise RuntimeError(
                    f"registro {objeto} ilegivel no cofre: {exc}")
        if arquivo.exists():
            try:
                dados = json.loads(arquivo.read_text(encoding="utf-8"))
                return dados if isinstance(dados, dict) else {}
            except Exception:
                return {}
        return {}

    def banidos(self):
        """Ids banidos do cofre: sobrevivem a reset de fila/publicados."""
        dados = self._ler_dict("material-banido.json",
                               self.banidos_arquivo)
        ids = dados.get("ids") or []
        return [str(i) for i in ids if i]

    def bloqueios(self):
        return self._ler_objeto("trava-bloqueios.json",
                                self.bloqueios_arquivo, opcional=True)

    def registrar_bloqueio(self, item, motivos):
        """Historico persistente: mesmo material reconhecido depois."""
        with _TRAVA:
            bloqueios = self.bloqueios()
            chave = item.get("chave_idempotencia") or item.get("id")
            registro = {
                "chave": chave, "serie": item.get("serie"),
                "quando": item.get("quando"),
                "filme": item.get("filme") or "",
                "imagem": item.get("imagem") or "",
                "tema": item.get("tema") or "",
                "motivos": list(motivos),
                "hora": datetime.now(grade.FUSO).isoformat(timespec="seconds"),
            }
            bloqueios.append(registro)
            self._gravar_objeto("trava-bloqueios.json",
                                self.bloqueios_arquivo, bloqueios)
            vezes = sum(1 for b in bloqueios if b.get("chave") == chave)
            return registro, vezes

    def marcar_barrado(self, item, motivos):
        """Vaga segurada sem publicar torto: sai dos prontos, cerebro
        refaz a mesma vaga; historico fica em trava-bloqueios.json."""
        return self.atualizar(
            item["id"], status="barrado",
            erro="TRAVA: " + "; ".join(motivos)[:280],
            trava_motivos=list(motivos))

    def prontos(self):
        return [i for i in self.itens() if i.get("status") == "fila"]

    def chaves_vivas(self):
        vivos = self.itens() + self.publicados()
        chaves = set()
        for i in vivos:
            if i.get("status") not in ("fila", "publicando", "publicado"):
                continue
            chaves.add(i.get("chave_idempotencia") or i.get("id"))
            # Chave original de item remapeado continua queimada
            # (Lei 1): retentativa com ela nao duplica o episodio.
            if i.get("chave_original"):
                chaves.add(i["chave_original"])
            # Item de resgate/legado entra com id próprio, sem
            # chave_idempotencia. A vaga que ele cobre é serie+quando:
            # sem derivar a chave, o cérebro acha a vaga vazia, tenta
            # produzir de novo e trava a esteira inteira nela.
            if i.get("serie") and i.get("quando"):
                chaves.add(grade.chave_episodio(i["serie"], i["quando"]))
        return chaves

    def temas_usados(self):
        # Cancelado (torto/duplicado) não queima o tema da reserva:
        # o roteiro volta pra vaga refeita.
        return {i.get("tema") for i in self.itens() + self.publicados()
                if i.get("tema")
                and i.get("status") in ("fila", "publicando", "publicado")}

    def enfileirar(self, episodio):
        """Episódio pronto do motor entra na fila uma vez só (Lei 1).

        Mesma chave, mesmo tema ou mesmo vídeo de episódio vivo ou
        já publicado não entra em vaga futura nova (Comercial
        31/12+02/01, Cuba 11/01). Futura fora da vaga predestinada
        da série é erro real aqui, não remapeamento silencioso
        depois; vaga passada/na hora entra devida e publica
        atrasado/urgente já.
        """
        grade.validar_vaga_futura(episodio.get("serie"),
                                  episodio.get("quando"))
        with _TRAVA:
            itens = self.itens()
            candidato = {
                "serie": episodio.get("serie"),
                "tema": episodio.get("tema") or "",
                "imagem": episodio.get("video") or "",
                "chave_idempotencia": episodio.get("chave"),
            }
            vivos = [i for i in itens + self.publicados()
                     if i.get("status") in ("fila", "publicando",
                                            "publicado")]
            dono = grade.duplicado_de(candidato, vivos)
            if dono is not None or episodio["chave"] in self.chaves_vivas():
                self.registro.gravar(
                    "fila", "JA_EXISTE",
                    f"{episodio['chave']} duplicado de "
                    f"{(dono or {}).get('id') or episodio['chave']}",
                    episodio["chave"])
                return False
            # Barrado da mesma vaga e substituido pelo refeito; o
            # motivo fica no registro de bloqueios, nao some.
            itens = [i for i in itens
                     if not (i.get("id") == episodio["chave"]
                             and i.get("status") == "barrado")]
            item = {
                "id": episodio["chave"],
                "imagem": episodio["video"],
                "legenda": episodio["legenda"],
                "serie": episodio["serie"],
                "quando": episodio["quando"],
                "status": "fila",
                "erro": "",
                "publicado_em": "",
                "criado_em": datetime.now(grade.FUSO).isoformat(timespec="seconds"),
                "vezes_reservado": 0,
                "canais_ok": [],
                "recibos": {},
                "capa": episodio.get("capa") or "",
                "tema": episodio.get("tema") or "",
                "duracao_s": episodio.get("duracao_s"),
                "chave_idempotencia": episodio["chave"],
                # Prova do motor preservada pra trava conferir antes
                # de publicar (antes era descartada aqui).
                "filme": episodio.get("filme") or "",
                "formato": episodio.get("formato") or "",
                "licenca_filme": episodio.get("licenca_filme") or "",
                "conferencia": episodio.get("conferencia") or {},
                "origem": episodio.get("origem") or "",
                "urgente": episodio.get("urgente") is True,
            }
            itens.append(item)
            self._gravar_objeto(self.cfg.posts_objeto, self.arquivo, itens)
            self.registro.gravar("fila", "ENFILEIROU", episodio["chave"],
                                 episodio["chave"])
            return True

    def devidos(self, agora):
        saida = []
        for item in self.prontos():
            # Resto da grade velha (Memes/Leis, fora em 25/12) nao
            # publica: so a grade vigente 5+1 vale (ordem do dono
            # 26/12, duas grades convivendo). Acervo fica guardado.
            if item.get("serie") in ("memes", "leis"):
                continue
            try:
                quando = datetime.fromisoformat(item["quando"])
            except Exception:
                continue
            if grade.pode_publicar(item, agora):
                saida.append(item)
        return sorted(saida, key=lambda i: i["quando"])

    def atualizar(self, item_id, **campos):
        with _TRAVA:
            itens = self.itens()
            # Mesmo id pode existir barrado + vivo (refeito). Atualizar
            # o primeiro da lista mexia no barrado e o vivo seguia com
            # o video velho (brasil-2026-12-22-0700, 21/12/2026).
            alvo = None
            for item in itens:
                if item.get("id") == item_id and item.get("status") == "fila":
                    alvo = item
                    break
            if alvo is None:
                for item in itens:
                    if item.get("id") == item_id:
                        alvo = item
                        break
            if alvo is None:
                return None
            alvo.update(campos)
            self._gravar_objeto(self.cfg.posts_objeto,
                                self.arquivo, itens)
            return alvo

    def marcar_publicado(self, item):
        with _TRAVA:
            itens = [i for i in self.itens() if i.get("id") != item["id"]]
            publicados = self.publicados()
            if not any(p.get("id") == item["id"] for p in publicados):
                publicados.append(item)
            self._gravar_objeto(self.cfg.publicados_objeto,
                                self.publicados_arquivo, publicados)
            self._gravar_objeto(self.cfg.posts_objeto, self.arquivo, itens)
