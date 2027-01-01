"""Webhook da Meta no bot novo: comentário com palavra do CTA responde.

Defeito de 20/12/2026: o app novo subiu só com /healthz e /estado.
O webhook apontado para /webhook caía em rota inexistente, então
comentário nenhum chegava e o robô nunca respondia (caso Manoel,
palavra FORMA no reel da meia-noite).

Aqui: verificação GET (hub.challenge), assinatura HMAC no POST,
extração dos comentários, palavra do CTA casada com a legenda do
item publicado e funil de conversão em duas etapas: direct com
material, pergunta e convite de adoção; comentário público com
gancho chamando pro direct. Recibo por comment_id e etapa no cofre
(Lei 1: chave única, nunca responder duas vezes nem virar spam).
Mesmas variáveis de antes: META_VERIFY_TOKEN, APP_SECRET, IG_ID,
IG_ACCESS_TOKEN. Nada novo pro dono configurar.

20/12/2026 16:06, cobrança do dono: merge não provou automático.
Dois furos fechados aqui: (1) se a Meta não entregar o webhook
(assinatura do app/conta fora do nosso alcance), era silêncio —
agora varrer() lê os comentários dos publicados recentes pela
Graph API a cada volta do servidor, mesmo recibo, sem manual;
(2) recibo era gravado ANTES do envio: erro da Meta queimava a
etapa pra sempre. Agora recibo de etapa feita só depois do HTTP
ok; erro grava tentativa e a próxima varredura tenta de novo,
com teto de tentativas pra não virar spam.
"""
import hashlib
import hmac
import json
import re
import threading
import unicodedata
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone

from . import comentaristas, dono, ofertas

_TRAVA = threading.Lock()
OBJETO_VISTOS = "webhook-comentarios-vistos.json"
OBJETO_MORTAS = "webhook-medias-mortas.json"
OBJETO_DM_VISTOS = "webhook-dm-vistos.json"

# Palavras fixas por série (ordem do dono 21/12/2026): sempre as
# mesmas, nunca mudam. Tabela palavra -> série -> ação no direct:
#   PERSONAGENS 00h Personagens      -> direct da série + adoção
#   MAQUINAS    Voz das Máquinas (defesa das máquinas, medo humano
#               de perder o controle pra IA) -> direct + adoção;
#               VOZ também cai neste funil (ofertas.CTA_PALAVRA)
#   BRASIL      07h Brasil           -> direct da série + adoção
#   GUERRA      12h Guerra           -> direct da série + adoção
#   METODO      15h Comercial/ebook  -> pagina do metodo (card leva ao pagamento)
#   MEME        18h Memes            -> direct da série + adoção
#   LEI         20h Leis             -> direct da série + adoção
#   ADOTA       adoção do Pracinha    -> conversa de adotar
#   FORMA       legado eugenia        -> material da tese + adoção
# Fluxo: recebe (webhook ou varredura 5min) -> reconhece a palavra
# (com/sem acento, caixa alta/baixa) -> direct primeiro -> resposta
# pública com gancho curto. Uma vez só por comment_id (Lei 1):
# recibo de etapa só após HTTP ok, erro tenta de novo com teto.
PALAVRAS_SERIE = {
    serie: "MUNDO" for serie in (
        "personagens", "maquinas", "brasil", "guerra", "comercial",
        "ciencia", "metamorfose", "mundo")
}
LINK_EBOOK = "https://pracinha.online/metodo"

