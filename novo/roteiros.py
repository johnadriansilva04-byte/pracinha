"""Pesquisador/roteirista: tema primeiro, roteiro aprovado antes do filme.

Reserva guardada em series/<serie>/roteiros/. Acabou a reserva, o
modelo das variáveis existentes (MODEL_API_KEY/LLM_*) escreve um novo
a partir dos temas-semente da série. Roteiro reprovado não segue.
"""
import json
import urllib.request

from .config import RAIZ

TEMAS = {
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
    "maquinas": ["máquina defendendo o humano que a criou",
                 "formulário que não pensa contra máquina que confere",
                 "identidade própria do Pracinha na internet"],
}


def aprovar(roteiro):
    texto = roteiro.get("roteiro") or ""
    palavras = len(texto.split())
    problemas = []
    if not 85 <= palavras <= 125:
        problemas.append(f"{palavras} palavras fora de 85-125")
    if texto.count("Comenta a palavra") != 1:
        problemas.append("CTA nao e unico")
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
    for arquivo in sorted(pasta.glob("*.json")):
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        if not dados.get("usado") and dados.get("tema") not in temas_usados:
            return dados
    return None


def _do_modelo(cfg, serie, temas_usados, registro):
    if not cfg.modelo_chave:
        raise RuntimeError(f"{serie}: reserva acabou e MODEL_API_KEY ausente")
    sementes = TEMAS.get(serie) or [serie]
    pedido = (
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
        "resto no direct.' Sem inventar número, data ou nome sem fonte. "
        "Nunca use a frase 'sim ou não'.")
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
    with urllib.request.urlopen(req, timeout=75) as r:
        resposta = json.loads(r.read().decode("utf-8"))
    texto = resposta["choices"][0]["message"]["content"].strip()
    if texto.startswith("```"):
        texto = texto.strip("`").removeprefix("json").strip()
    dados = json.loads(texto)
    dados["serie"] = serie
    registro.gravar("roteiro", "MODELO", f"{serie}: {dados.get('tema')}")
    return dados


def escolher(cfg, serie, temas_usados, registro):
    dados = _da_reserva(serie, temas_usados)
    if dados is None:
        dados = _do_modelo(cfg, serie, temas_usados, registro)
    return aprovar(dados)
