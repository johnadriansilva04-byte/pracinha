"""Configuração do Pracinha novo: MESMAS variáveis que já existem.

Nenhuma variável nova, nada pro dono configurar. Os padrões são os
mesmos do código anterior (bucket docs, fila-posts.json, DRY_RUN=0
publica de verdade).

Mapa para quem instala (agente de IA ou humano): este arquivo é a
lista completa do que a máquina precisa. Se uma chave falta, o
sistema fecha a porta (403/erro alto) em vez de abrir — descobrir
o que falta é ler os `os.environ.get` daqui de cima para baixo.

- SUPABASE_URL / SUPABASE_KEY: Supabase de MÍDIA (bucket público dos
  vídeos). Painel do Supabase > Project Settings > API.
- SUPABASE_CONTROLE_URL / SUPABASE_CONTROLE_KEY (opcional): Supabase de
  CONTROLE (fila, publicados, token do YouTube, roteiros) em projeto
  separado, pra cota que a mídia estoura (402 de 30/12/2026) não
  derrubar a grade junto. Vazio = controle no mesmo par da mídia.
- SUPABASE_RESERVA_URL / SUPABASE_RESERVA_KEY (opcional): reserva que
  só assume no boot se estiver SEMEADA (fila+publicados legíveis nela;
  ver cofre.semear_reserva). Reserva vazia nunca assume.
- CORTES_URL / CORTES_CHAVE: endereço e chave do motor de vídeo
  (o outro repo, pracinha-cortes). Na mesma máquina: a chave pode
  ser a mesma do PAINEL_SENHA.
- MUSE_CHAVE: senha da extensão do Muse. Se vazia, cai em
  CORTES_CHAVE/PAINEL_SENHA — não precisa inventar variável nova.
- PRODUCAO_AUTO: padrão LIGADO (ordem do dono 01/01/2027: motor
  gera e publica a grade sem manual). Roteiro programado pelo
  assistente vem primeiro; o automático só preenche a vaga vazia
  mais próxima (até 24h) sem roteiro programado nem episódio na
  fila — nunca duplica vaga com roteiro nem torra o motor em
  estoque distante. "0"/"false" explícito desliga só esse
  preenchimento; programado continua produzindo.
- IG_ID / IG_ACCESS_TOKEN / FB_PAGE_ID / PAGE_ACCESS_TOKEN: contas
  das redes (Meta for Developers > app > Graph API).
- MODEL_API_KEY / OPENAI_API_KEY + LLM_BASE_URL / LLM_MODEL: modelo
  de roteiro. Sem ele, o cérebro usa a reserva configurada.
- DRY_RUN=1: enfileira e agenda mas NÃO publica — modo prova.

Loja e DM (novo/loja.py — resgate do app anterior, mesma máquina):
- MP_ACCESS_TOKEN / MP_WEBHOOK_SECRET: checkout e webhook do Mercado
  Pago (Painel do desenvolvedor MP > Suas integrações > Webhooks,
  apontando para PUBLIC_URL/mp/webhook).
- KIT_SEGREDO: assina o link de entrega do manual (/metodo/{token}).
- KIT_PRECO_VALOR / INCRI_PRECO / INCRI_PRECO_NORMAL: preços do kit e
  do beta (vírgula ou ponto, os dois valem).
- OFFER_KIT_LINK / MANUAL_LINK: link direto do manual, se houver;
  sem ele a entrega sai pelo link assinado do /mp/webhook.
- OFFER_AUDITORIA_PRECO / OFFER_AUDITORIA_NOME: oferta extra pós-venda
  (opcional; vazio desliga).
- VITRINE_LINK / VITRINE_PALAVRA: loja da vitrine e a palavra-gatilho.
- TIKTOK_SHOP_PRODUTOS_JSON: produtos da loja do dono no TikTok
  Shop (lista JSON de nome/preco/imagens/link); entra no rodízio
  do achadinho. TIKTOK_SHOP_LINK: link da loja (padrão: perfil
  @j_adrianprimeiro). TIKTOK_PERFIL: @ mostrado na legenda.
- HACKERS_LINK: curso grátis oferecido no fluxo de segurança.
- TELEGRAM_TOKEN / TELEGRAM_DONO / TELEGRAM_SECRET: alertas de lead e
  vendas no Telegram do dono.
- CALLMEBOT_KEY / ALERTA_WHATSAPP / ALERTA_WEBHOOK: canais de aviso.
- CF_API_TOKEN(_1) / CF_ACCOUNT_ID(_1) / LLM_MODEL: modelo que escreve
  as respostas do direct (Cloudflare Workers AI ou qualquer endpoint
  OpenAI via LLM_BASE_URL + MODEL_API_KEY/OPENAI_API_KEY).
- MAX_REPLIES_PER_MINUTE: teto de respostas por minuto por pessoa.
- PAGE_ACCESS_TOKEN / PAGE_ID (ou FB_PAGE_ID): canal Messenger; sem
  eles só o Instagram responde.
- O direct e os botões dependem de IG_ID + IG_ACCESS_TOKEN válidos e
  do webhook da Meta apontado para PUBLIC_URL/webhook.
"""
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _int(nome, padrao):
    try:
        return int(os.environ.get(nome, "") or padrao)
    except ValueError:
        return padrao