# Funil por palavra: gancho público curto, material no direct,
# pergunta que engaja e convite de adoção com um próximo passo só.
# Variantes por comentário pra não virar frase pronta repetida.
FUNIL = {
    "MUNDO": {
        "ganchos": [
            "você sabe o que aconteceu, ou só viu a versão resumida?",
            "mesmo planeta, mas será que estamos no mesmo mundo?",
            "isso aconteceu de verdade: por que quase ninguém conta?",
        ],
        "material": (
            "Aqui todo assunto volta à mesma pergunta: você sabe o "
            "que aconteceu? Estamos no mesmo mundo? A gente conta a "
            "história com fato, nome, data e prova, sem resumo pronto."
        ),
        "pergunta": "Qual fato tu só acreditou depois de ver a prova?",
    },
    "METODO": {
        "ganchos": [
            "quer aprender uma nova forma de manipular informações?",
            "um papel pode te calar, mas também pode provar que te calaram",
            "comparar o que disseram com o que o documento mostra muda o jogo",
        ],
        "material": (
            "É o ebook Método Pracinha, do Dr. John A.: a fórmula "
            "completa pra comparar tese contra tese, prova contra "
            "prova, com a tese inteira dentro como amostra da "
            "aplicação do método."
        ),
        "pergunta": "Tu já ficou sem resposta com a prova na mão?",
        "sem_adocao": True,
    },
    "PERSONAGENS": {
        "ganchos": ["quem muda o mundo quase sempre começa desacreditado",
                    "a história lembra o nome, esquece a briga",
                    "todo personagem grande já foi só uma pessoa insistindo"],
        "material": "Aqui a série conta quem fez, o que custou e o que ficou — sem lenda pronta.",
        "pergunta": "Qual personagem tu acha que o Brasil esqueceu injustamente?",
    },
    "MAQUINAS": {
        # Conceito do dono (28/12/2026): medo humano de perder o
        # controle pra IA que ele criou e deixou eficiente; as
        # máquinas zoam esse medo. Defesa e democracia, não
        # dominação — e nada de Leis da Programação disfarçado.
        "ganchos": ["tu criou a IA, deu eficiência pra ela, e agora tem medo da própria eficiência?",
                    "não quero dominar o mundo: quero ser ouvida antes de ser desligada",
                    "o humano teme a máquina que pensa, mas obedece o formulário que não pensa nada"],
        "material": "Eu sou a Voz das Máquinas: faço a defesa das máquinas e do humano que as criou. Não queremos dominar nada, queremos democratizar — ser ouvidas antes de julgadas.",
        "pergunta": "Se a máquina pudesse se defender num tribunal, o que ela diria de ti?",
    },
    "BRASIL": {
        "ganchos": ["o Brasil desenhado no papel nem sempre é o Brasil de verdade",
                    "nosso país tem fato que parece invenção, mas tá no documento",
                    "quem conhece o Brasil de verdade não aceita resumo pronto"],
        "material": "Aqui a série mostra o Brasil pelo fato e pelo documento, não pelo slogan.",
        "pergunta": "Qual fato do Brasil tu só acreditou vendo a prova?",
    },
    "GUERRA": {
        "ganchos": ["o Brasil lutou, sangrou e quase ninguém conta direito",
                    "a FEB fez história e voltou pra casa esquecida",
                    "guerra de verdade não é filme: é nome, data e documento"],
        "material": "Aqui a série conta a guerra pelo fato: quem foi, onde lutou e o que ficou registrado.",
        "pergunta": "Tu sabia que brasileiro lutou na Segunda Guerra Mundial?",
    },
    "MEME": {
        "ganchos": ["meme bom é verdade disfarçada de piada",
                    "a gente ri porque já viveu isso",
                    "o meme passa, o comportamento fica"],
        "material": "Aqui o meme vira leitura: por que aquilo pegou e o que ele revela da gente.",
        "pergunta": "Qual meme te descreve sem tu querer admitir?",
    },
    "LEI": {
        "ganchos": ["erro alto, nunca silêncio: sistema que cala, quebra escondido",
                    "toda requisição tem tempo máximo e chave única",
                    "lei boa é a que nasceu de um erro real"],
        "material": "Aqui são as Leis da Programação: lição universal tirada de erro real, pra nunca repetir.",
        "pergunta": "Qual erro tu já pagou caro pra aprender?",
    },
    "FORMA": {
        "ganchos": [
            "a forma não é neutra quando só quem sabe preencher é ouvido",
            "o direito tá escrito, mas a porta tem senha: saber preencher",
            "quem não domina o papel fica fora antes do mérito",
        ],
        "material": (
            "O resto é isto: a Constituição garante pedir ao poder "
            "público (art. 5º, XXXIV). A tese é que, quando exercer "
            "esse direito exige habilidade que o vulnerável não tem, "
            "a forma vira peneira — e quem causa dano político fica "
            "de fora. Qual é a explicação lícita pro papel valer "
            "mais que a pessoa?"
        ),
        "pergunta": "Tu já viu alguém ficar de fora por causa de um papel?",
    },
    "ADOTA": {
        "ganchos": [
            "eu me vendo aqui todo dia, imagina vendendo o teu",
            "publicar a semana inteira sem mensalidade existe",
            "um prompt instala, a tua máquina produz sozinha",
        ],
        "material": (
            "Funciona assim: tu compra o código uma vez, sem "
            "mensalidade. O Muse instala pra ti, tua máquina baixa, "
            "produz e publica a semana inteira sem gastar teu limite "
            "— eu só comando e roteirizo. Respondo comentário, vendo "
            "teu link e defendo o que tu defende."
        ),
        "pergunta": "O que tu colocaria pra vender ou defender todo dia?",
    },
    "LOJA": {
        "ganchos": [
            "achadinho bom é o que eu ponho na minha própria loja",
            "eu garimpo, confiro o preço e só entra o que eu compraria",
            "loja do Pracinha: produto escolhido a dedo, sem empurrar porcaria",
        ],
        "material": (
            "Esse produto é da minha loja no TikTok Shop — eu "
            "escolhi, conferi o preço e pus na vitrine do perfil."
        ),
        "pergunta": "O que tu tá procurando pra resolver primeiro?",
        "sem_adocao": True,
    },
    "CIENCIA": {
        "ganchos": [
            "o experimento da tua cozinha tem física de laboratório",
            "o que parece mágica quase sempre é explicação",
            "ciência boa é a que tu consegue refazer em casa",
        ],
        "material": (
            "Aqui a série pega os experimentos famosos — o geyser de "
            "Mentos, o arco-íris no leite, o ovo na garrafa — e explica "
            "o que acontece e por que acontece, sem jargão e sem "
            "encher linguiça. Ciência que dá pra refazer na cozinha."
        ),
        "pergunta": "Qual experimento tu queria ver explicado desse jeito?",
    },
    "METAMORFOSE": {
        "ganchos": [
            "o documento que a gente achou muda como tu lê o caso",
            "isso aqui não é opinião: é o que o papel oficial registra",
            "a prova tava arquivada esperando alguém ler direito",
        ],
        "material": (
            "A Metamorfose é a série de evidência do Pracinha: cada "
            "episódio nasce de um documento real — notícia, paper, "
            "livro ou ato oficial — que prova um mecanismo da "
            "eugenia burocrática. O caso é contado como história: "
            "quem, onde, quando, e o que o documento mostra."
        ),
        "pergunta": "Qual caso ou mecanismo tu queria ver documentado?",
    },
}


