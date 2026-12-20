"""Gera o PDF do guia de instalação do Pracinha — produto CODIGO.

O comprador recebe este PDF depois do pagamento: clona os repositórios,
entrega para um agente de IA instalar na máquina dele e depois entrega
o sistema pronto para o Muse operar. Um passo por vez, sem segredo
exposto — as chaves o próprio agente ajuda a conseguir.
"""

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A5
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

AQUI = Path(__file__).resolve().parent
SAIDA = AQUI / "guia-instalacao-pracinha.pdf"

TINTA = colors.HexColor("#1B2A24")
VERDE = colors.HexColor("#1F3A2E")
AREIA = colors.HexColor("#E8DCC8")
CINZA = colors.HexColor("#5A6B62")

base = getSampleStyleSheet()
titulo = ParagraphStyle("titulo", parent=base["Title"], fontName="Helvetica-Bold", fontSize=20, leading=24, textColor=VERDE, spaceAfter=6)
sub = ParagraphStyle("sub", parent=base["Normal"], fontName="Helvetica", fontSize=10, leading=14, textColor=CINZA, alignment=TA_CENTER)
h1 = ParagraphStyle("h1", parent=base["Heading1"], fontName="Helvetica-Bold", fontSize=14, leading=18, textColor=VERDE, spaceBefore=10, spaceAfter=5)
corpo = ParagraphStyle("corpo", parent=base["Normal"], fontName="Helvetica", fontSize=9.5, leading=14, textColor=TINTA, alignment=TA_JUSTIFY, spaceAfter=5)
item = ParagraphStyle("item", parent=corpo, leftIndent=10, bulletIndent=2, spaceAfter=3)
caixa = ParagraphStyle("caixa", parent=base["Normal"], fontName="Courier", fontSize=8, leading=11, textColor=TINTA, backColor=AREIA, borderPadding=6, spaceAfter=6)
legenda = ParagraphStyle("legenda", parent=base["Normal"], fontName="Helvetica-Oblique", fontSize=8, leading=11, textColor=CINZA, alignment=TA_CENTER)


def p(txt, estilo=corpo):
    return Paragraph(txt, estilo)


def li(txt):
    return Paragraph(f"• {txt}", item)


def comando(txt):
    return Preformatted(txt.strip("\n"), caixa)


