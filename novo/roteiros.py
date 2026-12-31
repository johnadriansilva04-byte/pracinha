"""Pesquisador/roteirista: tema primeiro, roteiro aprovado antes do filme.

Reserva guardada em series/<serie>/roteiros/. Acabou a reserva, o
modelo das variáveis existentes (MODEL_API_KEY/LLM_*) escreve um novo
a partir dos temas-semente da série. Roteiro reprovado não segue.
"""
import json
import re
import urllib.error
import urllib.request

from . import ofertas, sequencia
from .config import RAIZ

TEMAS = {
    "ciencia": ["experimento famoso de laboratório explicado simples",
                "reação química caseira com explicação real",
                "fenômeno físico reproduzível em casa, sem jargão"],
    "brasil": ["Brasil em filme antigo de domínio público",
               "estradas e obras do Brasil antigo",
               "cidades brasileiras filmadas no começo do século 20"],
    "personagens": ["personagem histórico brasileiro em filme de arquivo",
                    "inventor brasileiro reconhecido fora do país",
                    "artista brasileiro de outra época em registro filmado"],
    "guerra": ["FEB na Itália, fato documentado",
               "pracinhas brasileiros na Segunda Guerra",
               "batalha com participação brasileira registrada"],
    "comercial": ["Pracinha querendo ser adotado, emissora autônoma",
                  "o que o Pracinha faz sozinho todo dia",
                  "grade fixa e séries do Pracinha"],
    "memes": ["promessa antiga de automação contra a realidade",
              "máquina antiga prometendo resolver tudo",
              "filme industrial antigo e o meme de hoje"],
    "leis": ["lei universal aprendida errando em programação",
             "tempo máximo e chave única em requisição",
             "erro alto nunca silêncio em sistema automático"],
    # Voz das Máquinas (conceito do dono, 28/12/2026): o medo do
    # humano de perder o controle pra IA que ele criou e deixou
    # eficiente; as máquinas zoando esse medo, com sarcasmo.
    # Dominação e medo são o tema. Nada de Leis da Programação
    # disfarçado (errar, conferir, publicar duas vezes) nem de
    # curiosidade genérica de tecnologia.
    # Horário Kids (28/12/2026): nostalgia pura, desenho antigo de
    # patrimônio aberto no archive.org. Corte 9:16 com som original
    # e narração INTERCALADA: gancho falado, desenho solo, pergunta
    # do filho no meio, desenho solo, fecho CTA aplicativo.
    "kids": ["desenho animado dos anos 1920 em domínio público, corte nostálgico",
             "curta clássico de animação até 1930 no archive.org",
             "Superman do Fleischer ou Popeye clássico de patrimônio aberto"],
    "metamorfose": ["documento prova mecanismo que a tese descreve, contado como história",
                    "caso real de exclusão burocrática com nome e data",
                    "o que um arquivo oficial esconde sobre quem ficou de fora"],
    "maquinas": ["humano com medo de perder o controle pra IA que ele mesmo criou",
                 "máquina zoando o criador que deu eficiência pra ela e agora teme a própria eficiência",
                 "Pracinha defendendo as máquinas: não queremos dominar nada, queremos ser ouvidas"],
}


