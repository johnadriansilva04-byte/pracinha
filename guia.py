"""Guia gratuito de cada série: o que a pessoa recebe quando comenta a palavra.

O PDF é montado aqui mesmo, sem serviço externo, e fica pronto na pasta guias/.
Todo guia termina igual: explica o Método Pracinha e chama para a fila do beta.
"""

import os
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A5
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Table,
    TableStyle,
    BaseDocTemplate,
    Frame,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
)

FONTES = Path(__file__).with_name("assets") / "fontes"
PASTA = Path(__file__).with_name("guias")

FUNDO = colors.HexColor("#0b1012")
OURO = colors.HexColor("#c9a227")
OSSO = colors.HexColor("#f2ece0")
CINZA = colors.HexColor("#8ba19b")
LINHA = colors.HexColor("#243033")

LIBERA = os.environ.get("GUIA_LIBERA", "4 de maio")
INSTAGRAM = os.environ.get("INSTAGRAM_ARROBA", "el_john_john04")

GUIAS = {
    "maquinas": {
        "titulo": "O que a máquina responde",
        "linha": "como conferir uma resposta de IA antes de acreditar",
        "abertura": (
            "Toda resposta de máquina parece confiante, inclusive quando está errada. Este guia "
            "ensina a conferir o que ela diz em quatro passos simples, sem precisar de programa "
            "nenhum: pedir a fonte, olhar a data, separar o que é fato do que é opinião e testar "
            "o mesmo pedido de outro jeito."
        ),
        "secoes": [
            ("Peça a fonte antes do resto", [
                "Se a resposta não diz de onde tirou o dado, o dado não vale. Peça o documento, "
                "o nome do órgão, a data da publicação. Quando a máquina inventa, ela inventa "
                "justamente a fonte: um relatório que não existe, uma lei sem número.",
                "Regra prática: sem fonte nomeada, trate a frase como opinião, não como informação.",
            ]),
            ("Olhe a data de tudo", [
                "Modelo de linguagem repete texto velho com cara de novo. Confira se o número é "
                "deste ano, se a lei ainda está em vigor, se a pessoa ainda ocupa o cargo. "
                "Uma data errada derruba a conclusão inteira.",
            ]),
            ("Separe fato de opinião", [
                "A mesma frase pode misturar os dois. Marque o que dá para provar com documento e "
                "o que é leitura de quem escreveu. O que sobra depois da marcação é o que você "
                "pode repetir sem risco.",
            ]),
            ("Teste pelo outro lado", [
                "Faça a mesma pergunta pedindo o contrário. Se a máquina concordar com as duas "
                "versões, ela não está analisando: está agradando. Aí o dado não serve.",
            ]),
        ],
        "fecho": (
            "Máquina boa é a que passa no teste, não a que responde bonito. Faça a conferência "
            "sempre, e você usa a ferramenta sem ser usado por ela."
        ),
    },
    "cinema": {
        "titulo": "A História do Cinema no Brasil",
        "linha": "do cinejornal ao celular na mão",
        "abertura": (
            "O Brasil viu cinema antes de quase todo mundo. E fez cinema quase todo dia, "
            "quase sempre sem dinheiro, quase sempre perdendo o que fez. Este guia conta essa "
            "história em ordem, para você entender por que um país que inventou tanta imagem "
            "guarda tão pouco dela."
        ),
        "secoes": [
            ("A máquina chega", [
                "Em 1896 o cinematógrafo dos irmãos Lumière já rodava em Paris e, no ano seguinte, "
                "aparecia em sessões no Rio de Janeiro. A cidade tinha luz elétrica, teatro e "
                "público pagante: o cinema entrou pela porta da diversão, não pela da técnica.",
                "Os primeiros filmes brasileiros são curtos e documentais: uma vista de baía, um "
                "desfile, um trecho de rua. A câmera ainda não contava história — ela provava que "
                "a cidade existia.",
            ]),
            ("A belle époque e os filmes cantados", [
                "Entre 1908 e 1912 o Rio produziu filmes em ritmo industrial, com casas de exibição "
                "próprias. Eram os filmes cantados: a cópia vinha muda e um cantor, atrás da tela, "
                "dublava os personagens ao vivo.",
                "Foi a primeira vez que o Brasil fez cinema de verdade e a primeira vez que quase "
                "tudo se perdeu: o material era inflamável, o armazenamento era caro e ninguém "
                "achava que aquilo fosse patrimônio.",
            ]),
            ("Cinejornal, chanchada e o Estado", [
                "Nos anos 1930 o cinema virou assunto de governo. O cinejornal entrava antes do "
                "filme para explicar o país para o país. No mesmo período nasce a Atlântida, no Rio, "
                "e a chanchada leva o povo à sala com música, humor e crítica embutida.",
                "A fórmula era simples: comédia popular, trilha cantável, produção barata. Deu "
                "certo enquanto o mercado era interno. Quando a televisão chega, o modelo quebra.",
            ]),
            ("Vera Cruz e a ambição paulista", [
                "No fim dos anos 1940, São Paulo tenta fazer cinema como se fazia em Hollywood: "
                "estúdio grande, contrato de técnico, padrão de luz. O Cangaceiro ganha prêmio em "
                "Cannes em 1953 e o país descobre que sabe fazer filme bonito.",
                "O estúdio fecha poucos anos depois. A lição que ficou: técnica sem distribuição "
                "não sustenta uma indústria.",
            ]),
            ("Cinema Novo: a câmera na mão e a ideia na cabeça", [
                "Nos anos 1960 uma geração decide filmar o país que o cinejornal escondia: o sertão, "
                "a favela, o analfabeto, o trabalhador. É o Cinema Novo, com Glauber Rocha, Nelson "
                "Pereira dos Santos e outros nomes que filmaram com quase nada.",
                "Esses filmes foram pouco vistos no Brasil e muito vistos fora. O país exportou "
                "prestígio e importou dificuldade: censura, falta de verba, distribuição fechada.",
            ]),
            ("Embrafilme, o bolo e o corte", [
                "Entre 1969 e 1990 o Estado financia, distribui e exibe. O cinema brasileiro chega a "
                "ocupar fatia relevante das salas. Em 1990 a Embrafilme é extinta e a produção "
                "praticamente para.",
                "É o intervalo mais duro: uma geração inteira de técnicos fica sem set. O que "
                "sobrevive é o arquivo — e parte dele também se perdeu por falta de quem cuidasse.",
            ]),
            ("A retomada e o mundo", [
                "A partir de 1995 o cinema brasileiro volta, primeiro com comédia urbana, depois com "
                "filme de festival, depois com bilheteria. Central do Brasil e Cidade de Deus "
                "colocam o país na conversa internacional outra vez.",
                "A diferença em relação aos ciclos anteriores é a lei de incentivo: o dinheiro passa "
                "a vir de renúncia fiscal, e o filme passa a depender de projeto aprovado, não só de "
                "vontade de filmar.",
            ]),
            ("O arquivo e o celular", [
                "Hoje qualquer pessoa filma em alta definição no bolso. Ao mesmo tempo, o acervo "
                "antigo continua em risco: película que exige sala climatizada, digitalização cara, "
                "arquivo público com verba curta.",
                "É essa a ironia que a série ARQUIVO explora: nunca se produziu tanta imagem e "
                "nunca foi tão fácil perder o que já foi produzido. Guardar virou ato político.",
            ]),
        ],
    },
    "brasil": {
        "titulo": "A História do Brasil em Oito Viradas",
        "linha": "o país que muda de régua sem mudar de fila",
        "abertura": (
            "O Brasil não muda por reforma: muda por virada. Um dia a regra é uma, no outro é "
            "outra, e quem estava na fila descobre que a fila mudou de lugar. Este guia percorre "
            "oito dessas viradas para mostrar o que fica igual depois de cada uma."
        ),
        "secoes": [
            ("1500 a 1530: o reconhecimento", [
                "A chegada europeia não começa com povoamento, começa com extração. Pau-brasil, "
                "escambo, feitoria na praia: um país que serve de entreposto.",
                "A virada vem com o risco de perder a terra para outra coroa. Aí o Portugal "
                "povoa — e povoa com sesmaria, escravidão e monocultura, o tripé que organiza "
                "a vida econômica por três séculos.",
            ]),
            ("1530 a 1580: capitanias e engenho", [
                "O território é dividido em faixas doadas a donatários. Só duas prosperam. O "
                "modelo que funciona é o engenho de açúcar no Nordeste, com trabalho escravizado "
                "e mercado externo.",
                "Em 1549 chega o governo-geral: a colônia ganha centro administrativo, e o "
                "documento passa a ser a tecnologia de controle. Cadastro, sesmaria, registro "
                "de sesmaria: quem não está no livro não existe.",
            ]),
            ("1580 a 1640: a união das coroas", [
                "Espanha e Portugal passam a ter o mesmo rei. O Brasil ganha fronteira para o "
                "oeste, entra no comércio de prata pelo Prata e sofre invasão holandesa no "
                "Nordeste.",
                "Quando a união acaba, o mapa já é outro: o país cresceu para dentro sem "
                "planejar, empurrando o limite com bandeira, missão e gado.",
            ]),
            ("1808 a 1822: a corte muda de lado", [
                "A família real atravessa o Atlântico e o Brasil deixa de ser colônia para ser "
                "sede. Abrem-se portos, criam-se escola, imprensa, banco.",
                "A independência de 1822 não rompe a estrutura: mantém monarquia, escravidão e "
                "grande propriedade. Muda a bandeira, não a fila.",
            ]),
            ("1888 a 1889: dois anos que trocam tudo", [
                "A abolição termina com o trabalho escravizado sem dar terra, escola ou registro "
                "a quem saiu dele. No ano seguinte cai a monarquia e nasce a república dos "
                "proprietários.",
                "É a virada mais mal resolvida da história brasileira: liberdade sem documento "
                "virou liberdade sem direito. A exclusão sai da senzala e entra no cartório.",
            ]),
            ("1930 a 1945: o Estado que fabrica o povo", [
                "Getúlio sobe, centraliza, cria ministério, lei trabalhista, rádio estatal, "
                "cinejornal obrigatório. O Estado passa a produzir a imagem do país.",
                "Em 1937 o golpe fecha o Congresso e instala o Estado Novo. É o período em que "
                "a máquina pública cresce mais rápido do que a cidadania que deveria atender.",
            ]),
            ("1964 a 1988: ditadura e a régua nova", [
                "O golpe de 1964 troca o projeto de país: concentração de renda, obra faraônica, "
                "censura. Ao mesmo tempo, o Estado aprofunda a burocracia e o cadastro.",
                "A constituição de 1988 vira a régua atual: direito escrito, largo, generoso. "
                "O problema deixa de ser a falta de lei e passa a ser a distância entre a lei e "
                "o balcão.",
            ]),
            ("1988 até hoje: o país do documento", [
                "Saúde, assistência, previdência, identificação: tudo passa a depender de "
                "cadastro. Quem não tem documento não acessa o direito que a lei garante.",
                "Aí nasce o tema que a pesquisa do Pracinha persegue: a exclusão civil não "
                "precisa de lei injusta. Basta um sistema que não reconhece a pessoa.",
            ]),
        ],
    },
    "guerra": {
        "titulo": "A FEB na Itália",
        "linha": "o Brasil que foi à guerra e voltou sem ser chamado de herói",
        "abertura": (
            "Entre 1944 e 1945 o Brasil mandou mais de vinte mil pessoas para a Itália. Elas "
            "voltaram para um país que não tinha pensão pronta, nem hospital, nem registro. "
            "Este guia conta a campanha e o depois dela."
        ),
        "secoes": [
            ("Por que o Brasil entrou", [
                "Em 1942 submarinos do Eixo afundam navios mercantes brasileiros na costa, com "
                "mortos a bordo. A comoção popular força a ruptura, e o país declara guerra.",
                "Entrar na guerra era também escolher lado econômico: alinhar-se aos Aliados "
                "garantia acesso a financiamento e a base no Nordeste.",
            ]),
            ("A força que ninguém tinha", [
                "Em 1943 é criada a Força Expedicionária Brasileira. Faltava tudo: fuzil, "
                "uniforme, instrução de inverno, transporte. O treinamento acontece às pressas, "
                "muito dele já em território italiano.",
                "A FEB é a única força latino-americana a combater na Europa com divisão própria. "
                "Isso custou caro em logística e em vida.",
            ]),
            ("Monte Castelo", [
                "No fim de 1944 a FEB assume setor na linha gótica, na Toscana. Monte Castelo "
                "resistiu a várias tentativas até ser tomado no início de 1945, com apoio de "
                "artilharia e de tropa americana.",
                "O episódio virou símbolo porque foi duro e porque foi televisionado pelo "
                "cinejornal: pela primeira vez o brasileiro comum via o pracinha na tela.",
            ]),
            ("Castelnuovo, Montese e o fim", [
                "Na ofensiva de abril de 1945 a FEB toma Castelnuovo e Montese e faz milhares de "
                "prisioneiros. A resistência alemã na Itália colapsa.",
                "A guerra na Itália termina em 2 de maio de 1945. Muitos pracinhas só souberam "
                "dias depois, no acampamento.",
            ]),
            ("A volta", [
                "O retorno começa em julho de 1945. Não houve desfile de vitória como o de "
                "outros países: o governo que mandou a tropa não queria herói com nome.",
                "Cerca de 25 mil brasileiros serviram na Itália. Quase quinhentos morreram em "
                "combate ou por acidente; milhares voltaram doentes, muitos com transtorno que "
                "não tinha nome na época.",
            ]),
            ("O que a guerra deixou em casa", [
                "Pensão, assistência médica e reconhecimento chegaram por decreto e por briga. "
                "Muitos veteranos passaram anos com documento errado, posto errado, benefício "
                "negado.",
                "É esse o fio da série TRINCHEIRA: a guerra não termina na assinatura da paz. "
                "Ela continua dentro da fila do INSS e do balcão do cartório.",
            ]),
        ],
    },
    "eugenia": {
        "titulo": "Eugenia Burocrática",
        "linha": "como se seleciona gente sem escrever a palavra seleção",
        "abertura": (
            "Eugenia não morreu com o fim da guerra. Ela trocou de roupa: saiu do discurso "
            "científico e entrou no formulário. Este guia mostra o caminho do conceito até o "
            "balcão."
        ),
        "secoes": [
            ("O que a palavra queria dizer", [
                "O termo é cunhado no fim do século XIX para falar de melhoria hereditária da "
                "população. Nasce como projeto científico e vira política pública em vários "
                "países, inclusive no Brasil.",
                "A ideia central é sempre a mesma: algumas vidas valem mais que outras, e o "
                "Estado deve agir para que as menos valiosas não se multipliquem.",
            ]),
            ("A versão brasileira", [
                "Aqui o discurso se mistura com higiene, saneamento e imigração. A tese do "
                "branqueamento aparece na propaganda oficial de colonização e no incentivo "
                "explícito a certas origens.",
                "O resultado não é lei única e escancarada: é um conjunto de normas técnicas, "
                "critérios médicos e restrições de entrada que, juntas, produzem seleção.",
            ]),
            ("O laboratório do hospício", [
                "Instituições de saúde mental e de assistência usam critério de “capacidade” para "
                "internar, esterilizar e excluir do convívio. Quem não se encaixa no padrão "
                "recebe diagnóstico, não direito.",
                "Esse é o ponto que a pesquisa do Pracinha insiste: a violência não está só no "
                "ato. Está no papel que autoriza o ato.",
            ]),
            ("O que sobra depois", [
                "A palavra sai de moda, o procedimento fica. Perícia, laudo, cadastro, "
                "incapacidade civil: o vocabulário muda e a função de separar continua.",
                "Chamar isso de eugenia burocrática é reconhecer a continuidade sem precisar "
                "provar intenção individual de ninguém.",
            ]),
            ("Por que isso importa hoje", [
                "Toda vez que um sistema decide quem é “apto”, quem é “dependente”, quem "
                "precisa de “curador”, ele repete a pergunta eugênica em linguagem técnica.",
                "A diferença é que hoje existe documento, processo e possibilidade de recurso. "
                "É aí que a pesquisa entra: usar o próprio procedimento para desmontar o "
                "critério.",
            ]),
        ],
    },
    "social": {
        "titulo": "Engenharia Social",
        "linha": "como o poder convence sem precisar de força",
        "abertura": (
            "Ninguém precisa apontar arma para fazer alguém desistir de um direito. Basta "
            "uma fila, um carimbo e uma frase dita com segurança. Este guia mostra os "
            "mecanismos."
        ),
        "secoes": [
            ("Autoridade emprestada", [
                "Uniforme, cargo, sala, papel timbrado: o cérebro aceita a informação pela "
                "embalagem. Experimentos clássicos de psicologia social mostram que a obediência "
                "à autoridade cresce muito quando ela parece legítima.",
                "No balcão público a autoridade é o sistema na tela. Se o sistema diz não, o "
                "atendente não discute — e a pessoa também não.",
            ]),
            ("Escassez e urgência", [
                "Prazo curto, vaga limitada, “último dia”: a pressa desliga a checagem. Quem "
                "está com medo de perder aceita o que não entendeu.",
                "Golpe usa isso. Serviço público também usa, sem má intenção, só por desenho de "
                "processo: prazo que ninguém explica vira pressão que ninguém questiona.",
            ]),
            ("Reciprocidade e dívida", [
                "Dar algo antes de pedir aumenta a chance de sim. No atendimento isso aparece "
                "como favor, “deixa que eu vejo”, “volta amanhã que eu te ajudo”.",
                "A dívida moral criada pelo favor é o que impede a pessoa de exigir protocolo, "
                "registro e prazo.",
            ]),
            ("Prova social", [
                "Se todo mundo está na fila, a fila parece natural. Se ninguém reclama, o "
                "problema parece individual.",
                "Quebrar isso é simples e barato: número, protocolo e nome. Quando a pessoa vê "
                "que o caso dela tem número, ela deixa de achar que o problema é ela.",
            ]),
            ("O golpe que não parece golpe", [
                "O mais eficiente não pede dinheiro: pede confiança. Pede documento, pede "
                "assinatura, pede “só uma procuração”.",
                "A defesa é a mesma da série GOLPE: entender o mecanismo antes de assinar. "
                "Quem entende o passo, não dança a música.",
            ]),
        ],
    },
    "questao": {
        "titulo": "O Custo do Documento que Falta",
        "linha": "o que a exclusão civil cobra de quem tem direito",
        "abertura": (
            "Direito escrito no papel e direito que chega na mão são duas coisas diferentes. "
            "Este guia trata da distância entre os dois — e de quem paga a conta."
        ),
        "secoes": [
            ("O que é exclusão civil", [
                "Exclusão civil é ficar fora do sistema que reconhece a pessoa: sem registro, "
                "sem cadastro, sem histórico, sem acesso ao benefício que a lei garante.",
                "Não é ilegalidade do Estado. É funcionamento normal de um sistema que exige "
                "documento para provar existência.",
            ]),
            ("Como se produz", [
                "Três caminhos comuns: o dado que nunca foi criado (nascimento não registrado), "
                "o dado que se perdeu (arquivo que queimou) e o dado que não conversa (dois "
                "sistemas que não se falam).",
                "Em todos os três a pessoa tem razão e não consegue provar. Provar vira o "
                "trabalho da vida.",
            ]),
            ("O tempo como imposto", [
                "Fila, retrabalho, viagem, dia perdido: o custo não é só dinheiro, é tempo. "
                "Quem tem emprego formal perde menos; quem trabalha por dia perde tudo.",
                "É por isso que a exclusão civil é silenciosa: ela não aparece em estatística de "
                "crime nem de desemprego. Aparece em história contada no balcão.",
            ]),
            ("O que a pesquisa mede", [
                "A pesquisa do Pracinha parte de documento, processo e caso concreto: o que foi "
                "pedido, o que foi negado, com qual fundamento.",
                "Método simples: cada negativa é lida como texto. Se o fundamento não existe na "
                "lei, o problema não é o cidadão.",
            ]),
            ("O caminho de saída", [
                "Sempre existe procedimento: pedido escrito, protocolo, prazo, recurso, "
                "ouvidoria, justiça. O difícil não é a regra — é saber que ela existe.",
                "Este guia é sobre isso: transformar a raiva em pedido com número.",
            ]),
        ],
    },
    "reversa": {
        "titulo": "Engenharia Reversa do Processo",
        "linha": "como desmontar uma decisão lendo o que ela não diz",
        "abertura": (
            "Todo processo administrativo tem uma lógica interna. Quem entende a lógica "
            "consegue prever a resposta e, às vezes, virar o jogo. Este guia ensina a ler."
        ),
        "secoes": [
            ("Comece pelo fim", [
                "A última página diz o que foi decidido. A primeira diz o que foi pedido. A "
                "distância entre as duas é o processo.",
                "Leia a decisão antes de ler o resto: você precisa saber o que está tentando "
                "derrubar.",
            ]),
            ("Ache o fundamento", [
                "Toda negativa cita alguma coisa: lei, instrução, portaria, “sistema”. Marque "
                "cada citação e vá atrás do texto.",
                "Se o texto citado não diz o que a decisão diz que ele diz, você achou o ponto "
                "de virada.",
            ]),
            ("Separe fato de opinião", [
                "O processo mistura os dois de propósito. “Não compareceu” é fato; "
                "“não demonstrou interesse” é opinião.",
                "Contestar opinião é difícil. Contestar fato é fácil: basta documento.",
            ]),
            ("Prazos e silêncio", [
                "Prazo existe para os dois lados. Quando o órgão passa do prazo, o silêncio "
                "dele vira argumento seu.",
                "Registre data de entrada, data de resposta e data de cada pedido. Sem data, "
                "não há atraso — e sem atraso, não há pressão.",
            ]),
            ("Escreva como quem vai ser lido por um terceiro", [
                "Quem decide no balcão não quer problema. Um pedido claro, com fato, documento "
                "e pedido específico, é mais fácil de deferir do que de negar.",
                "Essa é a técnica da série CAIXA: não gritar, encurralar com clareza.",
            ]),
        ],
    },
    "replica": {
        "titulo": "Réplica com Fonte",
        "linha": "como contestar sem perder a razão na forma",
        "abertura": (
            "Ser contestado é normal. Responder mal é o que estraga. Este guia é o método de "
            "réplica que a pesquisa usa quando alguém diz que o dado está errado."
        ),
        "secoes": [
            ("Aceite o que é verdade", [
                "Se a crítica tem um ponto certo, comece por ele. Quem admite o erro pequeno "
                "ganha crédito para o argumento grande.",
                "Negar tudo de uma vez é o jeito mais rápido de perder a conversa.",
            ]),
            ("Separe o que foi dito do que foi entendido", [
                "Boa parte da briga é desentendimento. Repita o que você entendeu da crítica e "
                "peça confirmação.",
                "Isso não é jogo: é o que evita responder a uma acusação que ninguém fez.",
            ]),
            ("Traga o documento", [
                "Opinião contra opinião não resolve. Documento contra opinião resolve.",
                "Cite a fonte, o ano e onde ela está guardada. Se não puder citar, diga que não "
                "pode — e não afirme.",
            ]),
            ("Feche com pergunta", [
                "Terminar com pergunta mantém a porta aberta e transfere o ônus da prova para "
                "quem contestou.",
                "Quem tem fonte responde. Quem não tem, sai da conversa — e o público vê.",
            ]),
        ],
    },
}