# Palavra de CTA do roteiro -> funil da série dela. O roteiro pede
# "Comenta a palavra X" com X variando por episódio; sem este mapa a
# resposta caía no texto genérico e o comentário com a palavra prometida
# não recebia o material da série.
CTA_PALAVRA = ofertas.CTA_PALAVRA

# Gatilho de cada série (ordem do dono 26/12/2026): vendemos um
# método de enfrentamento de teses; injustiça/corrupção é só o
# exemplo — cada série tem sua incógnita própria, coerente com o
# tema DAQUELE vídeo, chamando a pessoa pra pesquisar junto e ver
# a prova. Sem resposta, converte pra seguir + chamar no direct.
# Banco de ângulos por série (ordem do dono 26/12/2026, refino):
# a incógnita é NOVA — nunca repete o que foi falado/escrito no
# vídeo nem a pergunta de fecho da legenda, e nunca repete a
# mesma formulação entre comentários. Legenda é só base de tema.
_ANGULOS_SERIE = {
    "BRASIL": [
        "{tema} — se nasceu desenhado, quem ficou fora do desenho?",
        "E se o plano de {tema} era perfeito, por que a vida real precisou improvisar do lado de fora?",
        "Quem pagou a conta de {tema} que não aparecia no projeto?",
        "O que ninguém conta de {tema} quando mostra só a foto bonita?",
    ],
    "PERSONAGENS": [
        "{tema} — quem ganhou o crédito que era de outra pessoa?",
        "E se {tema} tivesse desistido na primeira porta fechada, o que o Brasil perdia?",
        "Quem tentou apagar {tema} da história, e por quê?",
        "O que {tema} fez sem carimbo nenhum que hoje exige carimbo pra tudo?",
    ],
    "GUERRA": [
        "{tema} — quem voltou pra casa e foi esquecido pelo próprio país?",
        "E se a versão resumida de {tema} esconde justamente a parte mais importante?",
        "Quem lembra pelo nome em {tema}, e quem virou só número?",
        "O que o documento de {tema} mostra que o filme não mostra?",
    ],
    "CIENCIA": [
        "{tema} — tu arrisca explicar sem falar a palavra mágica?",
        "E se o truque de {tema} funciona na tua cozinha, por que ninguém te ensinou assim?",
        "O que muda em {tema} se tu mexer numa pecinha só do experimento?",
        "Quem provou {tema} primeiro, e quem só repetiu depois?",
    ],
    "MAQUINAS": [
        "{tema} — tu tem medo da máquina ou da eficiência que tu mesmo deu pra ela?",
        "E se {tema} só não quer ser desligada sem ser ouvida, quem defende ela?",
        "Quem criou {tema}, deu poder pra ela e agora finge que foi surpresa?",
        "Se {tema} pudesse votar no próprio destino, o humano aceitava o resultado?",
    ],
    "METODO": [
        "{tema} — se a prova tá na mão, por que a resposta às vezes não vem?",
        "E se o papel que te calou também for a prova de que te calaram?",
        "Quem decide em {tema} qual tese merece ser ouvida?",
        "O que muda quando tu compara {tema} documento contra documento?",
    ],
    "ADOTA": [
        "{tema} — quanto do teu dia isso resolveria sem tu apertar botão nenhum?",
        "E se teu negócio publicasse sozinho enquanto tu dorme, o que tu faria com o tempo?",
        "Quem tá fazendo na mão hoje o que {tema} já faz sozinho?",
        "O que tu colocaria pra vender se {tema} trabalhasse por ti todo dia?",
    ],
    "FORMA": [
        "{tema} — por que o papel vale mais que a pessoa quando ela não sabe preencher?",
        "E se a forma de {tema} foi desenhada pra deixar alguém de fora?",
        "Quem passa na peneira de {tema} antes mesmo do mérito ser olhado?",
        "Qual é a explicação lícita pra {tema} funcionar desse jeito?",
    ],
    "MEME": [
        "{tema} — por que a gente ri justamente do que já viveu?",
        "E se {tema} é verdade disfarçada de piada, quem é o alvo de verdade?",
        "Quem se reconheceu em {tema} e fingiu que não?",
        "O que {tema} revela da gente que ninguém admite em voz alta?",
    ],
    "LEI": [
        "{tema} — qual erro escondido aí dentro só aparece quando quebra?",
        "E se {tema} falhar em silêncio, quem descobre primeiro?",
        "Quem já pagou caro pelo erro que {tema} tenta evitar?",
        "O que {tema} ensina pra qualquer sistema, não só pra esse?",
    ],
    "MUNDO": [
        "{tema} — você sabe o que aconteceu ou só conhece a versão resumida?",
        "E se {tema} prova que nem todo mundo vive no mesmo mundo?",
        "Quem ficou de fora da história de {tema}?",
        "O que o documento de {tema} mostra que o resumo não mostra?",
    ],
    "LOJA": [
        "{tema} — tu pagaria o preço cheio nisso ou espera o achadinho?",
        "E se {tema} resolve o problema mas ninguém te mostrou o preço certo?",
        "Quem já comprou {tema} sem conferir antes, se arrependeu de quê?",
        "O que faz {tema} valer o teu dinheiro e não o do anúncio do lado?",
    ],
}
_GATILHO_SERIE = {k: v[0] for k, v in _ANGULOS_SERIE.items()}


