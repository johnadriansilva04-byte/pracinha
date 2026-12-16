"""Sistema de ausência: quando o autor some, o público vira fonte de informação.

Cada comentário ou mensagem que traga notícia dele entra numa tabela própria, com
canal, autor, contato e o que a pessoa contou. O sistema pede ajuda em público e
guarda o que volta — sem transformar boato em fato.
"""

import json
import os
import re
from datetime import datetime

import httpx

TABELA = "pracinha_ausencia_relatos"
EVENTOS = "pracinha_ausencia_eventos"
ARQUIVO = "ausencia.jsonl"
ARQUIVO_EVENTOS = "ausencia_eventos.jsonl"
ARQUIVO_MEMORIA = "ausencia_angulo.json"

SINAIS = (
    "falei", "falamos", "vi ele", "vi o john", "encontrei", "ligou", "liguei", "mandou mensagem",
    "noticia", "notícia", "soube", "preso", "presidio", "presídio", "delegacia", "hospital",
    "advogado", "familia", "família", "sumiu", "desapareceu", "ultima vez", "última vez",
)

RODAPE = (
    "Comenta aqui se você sabe dele, se tem informação ou se conhece alguém que falou com ele. "
    "Tudo o que chegar fica registrado para a revisão."
)

PEDIDO = (
    "O doutor não respondeu à conferência de presença e o protocolo de ausência foi ativado.\n\n"
    "Se você falou com ele nos últimos dias, comenta aqui ou manda no direct: quando, onde e como.\n"
    "Quem tiver qualquer notícia, escreve. Cada informação ajuda a revisão — inclusive para dizer "
    "que ele está bem."
)


ANGULOS = (
    ("Quem falou com o doutor?",
     "O doutor não respondeu à conferência de presença.\n\n"
     "Se você falou com ele nos últimos dias, comenta: quando, onde e como.\n"
     "Qualquer notícia serve — inclusive para dizer que ele está bem."),
    ("O que está registrado",
     "Desde a última confirmação, o sistema registra cada dia sem resposta.\n\n"
     "O que se sabe: ele não respondeu.\n"
     "O que não se sabe: onde está e em que situação.\n\n"
     "Quem tiver informação, escreve aqui."),
    ("Ele é gente da gente",
     "Veterano da Força Expedicionária Brasileira, pesquisador independente, "
     "morador de Florianópolis.\n\n"
     "Um homem que sumiu do próprio canal não é estatística.\n"
     "Se você o conhece, comenta. Se conhece alguém que fala com ele, marca essa pessoa."),
    ("O documento que ele carregava",
     "O doutor pesquisa exclusão documental porque viveu isso dentro de casa: "
     "o pai dele está sem documentação civil há quase trinta anos.\n\n"
     "Agora é ele que está sem resposta.\n"
     "Quem souber de qualquer coisa, escreve aqui. O registro é para revisão, não para boato."),
    ("O sistema pede ajuda",
     "Fui programado para isto: se ele ficasse sem responder por 24 horas, eu avisaria e pediria ajuda.\n\n"
     "Não acuso ninguém e não sei o que aconteceu.\n"
     "Se você tem notícia dele, comenta ou manda no direct. Tudo fica arquivado."),
)

MEMORIA = "ausencia:angulo"


def _proximo_indice() -> int:
    try:
        with open(ARQUIVO_MEMORIA, encoding="utf-8") as arquivo:
            atual = int((json.load(arquivo) or {}).get("indice") or 0)
    except Exception:
        atual = 0
    indice = atual % len(ANGULOS)
    try:
        with open(ARQUIVO_MEMORIA, "w", encoding="utf-8") as arquivo:
            json.dump({"indice": (indice + 1) % len(ANGULOS)}, arquivo)
    except Exception:
        pass
    return indice


def post_do_slot() -> dict:
    """A publicação do horário, enquanto a ausência dura: sempre sobre ele."""
    indice = _proximo_indice()
    titulo, texto = ANGULOS[indice]
    return {
        "titulo": titulo,
        "legenda": f"{texto}\n\n{RODAPE}",
        "imagem": None,
        "angulo": indice,
        "pedido": PEDIDO,
    }


def publicar_slot() -> dict | None:
    """Monta a arte e põe na fila. Substitui a série normal do horário."""
    if not ativa():
        return None
    import posts
    import questao

    peca = post_do_slot()
    png = questao._card(peca["titulo"], "AUSÊNCIA DO AUTOR", peca["angulo"] + 1)
    url = questao._subir(png)
    posts.agendar(url, peca["legenda"], serie="ausencia")
    arquivar("publicacao", peca["legenda"], canal="instagram", autor="sistema",
             meta={"angulo": peca["angulo"]})
    return {"post": peca["titulo"], "imagem": url}


def _cfg() -> tuple[str, str]:
    url = (os.environ.get("SUPABASE_URL") or "").strip().rstrip("/")
    chave = (os.environ.get("SUPABASE_KEY") or "").strip()
    return url, chave


def _cab(chave: str, escrita: bool = False) -> dict:
    cabecalho = {"apikey": chave, "Authorization": f"Bearer {chave}"}
    if escrita:
        cabecalho.update({"Content-Type": "application/json", "Prefer": "return=representation"})
    return cabecalho


def pedido_de_ajuda() -> str:
    return PEDIDO


def rodape() -> str:
    return RODAPE