ELEMENTOS = [
    p("Guia de Instalação — Pracinha", titulo),
    p("O código inteiro, no seu nome. Passo a passo sem enrolação.", sub),
    Spacer(1, 8 * mm),

    p("O QUE VOCÊ COMPROU", h1),
    p("O pacote completo do Pracinha: o bot que atende no direct, vende e "
      "publica sozinho; o motor que pesquisa, baixa, corta, narra e monta "
      "vídeo; a fila, o painel e a extensão do Muse. Tudo open source, "
      "rodando na SUA máquina — ninguém guarda chave sua, você gera as "
      "suas."),

    p("O QUE VOCÊ PRECISA", h1),
    li("Um computador simples, ligado e com internet (não precisa ser forte, precisa ficar ligado)"),
    li("Um agente de inteligência artificial instalado — Devin, Muse ou similar — é ele quem faz a instalação com você"),
    li("Uma conta de Instagram profissional (a cara do Pracinha)"),
    li("Um WhatsApp seu (é onde o bot te avisa e recebe ordem)"),
    li("Cerca de 30 minutos de atenção no primeiro dia"),

    p("PASSO 1 — CLONE OS REPOSITÓRIOS", h1),
    p("Os dois repos são públicos no GitHub do projeto. Numa pasta qualquer "
      "do computador (ex.: C:\\Bunker ou ~/pracinha), rode:"),
    comando("git clone https://github.com/johnadriansilva04-byte/pracinha\ngit clone https://github.com/johnadriansilva04-byte/pracinha-cortes"),
    p("Se não tiver git, o agente de IA instala pra você — é só dizer "
      "\"clona esses dois repositórios\"."),

    p("PASSO 2 — ENTREGUE PRO AGENTE DE IA", h1),
    p("Este é o pulo do gato: você não configura nada na mão. Cola o texto "
      "abaixo no agente de IA que você usa (Devin, Muse, ChatGPT com "
      "terminal, etc.) e ele faz o resto — instala dependências, sobe os "
      "dois serviços e te guia pra pegar cada chave:"),
    comando(
        "Instala o Pracinha pra mim. São dois repositórios já clonados: "
        "'pracinha' (o bot) e 'pracinha-cortes' (o motor de vídeo).\n"
        "Lê o AGENTS.md e o novo/config.py dos dois — eles dizem tudo que "
        "precisa. Instala as dependências, me guia pra conseguir cada "
        "chave que falta (Supabase, Meta/Instagram, Mercado Pago, "
        "Cloudflare), monta o .env e sobe os dois serviços. Quando "
        "terminar, me mostra o /healthz do bot e o /saude do motor."),
    p("O agente sabe onde conseguir cada chave — o config.py é o mapa. "
      "Nenhum segredo vai pro GitHub: tudo fica no .env da sua máquina."),

    p("PASSO 3 — O QUE O AGENTE VAI TE PEDIR", h1),
    li("SUPABASE_URL e SUPABASE_KEY — banco de dados (supabase.com, plano grátis)"),
    li("IG_ID e IG_ACCESS_TOKEN — conta Instagram profissional (developers.facebook.com)"),
    li("META_VERIFY_TOKEN e APP_SECRET — webhook da Meta apontando pro seu domínio"),
    li("MP_ACCESS_TOKEN e MP_WEBHOOK_SECRET — Mercado Pago (venda do método e do código)"),
    li("KIT_SEGREDO — chave que assina o link de entrega do PDF"),
    li("CF_API_TOKEN e CF_ACCOUNT_ID — Cloudflare Workers AI (o cérebro que escreve as respostas)"),
    li("CORTES_URL e CORTES_CHAVE — ligação bot ↔ motor (na mesma máquina, porta local)"),
    li("MUSE_CHAVE — a senha da extensão do Muse (pode ser a mesma do painel)"),
    p("Não sabe fazer? O agente guia você passo a passo — foi desenhado pra isso."),

    p("PASSO 4 — SUBIR OS DOIS SERVIÇOS", h1),
    p("O agente faz isso por você, mas pra você saber o que está rodando:"),
    comando("# bot (porta 8000)\ncd pracinha && python -m novo servidor\n\n# motor (porta 8001)\ncd ../pracinha-cortes && PORT=8001 python -m novo servidor-motor"),
    p("Prova de que está de pé:"),
    comando("curl http://localhost:8000/healthz   # bot\ncurl http://localhost:8001/saude    # motor"),

    p("PASSO 5 — ENTREGUE PRO MUSE", h1),
    p("Com tudo no ar, o sistema já publica na grade e vende no direct "
      "sozinho. O Muse é o operador da produção: ele entra pela API "
      "/muse/* com a MUSE_CHAVE e produz os vídeos das 7 séries. "
      "O manual completo dele está no EXTENSAO-MUSE.md do repositório — "
      "o próprio agente de IA lê e configura."),
    p("A partir daí é só acompanhar pelo painel: /painel mostra a fila, "
      "as vagas e o último erro em tempo real."),

    p("E SE TRAVAR?", h1),
    li("O bot avisa você no Telegram/WhatsApp quando algo falha — não fica mudo"),
    li("O painel mostra o último erro com hora certa"),
    li("O agente que instalou é o primeiro suporte — ele conhece a máquina"),
    li("Dúvidas de produto: chama no direct do Pracinha no Instagram"),

    Spacer(1, 6 * mm),
    p("Pracinha — o código que trabalha sozinho. Instalado com o guia, "
      "operado pelo Muse, defendido pelo Dr. John.", legenda),
]


def main():
    doc = SimpleDocTemplate(
        str(SAIDA), pagesize=A5,
        leftMargin=16 * mm, rightMargin=16 * mm,
        topMargin=16 * mm, bottomMargin=16 * mm,
        title="Guia de Instalação — Pracinha",
        author="Pracinha")
    doc.build(ELEMENTOS)
    print(f"PDF gerado: {SAIDA} ({SAIDA.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
