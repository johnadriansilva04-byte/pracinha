"""Trava antes de publicar: torto não vai ao ar.

Todo episódio passa aqui no publicador, venha do motor, de resgate
ou da caixa do dono. Barra com motivo concreto quando:
- a descrição (legenda) não é a do episódio (tema fora da legenda,
  como o Cinema de 19/12 que saiu com numeração/descrição velha);
- o material é banido (registro `material-banido.json` no cofre,
  que sobrevive a reset/limpeza de fila) ou repetido (mesmo vídeo,
  mesmo filme+tema ou mesma legenda de episódio já publicado);
- a conferência do motor reprovou filme do tema, cartão/texto ou
  abertura (primeiro quadro sólido/cartão, remedido no vídeo final).

Sequência de 3 minutos reusa o mesmo filme em partes: filme igual
com tema diferente (parte 1, parte 2...) não é repetição.
Item antigo sem conferência (enfileirado antes da trava, quando a
fila descartava filme/conferência do motor) passa pelas conferências
de descrição/banido/repetido; item novo do motor sem conferência
barra — sem prova, não publica.
"""
import hashlib
import re
import unicodedata

# Itens que a conferência do motor tem que PROVAR (28/12, chiado/
# capa/marca): ausência reprova igual a item falso — conferência
# velha sem sem_chiado/sem_marca_fonte não publica mais.
ITENS_OBRIGATORIOS = ("filme_do_tema", "sem_cartao_texto",
                      "abertura_filme_movimento",
                      "trechos_melhores_aprovados",
                      "audio_estereo_48k", "filme_movimento_real",
                      "audio_lufs_-14_aprox", "sem_chiado",
                      "sem_marca_fonte", "sem_congelamento",
                      "capa_do_video", "vinheta_mundo",
                      "subtitulo_vinheta_narrado", "brasao_pracinha",
                      "transicao_suave", "vinheta_fecho",
                      "fecho_mesmo_mundo")
# Comercial/achadinho não tem filme do tema nem trechos: foto do
# produto deslizando, com a mesma prova de áudio/chiado/marca/capa.
ITENS_COMERCIAL = ("audio_estereo_48k", "filme_movimento_real",
                   "audio_lufs_-14_aprox", "sem_chiado",
                   "sem_marca_fonte", "sem_congelamento",
                   "capa_do_video", "vinheta_mundo",
                   "subtitulo_vinheta_narrado", "brasao_pracinha",
                   "transicao_suave", "vinheta_fecho",
                   "fecho_mesmo_mundo")
ITENS_POR_FORMATO = {"comercial": ITENS_COMERCIAL}


def _norm(texto):
    texto = unicodedata.normalize("NFKD", str(texto or ""))
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", texto.lower()).strip("-")


def _hash(texto):
    return hashlib.sha256(str(texto or "").strip().encode()).hexdigest()


_PARADAS = {"de", "do", "da", "dos", "das", "em", "no", "na", "e",
            "o", "a", "os", "as", "um", "uma", "para", "pra", "com",
            "r", "parte"}


def _tema_na_legenda(tema, legenda):
    """Tema casa por palavras significativas, nao literal.

    Legenda valida do dono reescreve o tema ("Ebook Metodo Pracinha
    - R$ 49,99 - Dr. John A." vira texto corrido com as mesmas
    palavras fora de ordem); exigir a frase literal barrava episodio
    limpo (comercial 21/12/2026 15h). Descricao trocada de verdade
    (Cinema 19/12) nao compartilha as palavras do tema.
    """
    if _norm(tema) in _norm(legenda):
        return True
    palavras = [w for w in _norm(tema).split("-")
                if (len(w) >= 3 or w.isdigit()) and w not in _PARADAS]
    if not palavras:
        return True
    na_legenda = set(_norm(legenda).split("-"))
    achadas = sum(1 for w in palavras if w in na_legenda)
    return achadas / len(palavras) >= 0.6


def material_id(item):
    return (item.get("filme") or item.get("material_id")
            or item.get("identificador") or "")


def conferir(item, publicados=(), banidos=()):
    """Devolve lista de motivos concretos; vazia = pode publicar."""
    motivos = []
    legenda = (item.get("legenda") or "").strip()
    if item.get("serie") == "kids":
        motivos.append("Kids cancelado da grade")
    if legenda and "palavra MUNDO" not in legenda:
        motivos.append("legenda fora da pauta unica: falta comentar MUNDO")
    tema = (item.get("tema") or "").strip()
    if not legenda:
        motivos.append("descricao vazia: legenda do episodio ausente")
    elif tema and not _tema_na_legenda(tema, legenda):
        motivos.append(
            f"descricao trocada: tema '{tema}' nao esta na legenda "
            f"(comeca com '{legenda.splitlines()[0][:80]}')")

    filme = material_id(item)
    url = item.get("imagem") or item.get("video") or ""
    arquivo = url.rsplit("/", 1)[-1]
    for banido in banidos or ():
        b = _norm(banido)
        if b and (b == _norm(filme) or b in _norm(arquivo)
                  or (filme and b in _norm(filme))):
            motivos.append(
                f"material banido: '{banido}' esta no registro "
                "material-banido.json (sobrevive a reset)")
            break

    chave = item.get("chave_idempotencia") or item.get("id")
    for pub in publicados or ():
        if (pub.get("chave_idempotencia") or pub.get("id")) == chave:
            continue
        pub_url = pub.get("imagem") or pub.get("video") or ""
        if url and pub_url == url:
            motivos.append(
                f"material repetido: mesmo video ja publicado em "
                f"{pub.get('serie')} {pub.get('quando')}")
            break
        if filme and material_id(pub) == filme and tema \
                and _norm(pub.get("tema")) == _norm(tema):
            motivos.append(
                f"material repetido: filme '{filme}' com o mesmo tema "
                f"ja publicado em {pub.get('serie')} {pub.get('quando')}")
            break
        if legenda and _hash(legenda) == _hash(pub.get("legenda")):
            motivos.append(
                f"descricao repetida: mesma legenda ja publicada em "
                f"{pub.get('serie')} {pub.get('quando')}")
            break

    conferencia = item.get("conferencia")
    if isinstance(conferencia, dict) and conferencia:
        itens = conferencia.get("itens") or conferencia
        formato = (item.get("formato") or conferencia.get("formato")
                   or "")
        obrigatorios = ITENS_POR_FORMATO.get(formato,
                                            ITENS_OBRIGATORIOS)
        for nome in obrigatorios:
            if nome not in itens:
                motivos.append(
                    f"conferencia sem item obrigatorio: {nome} "
                    "(ausencia reprova: conferencia velha sem prova "
                    "de chiado/capa/marca nao publica)")
            elif not itens[nome]:
                motivos.append(
                    f"conferencia do motor reprovou: {nome} "
                    f"(fracao_cartao={conferencia.get('fracao_cartao')}, "
                    f"abertura={conferencia.get('abertura')}, "
                    f"chiado={conferencia.get('chiado')})")
    elif not (item.get("serie") == "emergencia"
              and item.get("origem") == "sentinela"):
        # Sem conferência nenhuma também é ausência (28/12): item
        # antigo/resgate sem prova não publica. Única exceção: vídeo
        # de emergência gravado pelo dono (sentinela), que não passa
        # pelo motor por desenho.
        motivos.append(
            "sem conferencia do motor: episodio sem prova de "
            "filme do tema/abertura/chiado/capa/marca nao publica")
    return motivos