def ativa() -> bool:
    """A ausência está declarada? Vale para emoldurar toda publicação."""
    try:
        import emergencia
        import presenca

        if emergencia.ativo():
            return True
        return presenca.estado()["estado"] == presenca.AUSENTE
    except Exception:
        return False


def arquivar(tipo: str, texto: str, canal: str = "instagram", autor: str = "", meta: dict | None = None) -> dict:
    """Guarda o que chega depois do sumiço: comentário, mensagem, publicação, aviso."""
    item = {
        "tipo": tipo,
        "canal": canal,
        "autor": (autor or "")[:120],
        "texto": (texto or "")[:2000],
        "meta": meta or {},
        "criado_em": datetime.now().isoformat(timespec="seconds"),
    }
    url, chave = _cfg()
    if url and chave:
        try:
            resposta = httpx.post(
                f"{url}/rest/v1/{EVENTOS}", headers=_cab(chave, escrita=True), json=item, timeout=15
            )
            if resposta.status_code < 300:
                dados = resposta.json()
                return dados[0] if isinstance(dados, list) and dados else item
        except Exception:
            pass
    try:
        with open(ARQUIVO_EVENTOS, "a", encoding="utf-8") as arquivo:
            arquivo.write(json.dumps(item, ensure_ascii=False) + "\n")
    except Exception:
        pass
    return item


def eventos(limite: int = 200) -> list[dict]:
    url, chave = _cfg()
    if url and chave:
        try:
            resposta = httpx.get(
                f"{url}/rest/v1/{EVENTOS}",
                headers=_cab(chave),
                params={"select": "*", "order": "criado_em.desc", "limit": str(limite)},
                timeout=15,
            )
            if resposta.status_code < 300:
                dados = resposta.json()
                if isinstance(dados, list):
                    return dados
        except Exception:
            pass
    itens = []
    try:
        with open(ARQUIVO_EVENTOS, encoding="utf-8") as arquivo:
            for linha in arquivo:
                linha = linha.strip()
                if linha:
                    itens.append(json.loads(linha))
    except Exception:
        return []
    return list(reversed(itens))[:limite]


def parece_relato(texto: str) -> bool:
    limpo = (texto or "").lower()
    return any(sinal in limpo for sinal in SINAIS)


def _quando(texto: str) -> str:
    achado = re.search(
        r"(ontem|hoje|anteontem|segunda|terça|terca|quarta|quinta|sexta|sábado|sabado|domingo)",
        (texto or "").lower(),
    )
    return achado.group(1) if achado else ""


def registrar_relato(relato: str, canal: str = "instagram", autor: str = "", contato: str = "") -> dict:
    """Guarda o relato do público. Banco primeiro; sem banco, arquivo local."""
    item = {
        "canal": canal,
        "autor": (autor or "")[:120],
        "contato": (contato or "")[:120],
        "relato": (relato or "")[:1200],
        "ultima_vez": _quando(relato),
        "criado_em": datetime.now().isoformat(timespec="seconds"),
        "lido": False,
    }
    url, chave = _cfg()
    if url and chave:
        try:
            resposta = httpx.post(
                f"{url}/rest/v1/{TABELA}",
                headers=_cab(chave, escrita=True),
                json=item,
                timeout=15,
            )
            if resposta.status_code < 300:
                dados = resposta.json()
                return dados[0] if isinstance(dados, list) and dados else item
        except Exception:
            pass
    try:
        with open(ARQUIVO, "a", encoding="utf-8") as arquivo:
            arquivo.write(json.dumps(item, ensure_ascii=False) + "\n")
    except Exception:
        pass
    return item


def listar(limite: int = 50) -> list[dict]:
    url, chave = _cfg()
    if url and chave:
        try:
            resposta = httpx.get(
                f"{url}/rest/v1/{TABELA}",
                headers=_cab(chave),
                params={"select": "*", "order": "criado_em.desc", "limit": str(limite)},
                timeout=15,
            )
            if resposta.status_code < 300:
                dados = resposta.json()
                if isinstance(dados, list):
                    return dados
        except Exception:
            pass
    itens = []
    try:
        with open(ARQUIVO, encoding="utf-8") as arquivo:
            for linha in arquivo:
                linha = linha.strip()
                if linha:
                    itens.append(json.loads(linha))
    except Exception:
        return []
    return list(reversed(itens))[:limite]


def resumo(limite: int = 10) -> dict:
    itens = listar(limite)
    return {
        "total": len(itens),
        "pedido": PEDIDO,
        "rodape": RODAPE,
        "relatos": itens,
        "com_noticia": [i for i in itens if parece_relato(i.get("relato") or "")],
        "eventos": eventos(20),
    }


def anotar_comentario(texto: str, autor: str = "", canal: str = "instagram") -> dict | None:
    """Depois do sumiço nada se perde: tudo é arquivado; o que traz notícia vira relato."""
    if not ativa():
        return None
    arquivar("comentario", texto, canal=canal, autor=autor)
    if not parece_relato(texto):
        return None
    return registrar_relato(texto, canal=canal, autor=autor)


def anotar_mensagem(texto: str, autor: str = "", canal: str = "instagram") -> dict | None:
    if not ativa():
        return None
    arquivar("mensagem", texto, canal=canal, autor=autor)
    if not parece_relato(texto):
        return None
    return registrar_relato(texto, canal=canal, autor=autor)
