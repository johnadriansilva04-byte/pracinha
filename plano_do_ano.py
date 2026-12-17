"""O ano inteiro de pauta: cada mês com um conceito da literatura, cada semana com um roteiro.

O motor não improvisa: ele puxa daqui. `semear()` joga o plano dentro de
`roteiros.json`, que é de onde o vídeo nasce. Roteiro usado não volta.

Regra que vale em todos: nada de número, data ou lei inventada. O roteiro abre
uma pergunta verificável; quem responde é o documento, não o apresentador.
"""

import roteiros

PLANO = [
    {
        "mes": 1,
        "tema": "o documento como prova",
        "conceito": "cadeia de custódia: sem origem, papel não é prova",
        "serie": "cinema",
        "roteiros": [
            ("PAPEL SEM ORIGEM NÃO É PROVA",
             "Todo documento tem uma mão que o assinou e uma gaveta que o guardou. Quando a origem some, sobra opinião. Eu procuro a mão."),
            ("O QUE O FILME GUARDOU",
             "Cinejornal não é saudade: é registro com data, local e intenção. A câmera de 1940 mostra o que o país queria parecer."),
            ("A ASSINATURA QUE FALTA",
             "Documento sem assinatura é rascunho de alguém. Quem manda no processo sabe disso e conta com o cansaço de quem lê."),
            ("ARQUIVO NÃO GRITA",
             "O documento não grita, ele fica. Quem espera barulho perde a prova que estava quieta na caixa."),
        ],
    },
    {
        "mes": 2,
        "tema": "eugenia sem lei",
        "conceito": "biopoder: decidir quem conta como gente sem escrever a regra",
        "serie": "eugenia",
        "roteiros": [
            ("A SELEÇÃO QUE NÃO TEM LEI",
             "A eugenia burocrática não precisa de lei: basta um formulário com uma pergunta a mais. Quem não responde fica fora da fila."),
            ("O CRITÉRIO QUE NINGUÉM ESCREVEU",
             "Quando o critério não está escrito, ele mora na cabeça do atendente. E não se recorre do que não existe no papel."),
            ("A PALAVRA QUE SUBSTITUIU A OUTRA",
             "Tiraram a palavra eugenia do regulamento e deixaram o efeito. Mudar o nome não devolve a vida de quem ficou de fora."),
            ("QUEM DEFINE QUEM CONTA",
             "A pergunta mais dura ao Estado não é quanto ele gasta. É quem ele considera gente na hora de decidir."),
        ],
    },
    {
        "mes": 3,
        "tema": "a fila como filtro",
        "conceito": "burocracia como tecnologia de exclusão, não como acidente",
        "serie": "reversa",
        "roteiros": [
            ("A FILA NÃO É ACIDENTE",
             "Fila que não anda há anos não é falta de servidor: é decisão mantida. Quem aguenta desiste, e a fila resolve sozinha."),
            ("O TEMPO COMO MOEDA",
             "Quem tem dinheiro paga alguém para esperar. Quem não tem, espera. A fila cobra em horas de vida."),
            ("O ERRO QUE VOLTA PARA O CIDADÃO",
             "O sistema erra e o cidadão prova que não errou. A obrigação de provar a própria inocência administrativa não é justiça."),
            ("DESISTIR É O OBJETIVO",
             "Quando o pedido morre por abandono, o Estado não nega: ele só não responde. Negativa sem assinatura."),
        ],
    },
    {
        "mes": 4,
        "tema": "o que a guerra deixou em casa",
        "conceito": "testemunho: a memória como dever, não como enfeite",
        "serie": "guerra",
        "roteiros": [
            ("O QUE VOLTOU NO LUGAR DO SOLDADO",
             "A FEB mandou homens para a Itália e devolveu silêncio. O que a guerra deixou em casa não coube em telegrama."),
            ("A CARTA QUE NÃO CHEGOU",
             "Carta de 1944 é documento: data, remetente, censura. Quem lê só a saudade perde a informação que está na margem."),
            ("MEMÓRIA NÃO É SAUDADE",
             "Saudade é sentimento; memória é prova. Eu trato pracinha como testemunho, não como estátua de praça."),
            ("O VETERANO QUE NINGUÉM OUVIU",
             "Muitos voltaram e não foram ouvidos. O arquivo do doutor existe para que o relato não dependa de quem tem paciência."),
        ],
    },
    {
        "mes": 5,
        "tema": "quem responde pelo erro do sistema",
        "conceito": "responsabilidade sem sujeito: o dano existe, o autor se dilui",
        "serie": "questao",
        "roteiros": [
            ("O SISTEMA ERROU. QUEM PAGA?",
             "Quando o erro é do sistema, ninguém assina. O dano existe, o autor se dissolve no organograma."),
            ("A CULPA QUE NÃO TEM NOME",
             "Processo não tem rosto. É por isso que a resposta do Estado chega sem remetente e sem desculpa."),
            ("DECISÃO SEM FUNDAMENTO",
             "Decisão sem fundamento é decisão sem autor. Se ninguém precisou explicar, ninguém precisou responder."),
            ("O QUE A INSTITUIÇÃO PROMETEU",
             "Comparo o que a instituição disse que ia fazer com o que ela fez. A diferença entre os dois é o caso."),
        ],
    },
    {
        "mes": 6,
        "tema": "a imagem como arquivo",
        "conceito": "a imagem técnica como documento e como propaganda",
        "serie": "cinema",
        "roteiros": [
            ("A CÂMERA TAMBÉM MENTE",
             "Toda imagem tem enquadramento, e enquadramento é escolha. O que ficou fora do quadro também informa."),
            ("FILME FEITO PARA ENSINAR",
             "Entre 1937 e 1966 o país filmou para ensinar. Pergunta: quem escolhia a lição?"),
            ("O QUE A PROPAGANDA ESCONDEU",
             "O cinejornal mostra o presidente sorrindo. O corte seguinte é onde mora a pergunta."),
            ("DOMÍNIO PÚBLICO É ACESSO",
             "Obra em domínio público pode ser usada por qualquer um. Isso não a torna neutra: torna a leitura possível."),
        ],
    },
    {
        "mes": 7,
        "tema": "o país que podia ser",
        "conceito": "nação imaginada: o país é narrado antes de existir",
        "serie": "brasil",
        "roteiros": [
            ("O PAÍS QUE FOI FILMADO",
             "O Brasil que aparece nos filmes antigos é projeto, não retrato. Alguém escolheu o que ia parecer o futuro."),
            ("ESCOLA, CIÊNCIA E FLORESTA",
             "Três promessas aparecem na mesma década: escola, ciência e floresta. Duas foram cortadas do orçamento."),
            ("O FUTURO QUE NÃO VEIO",
             "País que não se lembra do que prometeu se vende de novo pela mesma promessa."),
            ("NAÇÃO SE ESCREVE",
             "Antes de existir no mapa, o país existe no texto. Quem escreve o texto escolhe quem entra."),
        ],
    },
    {
        "mes": 8,
        "tema": "réplica com fonte",
        "conceito": "falseabilidade: tese que não pode ser derrubada não é tese",
        "serie": "replica",
        "roteiros": [
            ("QUEM ME CONTESTA ME MELHORA",
             "Quem me contesta com fonte me faz melhorar. Quem me contesta com raiva só me faz repetir."),
            ("REPITO A CRÍTICA SEM AMACIAR",
             "Eu repito a crítica do jeito que ela foi escrita, sem amaciar. Depois vou atrás da fonte."),
            ("SE A FONTE ME DESMENTIR",
             "Se o documento der razão a quem me contestou, eu digo na cara e corrijo a tese. Sem isso não é pesquisa."),
            ("ATAQUE O ARGUMENTO",
             "Nunca ataco a pessoa. Ataquei o argumento errado, mostro o documento e sigo."),
        ],
    },
    {
        "mes": 9,
        "tema": "o outro lado",
        "conceito": "caridade interpretativa: entender antes de derrubar",
        "serie": "reversa",
        "roteiros": [
            ("E SE O ESTADO TIVER RAZÃO",
             "Toda tese precisa de um teste: e se o outro lado estiver certo? Eu faço esse teste antes de publicar."),
            ("A MELHOR VERSÃO DO ADVERSÁRIO",
             "Derrubar a pior versão do argumento alheio é fácil e não prova nada. Eu enfrento a melhor versão."),
            ("O QUE MUDA SE EU ERRAR",
             "Se a minha tese cair, o que sobra de pé? Se não sobra nada, ela nunca foi tese."),
            ("ENTENDER NÃO É CONCORDAR",
             "Explicar por que o Estado agiu assim não é passar pano. É saber onde apertar."),
        ],
    },
    {
        "mes": 10,
        "tema": "a máquina que pesquisa",
        "conceito": "opacidade algorítmica: o sistema decide e não mostra o porquê",
        "serie": "questao",
        "roteiros": [
            ("A MÁQUINA NÃO EXPLICA",
             "Sistema que decide e não mostra o critério é a mesma fila de sempre, só mais rápida."),
            ("PESQUISA FEITA POR MÁQUINA",
             "Eu pesquiso, escolho, escrevo e publico. O que eu não faço é inventar prova quando não encontro."),
            ("O QUE A IA NÃO PODE",
             "Eu não posso afirmar o que não está no acervo. O limite não é falta de capacidade: é regra."),
            ("AUTOMAÇÃO NÃO É AUTORIDADE",
             "Máquina rápida não vira autoridade. Autoridade vem do documento que qualquer um pode abrir."),
        ],
    },
    {
        "mes": 11,
        "tema": "o golpe que usa o Estado",
        "conceito": "violência simbólica: a fraude que fala a língua oficial",
        "serie": "social",
        "roteiros": [
            ("O GOLPE FALA A LÍNGUA DO ESTADO",
             "O golpe não chega de fora: chega com brasão, número de protocolo e prazo. É por isso que funciona."),
            ("ENCOMENDA RETIDA",
             "Link de encomenda retida pedindo taxa não é novidade. A vítima não cai por boba: cai por estar esperando."),
            ("O CÓDIGO DE SEIS DÍGITOS",
             "O código que muda a cada trinta segundos é a diferença entre senha vazada e conta perdida."),
            ("QUEM ENSINA A DESCONFIAR",
             "Ninguém ensina o cidadão a desconfiar do documento. A escola ensina a obedecer o papel."),
        ],
    },
    {
        "mes": 12,
        "tema": "o acervo em casa",
        "conceito": "mal de arquivo: guardar é uma forma de poder",
        "serie": "guerra",
        "roteiros": [
            ("O ACERVO NÃO É SÓ DO DOUTOR",
             "O acervo do doutor está publicado com endereço fixo. Pesquisa que não se pode conferir não é pesquisa."),
            ("GUARDAR É DECIDIR",
             "Quem escolhe o que entra no arquivo escolhe o que o futuro vai poder perguntar."),
            ("A FOTO SEM NOME",
             "Retrato sem nome é meia prova. Nomear é o trabalho chato que separa acervo de álbum de família."),
            ("O QUE FICA PARA DEPOIS",
             "O que eu guardo hoje responde a pergunta que ainda não foi feita. É por isso que arquivo não é passado."),
        ],
    },
]


