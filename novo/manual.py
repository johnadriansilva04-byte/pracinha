"""Produção sob comando: quem escreve o roteiro manda, o resto executa.

PRODUCAO_AUTO=0 tira a esteira do piloto automático. O roteiro chega
pronto em JSON — escrito por qualquer IA/agente, com o token dele.
Aqui só validamos no mesmo padrão do cérebro, mandamos pro motor
renderizar e enfileiramos pro horário da grade.

Contrato do roteiro (mesmo que roteiros.escolher devolve):
  tema     str   — assunto do episódio
  roteiro  str   — texto falado, 85-125 palavras, exatamente um
                   "Comenta a palavra X", uma pergunta, sem "sim ou não"
  busca     list  — termos pra achar fonte livre
  termos    list  — palavras-chave pra pontuar o trecho do filme
  cenas     list  — [{"visual": "acao|rosto|paisagem|detalhe", ...}]
  cta       str?  — opcional
"""
import json
import urllib.error
import urllib.request

from . import grade, legenda, trial
from .config import Config
from .fila import Fila
from .registro import Registro
from .roteiros import aprovar


def produzir_pedido(serie, quando, roteiro, cfg=None, chave=None, urgente=False,
                    trial_reel=False, trial_graduation_strategy="MANUAL"):
    """Roteiro pronto -> motor -> fila. Devolve o episódio enfileirado."""
    cfg = cfg or Config()
    registro = Registro(cfg.data_dir)
    fila = Fila(cfg, registro)
    serie = serie.strip().lower()
    nome = grade.NOME.get(serie, serie.upper())
    trial_reel, estrategia = trial.normalizar({
        "trial_reel": trial_reel,
        "trial_graduation_strategy": trial_graduation_strategy})
    vaga = {"serie": serie, "nome": nome, "quando": quando, "urgente": urgente,
            "trial_reel": trial_reel,
            "trial_graduation_strategy": estrategia}
    chave = chave or grade.chave_episodio(serie, quando)
    if chave in fila.chaves_vivas():
        raise RuntimeError(f"{chave} já existe na fila")
    roteiro = aprovar(roteiro, serie)
    corpo = json.dumps({"vaga": vaga, "chave": chave,
                        "roteiro": roteiro}).encode("utf-8")
    cabecalhos = {"Content-Type": "application/json"}
    if cfg.cortes_chave:
        cabecalhos["X-Cortes-Chave"] = cfg.cortes_chave
    req = urllib.request.Request(
        f"{cfg.cortes_url}/produzir", data=corpo, method="POST",
        headers=cabecalhos)
    try:
        with urllib.request.urlopen(req, timeout=cfg.teto_trabalho) as r:
            episodio = json.loads(r.read().decode("utf-8"))
    except (TimeoutError, urllib.error.URLError) as exc:
        # Lei 1: estourou o tempo, confere pela chave antes de dizer
        # que falhou — episódio pode ter entrado na fila ou o motor
        # seguir renderizando.
        if chave in fila.chaves_vivas():
            raise RuntimeError(f"{chave} já existe na fila")
        raise RuntimeError(
            f"timeout esperando o motor produzir {chave}: {exc}") from exc
    except urllib.error.HTTPError as exc:
        detalhe = exc.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"motor recusou {chave}: HTTP {exc.code} {detalhe}")
    if episodio.get("chave") != chave or not episodio.get("video"):
        raise RuntimeError(f"motor devolveu episódio inválido: {episodio}")
    episodio["urgente"] = urgente
    episodio.update(trial.campos(vaga))
    episodio["legenda"] = legenda.montar(
        roteiro["tema"], roteiro["roteiro"], serie, quando)
    registro.gravar("produzir", "PRONTO_MANUAL",
                    f"{chave} {episodio.get('duracao_s')}s", chave)
    if not fila.enfileirar(episodio):
        # Mesmo tema/video/chave ja vivo ou publicado: Lei 1, o
        # programado fecha como produzido sem duplicar vaga.
        raise RuntimeError(f"{chave} já existe na fila "
                           "(mesmo tema/video/chave)")
    return episodio