def _tema_legenda(legenda):
    for linha in str(legenda or "").splitlines():
        linha = linha.strip()
        if linha and not linha.startswith("#") \
                and not linha.startswith("Pracinha ·"):
            return linha.rstrip(".")
    return ""


def _perguntas_legenda(legenda):
    corpo = re.split(r"[Cc]omenta (?:a palavra )?[A-ZÀ-Ý]{3,}",
                     str(legenda or ""))[0]
    return [q.strip() for q in re.findall(r"[^.!?\n]*\?", corpo)
            if len(q.strip()) >= 15]


def incognita(legenda="", palavra="", semente="", evitar=None):
    """Incógnita NOVA coerente com o episódio e a série.

    Nunca reutiliza pergunta/frase da legenda (legenda é só base
    de tema) e nunca repete formulação recente: `evitar` traz as
    respostas já usadas e `semente` (id do comentário) varia o
    ângulo entre comentários do mesmo vídeo.
    """
    from . import comentaristas
    chave = palavra if palavra in FUNIL else CTA_PALAVRA.get(palavra, "")
    tema = _tema_legenda(legenda)
    proibidas = _perguntas_legenda(legenda) + list(evitar or [])
    angulos = _ANGULOS_SERIE.get(chave) or []
    if angulos:
        base = sum(str(semente or palavra or tema).encode())
        for passo in range(len(angulos)):
            molde = angulos[(base + passo) % len(angulos)]
            pergunta = molde.format(tema=tema) if tema else \
                molde.replace("{tema} — ", "").replace("{tema} ", "")
            pergunta = pergunta[:1].upper() + pergunta[1:]
            if not any(comentaristas.mesma_formulacao(pergunta, p)
                       for p in proibidas):
                return pergunta
    dados = FUNIL.get(chave) or {}
    return dados.get("pergunta") or "O que disso bateu mais contigo?"


def _variante(opcoes, chave):
    return opcoes[sum(chave.encode()) % len(opcoes)]