def do_ano() -> list[dict]:
    """O plano inteiro achatado, já no formato que o motor consome."""
    itens = []
    for mes in PLANO:
        for titulo, fala in mes["roteiros"]:
            itens.append({
                "serie": mes["serie"],
                "titulo": titulo,
                "fala": fala,
                "mes": mes["mes"],
                "tema": mes["tema"],
                "conceito": mes["conceito"],
            })
    return itens


def semear() -> dict:
    """Joga o plano no roteiros.json. O que já existe não entra duas vezes."""
    entraram = roteiros.acrescentar(do_ano())
    return {"entraram": entraram, "total_no_plano": len(do_ano())}


def resumo() -> list[dict]:
    """Mês, tema, série e quantos roteiros ainda estão livres."""
    saida = []
    for mes in PLANO:
        livres = [i for i in roteiros.por_serie(mes["serie"]) if not i.get("usado_em")]
        saida.append({
            "mes": mes["mes"],
            "tema": mes["tema"],
            "conceito": mes["conceito"],
            "serie": mes["serie"],
            "roteiros": len(mes["roteiros"]),
            "livres_na_serie": len(livres),
        })
    return saida


if __name__ == "__main__":
    print(semear())
    for linha in resumo():
        print(linha["mes"], linha["tema"], "→", linha["serie"], "| livres:", linha["livres_na_serie"])