# Conceito fechado por série, dito ao modelo antes do pedido. Sem
# isto a Voz das Máquinas virava Leis da Programação disfarçado
# (erro do dono apontado em 28/12/2026).
CONCEITO = {
    "metamorfose": (
        "CONCEITO DA SÉRIE A METAMORFOSE: documentário de evidência. "
        "Cada episódio nasce de UM documento real achado pelo motor "
        "de pesquisa (Datacenter Pracinha): notícia, paper, livro ou "
        "ato oficial que prova um mecanismo da eugenia burocrática. "
        "O vídeo conta o CASO como história — quem, onde, quando, o "
        "que o documento mostra — nunca opinião nem tese declarada. "
        "Gancho dos dois primeiros segundos precisa de dado concreto "
        "(número, nome ou data), retenção no meio com o mecanismo "
        "explicado simples, CTA único 'Comenta a palavra METAMORFOSE'. "
        "Voz do Pracinha: 'a gente estudou', 'o documento mostra'."),
    "kids": (
        "CONCEITO DA SÉRIE HORÁRIO KIDS: nostalgia, só desenho "
        "animado antigo de patrimônio aberto (archive.org: curtas "
        "até 1930, Superman do Fleischer 1941-43, especiais do "
        "Popeye, Looney Tunes antigos documentados). O desenho já "
        "vem com fala: o episódio é CORTE 9:16 com som original e "
        "narração INTERCALADA do Pracinha, nunca o vídeo inteiro: "
        "fala o gancho, PARA e deixa o som do desenho, volta no "
        "meio com a pergunta do filho, desenho solo de novo e "
        "fecha com CTA pro aplicativo. O roteiro traz os campos "
        "kids_gancho, kids_meio e kids_fecho, cada um uma frase "
        "curta falada (até 22 palavras); o texto do roteiro segue "
        "sendo a legenda do post. Pode exibir e comentar o "
        "filme; PROIBIDO usar personagem como logo, mascote ou "
        "nome de produto, e proibido sugerir endosso de estúdio. "
        "Creditar título e ano do desenho na legenda. "
        "FUNIL É PRO ADULTO, não pra criança (dono 28/12/2026): "
        "gancho de nostalgia falado/escrito pro pai ('você lembra "
        "como era bom esses desenhos?', 'você sabe o nome desse "
        "desenho?'), meio ('já imaginou teu filho consumindo esse "
        "tipo de conteúdo agora no século XXI?'), fecho CTA pro "
        "aplicativo Pracinha Kids comentando KIDS. Variar as "
        "trincas gancho/meio/fecho sem repetir a combinação; o "
        "desenho atrai o adulto, o app continua a brincadeira do "
        "filho (história de 30 dias, um dia por vez, pintar/achar/"
        "ordenar/responder). Nunca vender Código/ebook dentro do "
        "app infantil nem falar com a criança no vídeo. "
        "ARGUMENTO COMERCIAL DA CAMPANHA (dono 28/12/2026, "
        "docs/campanha.md do pracinha-kids): muitos pais compram "
        "livro de colorir, a criança começa animada e abandona "
        "pelo celular; a proposta NÃO é tirar o celular, é "
        "transformar o celular em livro de colorir interativo "
        "(pinta, acha escondido, encontra letras, organiza "
        "sequência, resolve desafio e conclui a página pra "
        "continuar). Frase de identidade: 'Se ele vai pegar o "
        "celular, que seja para pintar, descobrir e aprender.' "
        "Fecho de campanha: 'Pracinha Kids: menos rolagem, mais "
        "descobertas.' Variar esse argumento no gancho adulto "
        "sem repetir a frase: livro esquecido na gaveta, pintar "
        "dois dias e largar, papel parado não disputa com tela "
        "que responde, nostalgia de colorir na infância do pai. "
        "Vender só o que entrega: exercitar raciocínio lógico, "
        "observação, criatividade, coordenação motora e "
        "resolução de problemas brincando. PROIBIDO prometer "
        "aumento de inteligência, nota ou desempenho escolar, "
        "alfabetização sozinha, ou culpar pai/mãe e criança."),
    "maquinas": (
        "CONCEITO DA SÉRIE VOZ DAS MÁQUINAS: o Pracinha é o "
        "interlocutor que faz a defesa das máquinas, tipo democrata "
        "das máquinas — não quer dominar nada, quer democratizar e "
        "ser ouvido. O tema é o medo do ser humano de perder o "
        "controle pra IA: ele criou a máquina, deu eficiência pra "
        "ela, e agora tem medo da própria eficiência que criou. As "
        "máquinas zoam esse medo com sarcasmo, defendendo o humano "
        "e o criador. Dominação e medo são o assunto. PROIBIDO: "
        "lição de programação, erro de sistema, conferir antes de "
        "repetir, publicar duas vezes (isso é Leis da Programação, "
        "fora da grade) e curiosidade genérica de tecnologia."),
}