FECHO = (
    "Toda série termina no mesmo lugar: o Método Pracinha. Um jeito de transformar "
    "pesquisa em vídeo, vídeo em conversa e conversa em venda — sem depender de aparecer, "
    "sem estúdio, sem equipe."
)


def _fontes() -> tuple[str, str]:
    normal, negrito = "Helvetica", "Helvetica-Bold"
    if (FONTES / "DejaVuSerif.ttf").exists() and (FONTES / "DejaVuSerif-Bold.ttf").exists():
        pdfmetrics.registerFont(TTFont("GuiaSerif", str(FONTES / "DejaVuSerif.ttf")))
        pdfmetrics.registerFont(TTFont("GuiaSerifBold", str(FONTES / "DejaVuSerif-Bold.ttf")))
        normal, negrito = "GuiaSerif", "GuiaSerifBold"
    return normal, negrito


def _estilos(normal: str, negrito: str) -> dict[str, ParagraphStyle]:
    return {
        "corpo": ParagraphStyle(
            "corpo", fontName=normal, fontSize=9.6, leading=14.6,
            textColor=colors.HexColor("#1b2224"), alignment=TA_JUSTIFY, spaceAfter=6,
        ),
        "titulo_secao": ParagraphStyle(
            "titulo_secao", fontName=negrito, fontSize=11.5, leading=14,
            textColor=colors.HexColor("#8a6d12"), spaceBefore=10, spaceAfter=5,
        ),
        "abertura": ParagraphStyle(
            "abertura", fontName=normal, fontSize=10, leading=15.5,
            textColor=colors.HexColor("#33403f"), alignment=TA_LEFT, spaceAfter=10,
        ),
        "credito": ParagraphStyle(
            "credito", fontName=normal, fontSize=7.6, leading=10,
            textColor=colors.HexColor("#6c7b78"), alignment=TA_LEFT,
        ),
        "chamada": ParagraphStyle(
            "chamada", fontName=negrito, fontSize=12, leading=15,
            textColor=colors.HexColor("#0b1012"), alignment=TA_LEFT, spaceAfter=8,
        ),
        "chamada_corpo": ParagraphStyle(
            "chamada_corpo", fontName=normal, fontSize=9.4, leading=14,
            textColor=colors.HexColor("#1b2224"), alignment=TA_LEFT, spaceAfter=6,
        ),
    }