def _bool(nome, padrao=False):
    v = os.environ.get(nome)
    if v is None or v.strip() == "":
        return padrao
    return v.strip().lower() in ("1", "true", "sim", "on", "yes")


class Config:
    def __init__(self):
        self.data_dir = Path(os.environ.get("DATA_DIR") or RAIZ / "dados")
        # PRODUCAO_AUTO: padrão ligado (01/01/2027). Sem a variável,
        # o padrão antigo "0" deixava vaga vazia sem roteiro parada
        # com o motor livre. _bool: "false"/"off" desligam de verdade
        # (o != "0" antigo ligava com PRODUCAO_AUTO=false).
        self.producao_auto = _bool("PRODUCAO_AUTO", True)
        self.estoque_total = _int("ESTOQUE_TOTAL", 25)
        self.estoque_minimo = _int("ESTOQUE_MINIMO", 8)
        self.dry_run = _bool("DRY_RUN", False)
        self.port = _int("PORT", 8000)
        # Mídia e controle separados (01/01/2027): a fila lê do
        # controle; vídeo público segue no par SUPABASE_* (posts.py,
        # limpeza.py). Sem SUPABASE_CONTROLE_*, os dois são o mesmo.
        self.midia_url = (os.environ.get("SUPABASE_URL") or "").strip().rstrip("/")
        self.midia_key = (os.environ.get("SUPABASE_KEY") or "").strip()
        self.supabase_url = ((os.environ.get("SUPABASE_CONTROLE_URL") or "")
                             .strip().rstrip("/") or self.midia_url)
        self.supabase_key = ((os.environ.get("SUPABASE_CONTROLE_KEY") or "")
                             .strip() or self.midia_key)
        self.posts_bucket = os.environ.get("POSTS_BUCKET", "docs")
        self.posts_objeto = os.environ.get("POSTS_OBJETO", "fila-posts.json")
        self.publicados_objeto = os.environ.get(
            "POSTS_PUBLICADOS_OBJETO", "posts-publicados.json")
        self.cortes_url = (os.environ.get("CORTES_URL")
                           or "http://motor:8000").strip().rstrip("/")
        # Sem CORTES_CHAVE no .env do bot, reaproveita a senha que ja
        # existe (doc acima: a chave do motor pode ser a mesma do
        # PAINEL_SENHA). Sem o fallback, deploy que relê o .env do
        # motor com chave e o do bot sem vira 403 bot x motor e a
        # grade para com roteiro pronto (01/01/2027). Strip dos dois
        # lados: espaco/CRLF no .env nao e chave diferente.
        self.cortes_chave = (os.environ.get("CORTES_CHAVE")
                             or os.environ.get("PAINEL_SENHA")
                             or os.environ.get("MUSE_CHAVE") or "").strip()
        # Chave da extensão do Muse. Reaproveita a chave que já existe
        # (CORTES_CHAVE/PAINEL_SENHA) pra não inventar variável nova.
        self.muse_chave = (os.environ.get("MUSE_CHAVE")
                           or os.environ.get("CORTES_CHAVE")
                           or os.environ.get("PAINEL_SENHA") or "").strip()
        self.teto_trabalho = _int("PRACINHA_TETO_TRABALHO_SEG", 3600)
        # Formato longo: um vídeo por dia no YouTube às 22h (ordem
        # do dono 26/12: 3 pequenos (8h/15h/18h) + 1 grande às
        # 22h; o ciclo é de sexta a sexta, roteiros programados
        # até a renovação).
        # Sem roteiro programado, o tick pausa — não inventa.
        self.longo_hora = (os.environ.get("LONGO_HORA") or "22:00").strip()
        self.longo_ativo = _bool("LONGO_ATIVO", True)
        # contas (mesmas variáveis do bot anterior)
        self.ig_id = (os.environ.get("IG_ID") or "").strip()
        self.ig_token = (os.environ.get("IG_ACCESS_TOKEN") or "").strip()
        self.graph_url = (os.environ.get("IG_GRAPH_URL")
                          or "https://graph.facebook.com/v27.0").strip().rstrip("/")
        self.fb_page_id = (os.environ.get("FB_PAGE_ID")
                           or os.environ.get("PAGE_ID") or "").strip()
        self.page_token = (os.environ.get("PAGE_ACCESS_TOKEN") or "").strip()
        # modelo de roteiro (mesmas variáveis do cérebro anterior)
        self.modelo_chave = (os.environ.get("MODEL_API_KEY")
                             or os.environ.get("OPENAI_API_KEY") or "").strip()
        self.modelo_url = (os.environ.get("LLM_BASE_URL")
                           or "https://api.meta.ai/v1").strip().rstrip("/")
        self.modelo_nome = os.environ.get("LLM_MODEL") or "muse-spark-1.3"

    @property
    def cofre_ligado(self):
        return bool(self.supabase_url and self.supabase_key)