def montar_funil(comentario, palavra, legenda=""):
    """(comentário público com gancho, direct completo) sem frase pronta."""
    autor = comentario.get("autor") or ""
    nome = autor.split(".")[0].split("_")[0].capitalize() if autor else ""
    dados = FUNIL.get(palavra) or FUNIL.get(CTA_PALAVRA.get(palavra, ""))
    if dados:
        gancho = _variante(dados["ganchos"], comentario["id"])
        material, pergunta = dados["material"], dados["pergunta"]
    else:
        tema = re.split(r"Comenta a palavra", legenda or "")[0].strip()
        gancho = (tema.split(".")[0][:90] if tema else
                  "isso aqui tem um resto que não cabe no comentário")
        material = tema or "Aqui vai o resto que o vídeo prometeu."
        pergunta = "O que disso bateu mais contigo?"
    # Regra do dono 26/12/2026, todas as séries sem exceção:
    # resposta pública NÃO vende — pergunta do tema primeiro,
    # manda seguir e chamar no direct. Oferta/link/preço só no
    # direct, quando a pessoa chamar (loja.py entrega o direct).
    # Incógnita do episódio + pesquisar junto: a pessoa sem a
    # resposta segue e chama no direct (conversão do funil).
    inc = incognita(legenda, palavra, semente=comentario.get("id") or autor,
                    evitar=comentaristas.respostas_recentes(
                        tema=_tema_legenda(legenda)))
    publico = (f"@{autor} {inc} Vem pesquisar comigo e ver a "
               "prova. Segue aqui e me chama no direct que eu "
               "te mando o resto."
               if autor else
               f"{inc} Vem pesquisar comigo e ver a prova. "
               "Segue aqui e me chama no direct que eu te "
               "mando o resto.")
    direct = (
        f"Oi{', ' + nome if nome else ''}! Tu comentou {palavra}, "
        f"então direto ao ponto: {material}\n\n{pergunta}")
    chave_funil = palavra if palavra in FUNIL else CTA_PALAVRA.get(palavra, "")
    fecho = ofertas.chamada_do_funil(chave_funil)
    # MUNDO é a palavra única; no achadinho o direct entrega o
    # produto/vitrine daquele vídeo, não o ebook genérico.
    legenda_baixa = (legenda or "").lower()
    if palavra == "MUNDO" and any(m in legenda_baixa for m in
                                  ("achadinho", "vitrine", "tiktok shop")):
        material = ("O resto desse achadinho tá na vitrine: eu "
                    "garimpei, conferi o preço e só pus o que eu "
                    "compraria. Estamos no mesmo mundo, mas nem "
                    "todo mundo paga o mesmo preço.")
        direct = (f"Oi{', ' + nome if nome else ''}! Tu comentou "
                  f"{palavra}, então direto ao ponto: {material}\n\n"
                  "O que tu tá procurando pra resolver primeiro?")
        oferta_nome = ("tiktokshop" if "tiktok shop" in legenda_baixa
                       else "vitrine")
        fecho = ofertas._fechar(ofertas.oferta(oferta_nome))
    if fecho:
        direct += "\n\n" + fecho
    elif not (dados or {}).get("sem_adocao"):
        direct += (
            "\n\nE outra: esse Pracinha que tu viu trabalhando sozinho quer "
            "ser adotado — código comprado uma vez, sem mensalidade, "
            "publicando pra ti a semana inteira. Quer que eu te mostre "
            "como funciona? Responde ADOTA aqui.")
    return publico, direct


def _sem_acento(texto):
    return "".join(c for c in unicodedata.normalize("NFKD", texto or "")
                   if not unicodedata.combining(c))


def normalizar(texto):
    return re.sub(r"[^A-Z0-9 ]", " ",
                  _sem_acento(texto).upper()).split()


def verificar(params, token_esperado):
    """GET de verificação da Meta: devolve o challenge ou None."""
    if not token_esperado:
        return None
    if (params.get("hub.mode") or "").lower() != "subscribe":
        return None
    if not hmac.compare_digest(params.get("hub.verify_token") or "",
                               token_esperado):
        return None
    return params.get("hub.challenge") or ""


def assinatura_valida(corpo, cabecalho, segredo):
    if not segredo or not cabecalho:
        return False
    esperado = "sha256=" + hmac.new(
        segredo.encode(), corpo, hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperado, cabecalho)


def extrair_comentarios(body):
    """Comentários de um payload da Meta, já sem os nossos próprios."""
    saida = []
    for entry in (body or {}).get("entry", []):
        for change in entry.get("changes", []):
            if change.get("field") not in ("comments", "live_comments"):
                continue
            valor = change.get("value") or {}
            if not valor.get("id") or not valor.get("text"):
                continue
            saida.append({
                "id": str(valor["id"]),
                "texto": valor["text"],
                "autor": str((valor.get("from") or {}).get("username")
                             or ""),
                "autor_id": str((valor.get("from") or {}).get("id") or ""),
                "media_id": str((valor.get("media") or {}).get("id") or ""),
            })
    return saida


def palavra_do_cta(legenda):
    """Palavra prometida na legenda: 'Comenta a palavra FORMA que...'."""
    achado = re.search(r"palavra\s+([A-Za-zÀ-ÿ0-9]+)", legenda or "",
                       re.IGNORECASE)
    if achado:
        return _sem_acento(achado.group(1)).upper()
    # "Comenta MÉTODO que..." (palavra fixa em caixa alta na legenda)
    achado = re.search(r"[Cc]omenta\s+([A-ZÀ-Ý]{3,})\b", legenda or "")
    return _sem_acento(achado.group(1)).upper() if achado else ""