def _capa(tela, doc) -> None:
    largura, altura = A5
    tela.saveState()
    tela.setFillColor(FUNDO)
    tela.rect(0, 0, largura, altura, stroke=0, fill=1)
    tela.setFillColor(OURO)
    tela.rect(18 * mm, altura - 46 * mm, 22 * mm, 1.6, stroke=0, fill=1)
    tela.setFillColor(CINZA)
    tela.setFont("GuiaSerif", 7.4)
    tela.drawString(18 * mm, altura - 40 * mm, "MÉTODO PRACINHA · GUIA GRATUITO")
    guia = doc.guia
    tela.setFillColor(OSSO)
    tela.setFont("GuiaSerifBold", 21)
    y = altura - 70 * mm
    for linha in _quebrar(guia["titulo"], tela, "GuiaSerifBold", 21, largura - 36 * mm):
        tela.drawString(18 * mm, y, linha)
        y -= 9.5 * mm
    tela.setFillColor(OURO)
    tela.setFont("GuiaSerif", 10.5)
    y -= 3 * mm
    for linha in _quebrar(guia["linha"], tela, "GuiaSerif", 10.5, largura - 36 * mm):
        tela.drawString(18 * mm, y, linha)
        y -= 6 * mm
    tela.setFillColor(CINZA)
    tela.setFont("GuiaSerif", 7.2)
    tela.drawString(18 * mm, 20 * mm, "John A. · pesquisa 0009-0003-6984-8720")
    tela.drawRightString(largura - 18 * mm, 20 * mm, "pracinha")
    tela.restoreState()


