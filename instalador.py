"""Instalador do Pracinha: o código é de quem instala, as chaves também.

Não é SaaS: ninguém vende acesso nem guarda chave de ninguém. A pessoa baixa
o código, instala nos serviços dela e gera as próprias chaves aqui — um passo
por vez, com o link de onde pegar cada coisa, até o sistema ficar de pé.
"""

import os
import secrets

PASSOS = [
    {
        "id": "supabase",
        "titulo": "Supabase — o cofre (banco e arquivos)",
        "link": "https://supabase.com/dashboard",
        "pegar": "Crie um projeto grátis. Em Settings → API, copie a URL e a chave service_role.",
        "variaveis": ["SUPABASE_URL", "SUPABASE_KEY"],
    },
    {
        "id": "chaves",
        "titulo": "Suas chaves — geradas aqui, só suas",
        "link": "",
        "pegar": "Clique em gerar: o sistema cria PAINEL_SENHA, POSTS_SEGREDO e CORTES_CHAVE. Guarde; ninguém mais tem.",
        "variaveis": ["PAINEL_SENHA", "POSTS_SEGREDO", "CORTES_CHAVE"],
    },
    {
        "id": "modelo",
        "titulo": "Modelo de IA — quem escreve os roteiros",
        "link": "https://dash.cloudflare.com/profile/api-tokens",
        "pegar": "Crie um token Workers AI grátis e copie para CF_API_TOKEN, com seu CF_ACCOUNT_ID.",
        "variaveis": ["CF_API_TOKEN", "CF_ACCOUNT_ID"],
    },
    {
        "id": "meta",
        "titulo": "Meta — Instagram e Facebook",
        "link": "https://developers.facebook.com/apps",
        "pegar": "Crie o aplicativo, conecte a conta profissional e gere o token de longa duração.",
        "variaveis": ["IG_ID", "IG_ACCESS_TOKEN", "APP_SECRET"],
    },
    {
        "id": "telegram",
        "titulo": "Telegram — seu controle remoto",
        "link": "https://t.me/BotFather",
        "pegar": "Fale com o BotFather, crie o bot e copie o token. Seu id entra em TELEGRAM_DONO.",
        "variaveis": ["TELEGRAM_TOKEN", "TELEGRAM_DONO"],
    },
    {
        "id": "motor",
        "titulo": "Motor de vídeo — o segundo serviço",
        "link": "",
        "pegar": "Rode ./atualizar.sh: ele clona o pracinha-cortes ao lado e sobe o motor na porta 8001. Ponha a MESMA CORTES_CHAVE nos dois .env. Chave diferente = 403.",
        "variaveis": ["CORTES_URL"],
    },
    {
        "id": "cron",
        "titulo": "Grade — o relógio interno",
        "link": "",
        "pegar": "Não precisa de cron externo: o bot dispara a grade sozinho a cada minuto enquanto o container estiver de pé. O /tique/posts?chave=POSTS_SEGREDO existe, mas é opcional.",
        "variaveis": [],
    },
]


def gerar_chaves() -> dict:
    """Chaves novas, geradas na hora para quem está instalando."""
    return {
        "PAINEL_SENHA": secrets.token_urlsafe(18),
        "POSTS_SEGREDO": secrets.token_urlsafe(32),
        "CORTES_CHAVE": secrets.token_urlsafe(32),
    }


def estado() -> list[dict]:
    """Cada passo com o que já está configurado e o que falta."""
    saida = []
    for passo in PASSOS:
        faltam = [v for v in passo["variaveis"] if not (os.environ.get(v) or "").strip()]
        saida.append({**passo, "faltam": faltam, "pronto": not faltam})
    return saida


def proximo() -> dict | None:
    """Um passo por vez: o primeiro que ainda não está pronto."""
    for passo in estado():
        if not passo["pronto"]:
            return passo
    return None


def pagina() -> str:
    """Página inicial: já tem chave entra; quem é novo constrói do zero."""
    passo = proximo()
    if passo is None:
        corpo = "<p>Tudo configurado. <a href='/painel'>Entrar no painel</a></p>"
    else:
        link = f"<p><a href='{passo['link']}'>Pegar aqui</a></p>" if passo["link"] else ""
        corpo = (
            f"<h2>{passo['titulo']}</h2><p>{passo['pegar']}</p>{link}"
            f"<p>Falta: {', '.join(passo['faltam']) or 'só conferir'}</p>"
            "<p>Fez? Recarrega que eu mostro o próximo passo.</p>"
        )
    return (
        "<!doctype html><html lang='pt-BR'><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        "<title>Instalar o Pracinha</title>"
        "<body style='background:#080c0d;color:#e9f1ee;font-family:system-ui;padding:24px'>"
        "<h1>Pracinha</h1>"
        "<p>Já é cliente? <a href='/painel'>Coloque sua chave e entre</a>.</p>"
        "<p>É novo? Construa do zero, um passo por vez — o código e as chaves são seus.</p>"
        f"{corpo}</body></html>"
    )
