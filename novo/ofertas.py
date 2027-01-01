"""Uma oferta por série: a palavra promete, o direct entrega, o link fecha.

O vídeo promete uma palavra; quem comenta recebe o material da série no
direct. Sem esta tabela o material acabava em conteúdo e num convite de
adoção genérico colado em tudo — o comentário recebia o que prometeu,
mas nada acontecia depois. Aqui cada série tem o produto que combina
com ela, o link real e o passo a passo do que acontece depois.

Quem manda é esta tabela. Roteiro, direct e comentário do YouTube leem
daqui, então não existe produto, preço ou link inventado em outro lugar.
"""
import os

PADRAO_EBOOK = "https://pracinha.online/metodo"
PADRAO_CODIGO = "https://pracinha.online/codigo"
PADRAO_LINKS = "https://pracinha.online/links"
PADRAO_VITRINE = "https://collshp.com/pracinhafeb?view=storefront"
# Loja do dono no TikTok Shop: a vitrine mora no perfil dele.
PADRAO_TIKTOK_SHOP = "https://www.tiktok.com/@j_adrianprimeiro"

# A palavra do CTA de cada episódio cai no funil da série dela. Palavra
# fora daqui não é aprovada no roteiro: prometer palavra que o funil não
# conhece é entregar nada.
CTA_PALAVRA = {
    # personagens
    "PERSONAGENS": "PERSONAGENS", "CEU": "PERSONAGENS", "CODIGO": "ADOTA", "FILA": "ADOTA", "METODO": "METODO", "RADIO": "PERSONAGENS",
    "RISO": "PERSONAGENS", "TEMPO": "PERSONAGENS", "VOO": "PERSONAGENS",
    # guerra
    "GUERRA": "GUERRA", "ATAQUE": "GUERRA", "EMBARQUE": "GUERRA", "MAR": "GUERRA",
    "MONTESE": "GUERRA", "PRAIA": "GUERRA", "TRINCHEIRA": "GUERRA",
    # comercial: o vídeo é do produto
    "ADOTA": "ADOTA", "GRADE": "ADOTA",
    # ciencia (experimentos)
    "EXPERIMENTO": "CIENCIA", "CIENCIA": "CIENCIA", "LABORATORIO": "CIENCIA",
    # voz das maquinas (id interno maquinas) e brasil. VOZ é a
    # palavra do conceito novo; MAQUINAS segue reconhecida porque é
    # a palavra fixa já prometida nos vídeos publicados.
    "VOZ": "MAQUINAS", "MAQUINA": "MAQUINAS", "MAQUINAS": "MAQUINAS",
    "CIDADE": "BRASIL", "ESTRADA": "BRASIL", "PLANALTO": "BRASIL",
    "RIO": "BRASIL", "BRASIL": "BRASIL",
    # achadinho da loja do dono no TikTok Shop
    "LOJA": "LOJA",
    # pauta única do canal: toda série fecha em MUNDO. KIDS fica
    # só como legado de comentário antigo/app separado, fora da grade.
    "MUNDO": "MUNDO",
    "KIDS": "KIDS", "NOSTALGIA": "KIDS",
    # metamorfose: a série-documentário do Datacenter Pracinha
    "METAMORFOSE": "METAMORFOSE", "PROVA": "METAMORFOSE",
    # memes e leis (fora da fila, ainda na reserva)
    "DISCO": "MEME", "MEME": "MEME", "SALA": "MEME",
    "ERRO": "LEI", "FILA": "LEI", "LEI": "LEI",
}

# Funil -> série dona dele. Serve pra barrar roteiro que promete a
# palavra de outra série.
FUNIL_SERIE = {
    "PERSONAGENS": "personagens", "GUERRA": "guerra", "CIENCIA": "ciencia",
    "MAQUINAS": "maquinas", "BRASIL": "brasil", "METODO": "comercial",
    "ADOTA": "comercial", "MEME": "memes", "LEI": "leis",
    # LOJA é o achadinho da loja; mora no garimpo, como a vitrine
    "LOJA": "brasil",
    "METAMORFOSE": "metamorfose", "MUNDO": "mundo",
}