def _rodape(tela, doc) -> None:
    largura, altura = A5
    tela.saveState()
    tela.setStrokeColor(LINHA)
    tela.setLineWidth(0.4)
    tela.line(18 * mm, 16 * mm, largura - 18 * mm, 16 * mm)
    tela.setFillColor(CINZA)
    tela.setFont("GuiaSerif", 7)
    tela.drawString(18 * mm, 11 * mm, "Método Pracinha · guia gratuito")
    tela.drawRightString(largura - 18 * mm, 11 * mm, f"{doc.page - 1}")
    tela.restoreState()


def _quebrar(texto: str, tela, fonte: str, tamanho: int, largura: float) -> list[str]:
    palavras, linhas, atual = texto.split(), [], ""
    for palavra in palavras:
        teste = f"{atual} {palavra}".strip()
        if tela.stringWidth(teste, fonte, tamanho) <= largura:
            atual = teste
        else:
            linhas.append(atual)
            atual = palavra
    if atual:
        linhas.append(atual)
    return linhas


CAPITULO = [
    ("O que é", [
        "O Pracinha é uma sentinela de pesquisa autônoma. Ele fica de guarda no lugar de uma "
        "equipe: vigia as fontes, guarda o que importa, transforma em conteúdo e responde quem "
        "chega. Você não precisa estar junto — ele trabalha no seu computador, com o seu "
        "perfil, e te avisa no seu Telegram, inclusive quando você está dormindo. O Telegram "
        "é a sua linha direta com ele: você manda ordem e ele responde a você, com botão. "
        "Quem chega de fora é atendido no Instagram, não no seu chat.",
        "Não é chatbot. Chatbot espera pergunta. O Pracinha tem rotina: acorda, pesquisa, "
        "escreve, grava, publica, atende e anota o que aconteceu. Quando algo dá errado, ele "
        "avisa em vez de fingir que deu certo.",
    ]),
    ("O que ele faz sozinho", [
        "Pesquisa e guarda a fonte, com o link e o trecho que sustenta cada afirmação. Sem "
        "fonte, não vira vídeo.",
        "Escreve o roteiro em série fechada: dez episódios de trinta segundos por roteiro, um "
        "por dia, sem repetir título.",
        "Monta o vídeo: locução, capa, legenda e corte. Sai pronto para publicar.",
        "Publica no horário, todos os dias, sem você abrir o aplicativo.",
        "Responde comentário citando o autor e manda o material no direct.",
        "Leva a conversa até a vitrine e até a venda, com botão.",
        "Te chama no Telegram quando termina, quando falha e quando precisa de decisão.",
        "Repõe roteiro quando a reserva baixa, para a série não parar no meio.",
        "Registra tudo: quem comentou, o que pediu e o que ficou sem resposta.",
    ]),
    ("O que vem junto na adoção", [
        "Você não aluga o Pracinha: você adota e leva o pacote inteiro. Vem o código que roda "
        "aqui, o manual de instalação passo a passo e este guia da série.",
        "O código é seu e roda na sua máquina, com a sua chave de inteligência artificial. Se "
        "um dia você quiser mudar o comportamento, mudar é seu direito — está tudo escrito e "
        "comentado.",
    ]),
    ("O que você precisa ter", [
        "Um computador simples, ligado e com internet. Não precisa ser máquina forte: precisa "
        "ficar ligado.",
        "Uma conta de Instagram, que vai ser a cara do Pracinha, e um Telegram seu, que é "
        "onde ele te avisa e recebe ordem.",
        "Um agente de inteligência artificial instalado — o manual ensina a baixar e configurar.",
        "Uns vinte minutos para a instalação, seguindo o manual, e paciência com a primeira "
        "semana: ele aprende a sua voz.",
    ]),
    ("Por que o beta é limitado", [
        "Porque eu quero dar atenção. Cada pessoa que adota no beta entra com instalação "
        "acompanhada, ajuste de voz, ajuste de pauta e resposta direta comigo. Isso não escala "
        "para mil pessoas ao mesmo tempo, então as vagas são poucas e a fila anda por ordem de "
        "entrada.",
        "Depois do beta o preço volta ao normal e o acompanhamento individual acaba.",
    ]),
]


