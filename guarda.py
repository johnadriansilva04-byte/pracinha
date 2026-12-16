"""A guarda do Pracinha: cada porta com segredo, e nada abre por falta de config.

O princípio é um só: sem segredo configurado, a porta fecha. Nunca abre.
"""

import os

MINIMO = 16
CURTO = 8
MINIMO_FORTE = 32

PORTAS = {
    "POSTS_SEGREDO": "chave do despertador /tique/posts, que dispara a grade",
    "PAINEL_SENHA": "senha do painel e do botão de emergência",
    "APP_SECRET": "assinatura dos webhooks da Meta e do cookie do painel",
    "MP_WEBHOOK_SECRET": "assinatura do webhook de pagamento",
    "PAINEL_SEGREDO": "assinatura do cookie do painel, separada do APP_SECRET da Meta",
}

AVISOS = {
    "WA_PHONE_ID": "sem isto o sistema publica e não te avisa no WhatsApp",
    "WA_TOKEN": "sem isto o aviso de publicação não sai",
    "ALERTA_WHATSAPP": "sem isto o aviso vai para o número padrão",
}


def _valor(nome: str) -> str:
    return (os.environ.get(nome) or "").strip()


def senha_painel() -> str:
    return _valor("PAINEL_SENHA") or _valor("ADMIN_KEY") or _valor("META_VERIFY_TOKEN")


def problemas() -> list[str]:
    """O que está aberto e precisa ser fechado hoje."""
    achados = []
    for nome, papel in PORTAS.items():
        valor = _valor(nome)
        if not valor:
            achados.append(f"{nome} não configurado: {papel} fica fechado até você definir")
        elif len(valor) < CURTO:
            achados.append(f"{nome} tem menos de {CURTO} caracteres: {papel}")
    if not senha_painel():
        achados.append("nenhuma senha de painel: o painel e o botão de emergência ficam bloqueados")
    if _valor("APP_SECRET") and len(_valor("APP_SECRET")) < MINIMO_FORTE:
        achados.append("APP_SECRET curto: use 32 caracteres ou mais, é ele que assina o cookie do painel")
    return achados


def avisos() -> list[str]:
    """O que funciona, mas pela metade."""
    achados = []
    for nome, papel in AVISOS.items():
        if not _valor(nome):
            achados.append(f"{nome} vazio: {papel}")
    senha = _valor("PAINEL_SENHA")
    if senha and len(senha) < MINIMO:
        achados.append("PAINEL_SENHA com menos de 16 caracteres: dá para adivinhar, aumente quando puder")
    if not senha and _valor("META_VERIFY_TOKEN"):
        achados.append("a senha do painel está usando o META_VERIFY_TOKEN: defina PAINEL_SENHA própria")
    return achados


def relatorio() -> dict:
    achados = problemas()
    return {
        "ok": not achados,
        "problemas": achados,
        "avisos": avisos(),
        "portas": {nome: bool(_valor(nome)) for nome in PORTAS},
    }


def resumo() -> str:
    """Texto curto para o WhatsApp do dono."""
    dados = relatorio()
    if dados["ok"]:
        return "Portas fechadas: todo segredo configurado."
    return "Falta fechar: " + "; ".join(dados["problemas"][:4])