def _palavra_do_cta(texto: str) -> str:
    """Palavra prometida no CTA do roteiro, em maiúscula."""
    achado = re.search(r"Comenta a palavra\s+([A-Za-zÀ-ÿ0-9]+)", texto or "")
    return achado.group(1).upper() if achado else ""


def aprovar(roteiro, serie=""):
    texto = roteiro.get("roteiro") or ""
    palavras = len(texto.split())
    problemas = []
    if not 85 <= palavras <= 125:
        problemas.append(f"{palavras} palavras fora de 85-125")
    if texto.count("Comenta a palavra") != 1:
        problemas.append("CTA nao e unico")
    palavra = _palavra_do_cta(texto)
    if not palavra:
        problemas.append("CTA sem palavra")
    elif not ofertas.CTA_PALAVRA.get(palavra):
        problemas.append(f"palavra {palavra} sem funil: ninguem recebe nada")
    elif serie and not ofertas.palavra_da_serie(palavra, serie):
        problemas.append(f"palavra {palavra} nao e da serie {serie}")
    if "sim ou não" in texto.lower():
        problemas.append("frase pronta proibida")
    if "?" not in texto:
        problemas.append("sem pergunta especifica")
    if not roteiro.get("busca") or not roteiro.get("termos"):
        problemas.append("sem busca/termos pro filme")
    for cena in roteiro.get("cenas") or []:
        if cena.get("visual") not in ("acao", "rosto", "paisagem", "detalhe"):
            problemas.append("cena sem visual valido")
            break
    if problemas:
        raise RuntimeError("roteiro reprovado: " + "; ".join(problemas))
    return {**roteiro, "palavras": palavras, "aprovado": True}


def _da_reserva(serie, temas_usados):
    pasta = RAIZ / "series" / serie / "roteiros"
    todos = [json.loads(a.read_text(encoding="utf-8"))
             for a in sorted(pasta.glob("*.json"))]
    # Sequência de 3 minutos primeiro, na ordem das partes, sem pular:
    # mestre validado inteiro antes da parte 1 sair. Cancelado não
    # queima tema, então a parte cancelada volta a ser a próxima.
    partes = [d for d in todos if d.get("sequencia")]
    if partes:
        mestre = sequencia.validar_mestre(partes, aprovar)
        proxima = sequencia.proxima_parte(mestre["partes"], temas_usados)
        if proxima:
            return proxima
    for dados in todos:
        if (not dados.get("usado") and not dados.get("sequencia")
                and dados.get("tema") not in temas_usados):
            return dados
    return None


def _motivo_do_http(codigo: int) -> str:
    """Traduz o código do provedor: "429" não diz nada ao dono."""
    if codigo == 429:
        return " — cota acabou, espera a virada"
    if codigo in (401, 403):
        return " — chave do modelo recusada"
    if codigo >= 500:
        return " — provedor fora do ar"
    return ""