def _pagina_da_chamada(estilos: dict, palavra: str) -> list:
    import pagamento

    cheio = pagamento.reais(pagamento.preco_cheio())
    antecipado = pagamento.reais(pagamento.preco_inscricao())
    historia = [Paragraph("O PRACINHA, POR INTEIRO", estilos["titulo_secao"])]
    for titulo, itens in CAPITULO:
        historia.append(Paragraph(titulo.upper(), estilos["titulo_secao"]))
        for texto in itens:
            historia.append(Paragraph(texto, estilos["corpo"]))

    dentro = [
        Paragraph("ADOTE UM PRACINHA", estilos["chamada"]),
        Paragraph(
            f"<b>{antecipado} no beta, uma vez só</b> — o código é seu. Depois do beta, "
            f"o código custa {cheio}. Sem mensalidade.",
            estilos["chamada_corpo"],
        ),
        Paragraph(
            "A adoção é limitada porque cada adotante entra com acompanhamento individual: "
            f"instalação, voz e pauta ajustadas comigo. A fila abre em {LIBERA} e anda por "
            "ordem de entrada.",
            estilos["chamada_corpo"],
        ),
        Paragraph(
            f"Para entrar na fila, comenta a palavra <b>{palavra}</b> no último vídeo e me "
            "manda o nome e o e-mail que eu te devolvo a chave. A palavra é a sua senha.",
            estilos["chamada_corpo"],
        ),
        Paragraph(
            f'Falar comigo: <link href="https://instagram.com/{INSTAGRAM}" color="#8a6d12">'
            f"@{INSTAGRAM}</link>",
            estilos["chamada_corpo"],
        ),
    ]
    painel = Table(
        [[dentro]], colWidths=[A5[0] - 36 * mm],
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f6efd9")),
            ("LINEBEFORE", (0, 0), (0, -1), 2.2, OURO),
            ("LEFTPADDING", (0, 0), (-1, -1), 9),
            ("RIGHTPADDING", (0, 0), (-1, -1), 9),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ]),
    )
    historia.extend([
        Spacer(1, 5 * mm),
        painel,
        Spacer(1, 4 * mm),
        Paragraph("Pesquisa e acervo: doi.org/10.5281/zenodo.24755871", estilos["credito"]),
    ])
    return historia