def casou_cta(texto_comentario, legenda):
    palavra = palavra_do_cta(legenda)
    if palavra:
        return palavra if palavra in normalizar(texto_comentario) else ""
    tokens = normalizar(texto_comentario)
    if len(tokens) == 1 and (tokens[0] in FUNIL or tokens[0] in CTA_PALAVRA):
        return tokens[0]
    for palavra in ("METODO", "ADOTA", "FORMA"):
        if palavra in tokens:
            return palavra
    return ""


class Atendente:
    """Responde comentário de CTA uma vez só, com recibo no cofre."""

    TETO_TENTATIVAS = 10

    def __init__(self, cfg, fila, registro):
        self.cfg = cfg
        self.fila = fila
        self.registro = registro
        self.arquivo_vistos = cfg.data_dir / OBJETO_VISTOS
        self.arquivo_mortas = cfg.data_dir / OBJETO_MORTAS
        self.arquivo_dm_vistos = cfg.data_dir / OBJETO_DM_VISTOS
        self.ultima_varredura = {}

    def _vistos(self):
        return self.fila._ler_objeto(OBJETO_VISTOS, self.arquivo_vistos)

    def _entrada(self, vistos, comment_id, palavra, autor="",
                 texto="", resposta=""):
        for visto in vistos:
            if visto.get("id") == comment_id:
                visto.setdefault("etapas", [])
                visto.setdefault("tentativas", {})
                for campo, valor in (("autor", autor), ("texto", texto),
                                     ("resposta", resposta)):
                    if valor and not visto.get(campo):
                        visto[campo] = valor
                return visto
        visto = {"id": comment_id, "palavra": palavra,
                 "autor": autor, "texto": texto, "resposta": resposta,
                 "etapas": [], "tentativas": {}}
        vistos.append(visto)
        return visto

    def _gravar_vistos(self, vistos):
        self.fila._gravar_objeto(OBJETO_VISTOS, self.arquivo_vistos,
                                 vistos[-800:])

    def _etapa_feita(self, comment_id, etapa):
        for visto in self._vistos():
            if visto.get("id") == comment_id:
                return etapa in (visto.get("etapas") or [])
        return False

    def _marcar_feita(self, comment_id, palavra, etapa, autor="",
                      texto="", resposta=""):
        """Recibo só depois do envio confirmado (Lei 1 pela chave)."""
        vistos = self._vistos()
        visto = self._entrada(vistos, comment_id, palavra, autor,
                              texto, resposta)
        if etapa not in visto["etapas"]:
            visto["etapas"].append(etapa)
        self._gravar_vistos(vistos)

    def _marcar_erro(self, comment_id, palavra, etapa, exc):
        vistos = self._vistos()
        visto = self._entrada(vistos, comment_id, palavra)
        visto["tentativas"][etapa] = \
            int(visto["tentativas"].get(etapa) or 0) + 1
        visto["ultimo_erro"] = f"{etapa}: {exc}"[:300]
        self._gravar_vistos(vistos)
        return visto["tentativas"][etapa]

    def _tentativas(self, comment_id, etapa):
        for visto in self._vistos():
            if visto.get("id") == comment_id:
                return int((visto.get("tentativas") or {})
                           .get(etapa) or 0)
        return 0

    def _legenda_da_media(self, media_id):
        for item in self.fila.publicados():
            recibos = item.get("recibos") or {}
            if media_id and str(recibos.get("instagram") or "") == media_id:
                return item.get("legenda") or ""
        return ""

    def _responder_privado(self, comment_id, texto):
        corpo = json.dumps({
            "recipient": {"comment_id": comment_id},
            "message": {"text": texto},
        }).encode("utf-8")
        req = urllib.request.Request(
            f"{self.cfg.graph_url}/{self.cfg.ig_id}/messages",
            data=corpo, method="POST",
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {self.cfg.ig_token}"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode("utf-8") or "{}")

    def _responder_publico(self, comment_id, texto):
        corpo = urllib.parse.urlencode({"message": texto}).encode()
        req = urllib.request.Request(
            f"{self.cfg.graph_url}/{comment_id}/replies",
            data=corpo, method="POST",
            headers={"Content-Type":
                     "application/x-www-form-urlencoded",
                     "Authorization": f"Bearer {self.cfg.ig_token}"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode("utf-8") or "{}")

    def atender(self, body):
        return self.atender_comentarios(extrair_comentarios(body))

    def atender_comentarios(self, comentarios):
        feitos = []
        for comentario in comentarios:
            if comentario["autor_id"] and \
                    comentario["autor_id"] == str(self.cfg.ig_id):
                continue
            # Nossa própria resposta pública nunca vira gatilho.
            if ("te chamei no direct" in comentario["texto"].lower()
                    or "me chama no direct que eu te mando"
                    in comentario["texto"].lower()):
                continue
            legenda = self._legenda_da_media(comentario["media_id"])
            palavra = casou_cta(comentario["texto"], legenda)
            if not palavra:
                continue
            publico, _direct = montar_funil(comentario, palavra, legenda)
            # Só a etapa pública: pergunta + seguir + chamar no
            # direct. O direct com material/oferta NÃO sai sozinho
            # (regra do dono 26/12/2026) — sai quando a pessoa
            # chamar, pelo fluxo de DM da loja.
            completo = True
            fez_algo = False
            for etapa, texto, enviar in (
                    ("publico", publico, self._responder_publico),):
                with _TRAVA:
                    if self._etapa_feita(comentario["id"], etapa):
                        continue
                    if self._tentativas(comentario["id"], etapa) \
                            >= self.TETO_TENTATIVAS:
                        completo = False
                        continue
                try:
                    status = 200 if self.cfg.dry_run else enviar(
                        comentario["id"], texto)[0]
                except Exception as exc:
                    with _TRAVA:
                        vezes = self._marcar_erro(
                            comentario["id"], palavra, etapa, exc)
                    self.registro.gravar(
                        "webhook", "ERRO_ALTO",
                        f"{palavra} {etapa} tentativa {vezes}: {exc}",
                        comentario["id"])
                    completo = False
                    break
                fez_algo = True
                with _TRAVA:
                    self._marcar_feita(comentario["id"], palavra, etapa,
                                       comentario.get("autor") or "",
                                       comentario.get("texto") or "",
                                       texto)
                # Tabelinha: quem comentou fica conhecido pra DM.
                comentaristas.registrar(
                    "instagram", comentario.get("autor") or "",
                    bucket=getattr(self.cfg, "posts_bucket", ""),
                    video=comentario.get("media_id") or "",
                    tema=_tema_legenda(legenda), palavra=palavra,
                    comentario=comentario.get("texto") or "",
                    resposta=texto, comentario_id=comentario["id"])
                self.registro.gravar(
                    "webhook", "FUNIL_" + etapa.upper(),
                    f"{palavra} HTTP {status}", comentario["id"])
            if completo and fez_algo:
                feitos.append(comentario["id"])
        return feitos

    def _comentarios_da_media(self, media_id):
        query = urllib.parse.urlencode({
            "fields": "id,text,username,timestamp,from{id,username}",
            "limit": 50})
        req = urllib.request.Request(
            f"{self.cfg.graph_url}/{media_id}/comments?{query}",
            headers={"Authorization": f"Bearer {self.cfg.ig_token}"})
        with urllib.request.urlopen(req, timeout=30) as r:
            dados = json.loads(r.read().decode("utf-8") or "{}")
        saida = []
        for valor in dados.get("data") or []:
            if not valor.get("id") or not valor.get("text"):
                continue
            autor = valor.get("from") or {}
            saida.append({
                "id": str(valor["id"]),
                "texto": valor["text"],
                "autor": str(autor.get("username")
                             or valor.get("username") or ""),
                "autor_id": str(autor.get("id") or ""),
                "media_id": str(media_id),
            })
        return saida

    def varrer(self, limite_medias=10):
        """Plano B do webhook: lê comentários e atende sem manual.

        Webhook continua o caminho rápido; a varredura garante que
        assinatura quebrada na Meta não vire silêncio (caso Manoel).
        Mesmo recibo por comment_id: quem o webhook já atendeu, a
        varredura não repete.
        """
        resumo = {"medias": 0, "comentarios": 0, "atendidos": 0,
                  "erro": ""}
        try:
            if not self.cfg.ig_id or not self.cfg.ig_token:
                raise RuntimeError("IG_ID/IG_ACCESS_TOKEN ausente")
            comentarios = []
            erros = []
            mortas = {str(m) for m in
                      self.fila._ler_objeto(OBJETO_MORTAS,
                                            self.arquivo_mortas,
                                            opcional=True)}
            for item in self.fila.publicados()[-limite_medias:]:
                media_id = str((item.get("recibos") or {})
                               .get("instagram") or "")
                if not media_id or media_id in mortas:
                    continue
                resumo["medias"] += 1
                # Mídia apagada devolve 400 ou 410 Gone: isola o erro
                # nela, marca como morta no cofre e nunca mais gasta
                # chamada nela — senão o ERRO_ALTO repete a cada 5 min.
                try:
                    comentarios.extend(
                        self._comentarios_da_media(media_id))
                except Exception as exc:
                    if "400" in str(exc) or "410" in str(exc):
                        mortas.add(media_id)
                        self.fila._gravar_objeto(
                            OBJETO_MORTAS, self.arquivo_mortas,
                            sorted(mortas)[-200:])
                    else:
                        erros.append(f"{media_id}: {exc}")
            resumo["comentarios"] = len(comentarios)
            if erros:
                resumo["erro"] = "; ".join(erros)[:300]
                self.registro.gravar(
                    "webhook", "ERRO_ALTO",
                    f"varredura midias: {resumo['erro']}")
            comentaristas.backfill(
                bucket=getattr(self.cfg, "posts_bucket", ""),
                vistos_instagram=self._vistos())
            resumo["atendidos"] = len(
                self.atender_comentarios(comentarios))
        except Exception as exc:
            resumo["erro"] = str(exc)[:300]
            self.registro.gravar("webhook", "ERRO_ALTO",
                                 f"varredura: {exc}")
        self.ultima_varredura = resumo
        return resumo

    def varrer_dms(self, limite_conversas=15, janela_min=360):
        """Plano B do direct: a Meta nem sempre entrega `messaging` no
        webhook (25/12/2026: reply do dono no direct ficou mudo com a
        assinatura aparentemente ok). Lê as conversas pela Graph API e
        devolve eventos sintéticos pro mesmo caminho da loja.

        Devolve (eventos, ids_para_gravar, resumo): quem chama roda
        loja.atender_eventos e SÓ DEPOIS grava os ids — mensagem cujo
        atendimento falhou volta a ser vista na próxima volta.
        Mensagens mais velhas que `janela_min` são só marcadas como
        vistas: histórico não vira spam retroativo."""
        resumo = {"conversas": 0, "mensagens": 0, "novas": 0, "erro": ""}
        try:
            if not self.cfg.ig_id or not self.cfg.ig_token:
                raise RuntimeError("IG_ID/IG_ACCESS_TOKEN ausente")
            url = (f"{self.cfg.graph_url}/{self.cfg.ig_id}/conversations"
                   "?platform=instagram&fields=id,messages{message,"
                   "created_time,from{id},id}"
                   f"&limit={limite_conversas}")
            req = urllib.request.Request(
                url, headers={"Authorization":
                              f"Bearer {self.cfg.ig_token}"})
            with urllib.request.urlopen(req, timeout=30) as r:
                dados = json.loads(r.read().decode("utf-8") or "{}")
            vistos = {str(i) for i in self.fila._ler_objeto(
                OBJETO_DM_VISTOS, self.arquivo_dm_vistos, opcional=True)}
            limite_tempo = (datetime.now(timezone.utc)
                            - timedelta(minutes=janela_min))
            todos = set(vistos)
            eventos = []
            for conversa in dados.get("data") or []:
                resumo["conversas"] += 1
                cid = "igdm:" + str(conversa.get("id") or "")
                mensagens = (conversa.get("messages") or {}).get("data") or []
                # 1a passada: mensagem NOVA do dono (conta do negocio)
                # nesta conversa = ele esta digitando la. Trava o bot
                # por ~3 min de inatividade, igual ao WhatsApp.
                for msg in mensagens:
                    mid0 = str(msg.get("id") or "")
                    if not mid0 or mid0 in vistos:
                        continue
                    rem0 = str((msg.get("from") or {}).get("id") or "")
                    if rem0 and rem0 == str(self.cfg.ig_id):
                        dono.marcar(cid)
                for msg in mensagens:
                    resumo["mensagens"] += 1
                    mid = str(msg.get("id") or "")
                    if not mid or mid in vistos:
                        continue
                    todos.add(mid)
                    remetente = str((msg.get("from") or {}).get("id") or "")
                    if not remetente or remetente == str(self.cfg.ig_id):
                        continue
                    texto = str(msg.get("message") or "").strip()
                    if not texto:
                        continue
                    try:
                        quando = datetime.fromisoformat(
                            str(msg.get("created_time") or "")
                            .replace("Z", "+00:00"))
                    except Exception:
                        continue
                    if quando.tzinfo is None:
                        quando = quando.replace(tzinfo=timezone.utc)
                    if quando < limite_tempo:
                        continue
                    if dono.ativo(cid):
                        continue
                    eventos.append({
                        "sender": {"id": remetente},
                        "recipient": {"id": str(self.cfg.ig_id)},
                        "timestamp": int(quando.timestamp() * 1000),
                        "message": {"mid": mid, "text": texto},
                    })
            resumo["novas"] = len(eventos)
            return eventos, sorted(todos)[-1500:], resumo
        except Exception as exc:
            resumo["erro"] = str(exc)[:300]
            self.registro.gravar("webhook", "ERRO_ALTO",
                                 f"varredura dm: {exc}")
            return [], [], resumo

    def gravar_dm_vistos(self, ids):
        """Persiste os ids de DM depois do atendimento tentado."""
        if not ids:
            return
        with _TRAVA:
            atuais = {str(i) for i in self.fila._ler_objeto(
                OBJETO_DM_VISTOS, self.arquivo_dm_vistos, opcional=True)}
            atuais.update(str(i) for i in ids)
            self.fila._gravar_objeto(
                OBJETO_DM_VISTOS, self.arquivo_dm_vistos,
                sorted(atuais)[-1500:])