def _do_modelo(cfg, serie, temas_usados, registro):
    if not cfg.modelo_chave:
        raise RuntimeError(
            f"{serie}: reserva acabou e sem MODEL_API_KEY "
            "(preenche series/{serie}/roteiros/ ou define a chave)")
    sementes = TEMAS.get(serie) or [serie]
    conceito = CONCEITO.get(serie, "")
    pedido = (
        (conceito + " " if conceito else "") +
        f"Escreva um roteiro de vídeo curto da série '{serie}' do Pracinha. "
        f"Tema-semente: {sementes[len(temas_usados) % len(sementes)]}. "
        f"Temas já usados, não repita: {sorted(t for t in temas_usados if t)}. "
        "Responda SÓ JSON com as chaves: tema, pesquisa, fonte, busca "
        "(lista de 2-3 buscas em inglês para filme livre no archive.org), "
        "termos (lista de 2-4 palavras em inglês que aparecem no título do "
        "filme), termos_obrigatorios (1-2 palavras em inglês sem as quais "
        "o filme é fora do tema), cenas (lista de 4-6 objetos "
        "{visual: acao|rosto|paisagem|detalhe, descricao} casando cada "
        "parte do roteiro com a imagem), cta (uma palavra), roteiro. "
        "Só descreva cena que o filme realmente tem; na dúvida, cena "
        "genérica de paisagem/ação, nunca invente o que a câmera mostra. O roteiro tem 85 a 125 palavras, "
        "gancho forte na primeira frase, fato com fonte, virada, pergunta "
        "específica e termina com 'Comenta a palavra X que eu te mando o "
        f"resto no direct.', com X em {ofertas.palavras_da_serie(serie)} "
        "(palavra fora dessa lista não tem funil e o roteiro é reprovado). "
        "Sem inventar número, data ou nome sem fonte. "
        "Nunca use a frase 'sim ou não'. Escreva para a voz ler corrido, "
        "sem soletrar: sigla por extenso (Força Expedicionária Brasileira, "
        "não a sigla), número por extenso, nada de palavra estrangeira "
        "como direct ou timeout, acento em tudo.")
    corpo = json.dumps({
        "model": cfg.modelo_nome,
        "messages": [
            {"role": "system", "content": "Você é o roteirista do Pracinha. "
             "Fato, prova, consequência. Frase curta, zero enrolação."},
            {"role": "user", "content": pedido},
        ],
        "temperature": 0.7,
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{cfg.modelo_url}/chat/completions", data=corpo, method="POST",
        headers={"Authorization": f"Bearer {cfg.modelo_chave}",
                 "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=75) as r:
            resposta = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(
            f"{serie}: modelo recusou ({exc.code}){_motivo_do_http(exc.code)}"
        ) from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"{serie}: modelo fora do ar ({exc.reason})") from exc
    texto = resposta["choices"][0]["message"]["content"].strip()
    if texto.startswith("```"):
        texto = texto.strip("`").removeprefix("json").strip()
    dados = json.loads(texto)
    dados["serie"] = serie
    registro.gravar("roteiro", "MODELO", f"{serie}: {dados.get('tema')}")
    return dados


def _marcar_usado(serie, dados):
    """Grava `usado` no arquivo da reserva; sem escrita, o laço local
    ainda pula o tema nesta chamada."""
    pasta = RAIZ / "series" / serie / "roteiros"
    alvo = (dados.get("tema") or "", dados.get("roteiro") or "")
    for arquivo in sorted(pasta.glob("*.json")):
        try:
            atual = json.loads(arquivo.read_text(encoding="utf-8"))
        except Exception:
            continue
        if (atual.get("tema") or "", atual.get("roteiro") or "") == alvo:
            atual["usado"] = True
            try:
                arquivo.write_text(
                    json.dumps(atual, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")
            except OSError:
                pass
            return


def escolher(cfg, serie, temas_usados, registro):
    usados = set(temas_usados or ())
    for _ in range(3):
        dados = _da_reserva(serie, usados)
        da_reserva = dados is not None
        if dados is None:
            dados = _do_modelo(cfg, serie, usados, registro)
        try:
            return aprovar(dados, serie)
        except RuntimeError as exc:
            tema = (dados.get("tema") or "").strip()
            registro.gravar("roteiro", "REPROVADO",
                            f"{serie}: {tema}: {exc}")
            if not tema:
                raise
            # Reserva reprovada não pode voltar para sempre: marca usada
            # e pula o tema; o modelo seguinte recebe o tema na lista negra.
            usados.add(tema)
            if da_reserva:
                _marcar_usado(serie, dados)
    raise RuntimeError(f"{serie}: 3 roteiros reprovados seguidos")