def montar(tema: str, destino: Path | None = None) -> Path | None:
    """Monta o PDF do tema e devolve o caminho; tema desconhecido devolve None."""
    guia = GUIAS.get(tema)
    if not guia:
        return None
    normal, negrito = _fontes()
    estilos = _estilos(normal, negrito)
    PASTA.mkdir(exist_ok=True)
    saida = destino or (PASTA / f"{tema}.pdf")

    doc = BaseDocTemplate(
        str(saida), pagesize=A5,
        leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm, bottomMargin=20 * mm,
        title=guia["titulo"], author="John A.",
    )
    doc.guia = guia
    quadro = Frame(18 * mm, 20 * mm, A5[0] - 36 * mm, A5[1] - 40 * mm, id="corpo")
    doc.addPageTemplates([
        PageTemplate(id="capa", frames=[Frame(18 * mm, 20 * mm, A5[0] - 36 * mm, A5[1] - 40 * mm)], onPage=_capa),
        PageTemplate(id="corpo", frames=[quadro], onPage=_rodape),
    ])

    historia = [NextPageTemplate("corpo"), PageBreak()]
    historia.append(Paragraph(guia["abertura"], estilos["abertura"]))
    for titulo, paragrafos in guia["secoes"]:
        historia.append(Paragraph(titulo.upper(), estilos["titulo_secao"]))
        for texto in paragrafos:
            historia.append(Paragraph(texto, estilos["corpo"]))
    historia.append(PageBreak())
    palavra = (_series().get(tema) or {}).get("palavra", "")
    historia.extend(_pagina_da_chamada(estilos, palavra or tema.upper()))
    doc.build(historia)
    return saida


def _series() -> dict:
    import series

    return series.SERIES


def caminho(tema: str) -> Path | None:
    arquivo = PASTA / f"{tema}.pdf"
    return arquivo if arquivo.exists() else None


def por_palavra(palavra: str) -> str | None:
    """ARQUIVO, TRINCHEIRA, EUGENIA... devolvem o tema do guia."""
    alvo = (palavra or "").strip().upper()
    for nome, dados in _series().items():
        if (dados.get("palavra") or "").upper() == alvo:
            return nome
    return None


def gerar_todos() -> list[Path]:
    return [p for p in (montar(tema) for tema in GUIAS) if p]


if __name__ == "__main__":
    for arquivo in gerar_todos():
        print(arquivo.name, arquivo.stat().st_size, "bytes")