OFERTAS = {
    "ebook": {
        "nome": "Método Pracinha",
        "tipo": "checkout",
        "preco": "R$ 49,99",
        "chamada": (
            "O resto tá no ebook Método Pracinha, R$ 49,99, pagamento "
            "único: {link} — o manual cai na tua mão depois do pagamento "
            "aprovado."),
        "passos": ("comenta a palavra", "direct entrega o material da série",
                   "link da página do método", "checkout no Mercado Pago",
                   "pagamento aprovado libera o manual"),
    },
    "curso": {
        "nome": "Curso grátis dos hackers do bem",
        "tipo": "lead",
        "preco": "grátis",
        "chamada": (
            "Se tu quer aprender fazendo, o curso grátis dos hackers do "
            "bem abre a porta: {link}"),
        "sem_link": (
            "Se tu quer aprender fazendo, o curso grátis dos hackers do "
            "bem abre a porta: responde AQUI que eu mando o link no direct."),
        "passos": ("comenta a palavra", "direct entrega o experimento da série",
                   "link do curso grátis", "cadastro na plataforma",
                   "primeira aula liberada"),
    },
    "vitrine": {
        "nome": "Vitrine de achadinhos",
        "tipo": "afiliado",
        "preco": "",
        "chamada": (
            "Eu garimpo a loja inteira e só ponho na lista o que eu "
            "compraria: {link}"),
        "passos": ("comenta a palavra", "direct entrega o link da vitrine",
                   "compra no site do parceiro", "comissão cai no painel"),
    },
    "tiktokshop": {
        "nome": "Loja do Pracinha no TikTok Shop",
        "tipo": "afiliado",
        "preco": "",
        "chamada": (
            "Esse é da minha loja no TikTok Shop: {link} — toca na "
            "vitrine do perfil e cai direto no produto."),
        "sem_link": (
            "Esse é da minha loja no TikTok Shop: responde LOJA "
            "aqui que eu te mando o link no direct."),
        "passos": ("comenta LOJA", "direct entrega o link da loja",
                   "compra na vitrine do TikTok Shop",
                   "comissão/venda cai no painel da loja"),
    },
    "kidsapp": {
        "nome": "Pracinha Kids",
        "tipo": "app",
        "preco": "",
        "chamada": (
            "O desenho que te criou virou brincadeira pro teu filho: "
            "história de 30 dias no Pracinha Kids, um dia de cada "
            "vez, pintando e aprendendo. Começa por aqui: {link}"),
        "sem_link": (
            "O desenho que te criou virou brincadeira pro teu filho "
            "no Pracinha Kids. Responde KIDS aqui que eu te mando "
            "o caminho no direct."),
        "passos": ("adulto comenta KIDS", "direct entrega o link do app/hub",
                   "adulto abre com a criança", "um dia desbloqueia por dia"),
    },
    "fila": {
        "nome": "Fila do Código Pracinha",
        "tipo": "fila",
        "preco": "R$ 97,99",
        "chamada": (
            "Esse Pracinha que tu viu trabalhando sozinho quer ser "
            "adotado: código comprado uma vez, R$ 97,99, sem "
            "mensalidade. Entra na fila e faz teu cadastro direto "
            "na página: {link}"),
        "passos": ("comenta a palavra", "direct entrega o link da fila",
                   "cadastro e pagamento na página",
                   "liberação 4 de maio",
                   "Muse instala na máquina do dono"),
    },
}

# Série -> oferta. O casamento é por assunto: história e fato pedem o
# método de prova; experimento pede o curso; Voz das Máquinas pede adoção;
# Brasil pede garimpo.
SERIE_OFERTA = {
    "comercial": "ebook",
    "personagens": "ebook",
    "guerra": "ebook",
    "ciencia": "curso",
    "maquinas": "fila",
    "brasil": "vitrine",
    "mundo": "ebook",
    "metamorfose": "ebook",
    # fora da fila (reserva antiga): seguem fechando em adoção
    "memes": "fila",
    "leis": "fila",
}

# Funil do direct -> oferta que fecha a conversa.
FUNIL_OFERTA = {
    "METODO": "ebook",
    "PERSONAGENS": "ebook",
    "GUERRA": "ebook",
    "CIENCIA": "curso",
    "MAQUINAS": "fila",
    "BRASIL": "vitrine",
    "ADOTA": "fila",
    "LOJA": "tiktokshop",
    "MUNDO": "ebook",
    "KIDS": "kidsapp",
    "MEME": "fila",
    "LEI": "fila",
    "METAMORFOSE": "ebook",
}


def link(nome: str) -> str:
    """Endereço da oferta, lido do ambiente na hora (teste troca fácil)."""
    if nome == "ebook":
        return (os.environ.get("METODO_LINK") or PADRAO_EBOOK).strip()
    if nome == "fila":
        return (os.environ.get("CODIGO_LINK") or PADRAO_CODIGO).strip()
    if nome == "vitrine":
        return (os.environ.get("VITRINE_LINK") or PADRAO_VITRINE).strip()
    if nome == "tiktokshop":
        return (os.environ.get("TIKTOK_SHOP_LINK")
                or PADRAO_TIKTOK_SHOP).strip()
    if nome == "kidsapp":
        # URL pública do app ainda não existe: hub é o caminho honesto,
        # KIDS_APP_LINK entra quando o app publicar (nada inventado).
        return (os.environ.get("KIDS_APP_LINK")
                or "https://pracinha.online/links").strip()
    if nome == "curso":
        return (os.environ.get("HACKERS_LINK") or "").strip()
    return ""


def oferta(nome: str) -> dict:
    """Oferta com o link já resolvido. Vazia se o nome não existe."""
    dados = OFERTAS.get(nome)
    if not dados:
        return {}
    return {**dados, "link": link(nome)}


def da_serie(serie: str) -> dict:
    return oferta(SERIE_OFERTA.get(serie, ""))


def _fechar(dados: dict) -> str:
    """Chamada com link; sem link configurado, cai no pedido de direct."""
    if not dados:
        return ""
    if "{link}" not in dados["chamada"]:
        return dados["chamada"]
    if dados["link"]:
        return dados["chamada"].replace("{link}", dados["link"])
    return dados.get("sem_link") or ""


def chamada(serie: str) -> str:
    """Frase que fecha a conversa na oferta da série."""
    return _fechar(da_serie(serie))


def chamada_do_funil(chave: str) -> str:
    return _fechar(oferta(FUNIL_OFERTA.get(chave, "")))


def fluxo(serie: str) -> tuple:
    """O que acontece depois do gatilho, na ordem."""
    dados = da_serie(serie)
    return dados.get("passos", ()) if dados else ()


def palavras_da_serie(serie: str) -> list:
    """Palavras de CTA que o funil desta série reconhece.

    Pauta única (01/01/2027): MUNDO é a palavra de todas as
    séries ativas; as antigas seguem reconhecidas no comentário.
    """
    palavras = sorted(p for p, f in CTA_PALAVRA.items()
                      if FUNIL_SERIE.get(f) == serie)
    if serie in {"personagens", "metamorfose", "ciencia", "mundo",
                 "comercial", "guerra", "maquinas", "brasil"}:
        return ["MUNDO"] + [p for p in palavras if p != "MUNDO"]
    return palavras


def palavra_da_serie(palavra: str, serie: str) -> bool:
    """A palavra prometida no vídeo pertence mesmo a esta série?"""
    palavra = str(palavra or "").upper()
    if palavra == "MUNDO":
        return serie in {"personagens", "metamorfose", "ciencia",
                         "mundo", "comercial", "guerra", "maquinas",
                         "brasil"}
    funil = CTA_PALAVRA.get(palavra)
    if not funil:
        return False
    return FUNIL_SERIE.get(funil) == serie


def _tipo(nome: str) -> str:
    """Tipo de oferta no vocabulário do funil de comentários."""
    return {"checkout": "ebook", "lead": "curso",
            "afiliado": "vitrine", "dm": "produto", "fila": "fila"}.get(nome, "")


def para_palavra(texto: str) -> tuple:
    """(tipo, link) do que o comentário pediu, no vocabulário do funil.

    Tipo vazio = palavra não é de série: quem chama decide o resto.
    """
    import re

    baixo = " ".join(str(texto or "").lower().split())
    if not baixo:
        return "", ""
    for palavra, funil in CTA_PALAVRA.items():
        if not re.search(rf"\b{re.escape(palavra.lower())}\b", baixo):
            continue
        dados = oferta(FUNIL_OFERTA.get(funil, ""))
        if not dados:
            return "", ""
        if "{link}" in dados["chamada"] and not dados["link"]:
            return "produto", ""      # sem link público, fecha no direct
        return _tipo(dados["tipo"]), dados["link"]
    for funil, serie in FUNIL_SERIE.items():
        if re.search(rf"\b{re.escape(serie)}\b", baixo):
            dados = oferta(FUNIL_OFERTA.get(funil, ""))
            if not dados:
                return "", ""
            if "{link}" in dados["chamada"] and not dados["link"]:
                return "produto", ""
            return _tipo(dados["tipo"]), dados["link"]
    return "", ""
