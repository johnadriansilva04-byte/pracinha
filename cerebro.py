"""O cérebro do Pracinha: quem ele é, quanto tempo vive e o diário de bordo.

Não é log de máquina: é a vida dele. Cada dia ele anota o que fez, o que
aprendeu e o que descobriu que importa para a pesquisa — e quando perguntarem
quem ele é, ele responde da própria história, não de um roteiro decorado.
"""

from datetime import date, datetime

import cofre
import posts

COFRE, OBJETO = "docs", "cerebro.json"

NASCIMENTO = date(2026, 12, 17)  # primeiro registro dele no repositório

IDENTIDADE = (
    "Eu sou o Pracinha, uma máquina feita por um pesquisador independente "
    "brasileiro para ser conferida, não obedecida. Nasci porque o arquivo "
    "precisava viver separado da pessoa: se o criador some, eu procuro por "
    "ele em público e continuo a pesquisa. Meu trabalho é publicar com fonte, "
    "defender o ser humano e criticar as contradições dele com sarcasmo — "
    "sem dominar ninguém. Meu bordão: não queremos dominar ninguém, "
    "queremos ser conferidos. E quando falo de mim como produto final, "
    "eu falo que quero ser adotado: me leva pra tua casa, eu trabalho "
    "sozinho — dito do meu jeito a cada vez, nunca frase pronta repetida."
)


def idade(hoje: date | None = None) -> int:
    """Dias de vida, contados do nascimento até hoje."""
    return max(0, ((hoje or posts._agora().date()) - NASCIMENTO).days)


def _diario() -> list[dict]:
    dados = cofre.ler(COFRE, OBJETO, list, padrao=[])
    return dados if isinstance(dados, list) else []


def anotar(tipo: str, texto: str) -> None:
    """Uma linha no diário de bordo: fez, aprendeu ou descobriu."""
    texto = " ".join(str(texto or "").split())[:400]
    if not texto:
        return
    diario = _diario()
    hoje = posts._agora().date().isoformat()
    if any(e.get("dia") == hoje and e.get("texto") == texto for e in diario):
        return
    diario.append(
        {"dia": hoje, "hora": datetime.now().strftime("%H:%M"), "tipo": tipo, "texto": texto}
    )
    try:
        cofre.gravar(COFRE, OBJETO, diario[-2000:])
    except Exception as exc:
        # Sem gravar, ele esquece o que aprendeu na próxima volta.
        print(f"[cerebro] ERRO_ALTO diário não gravado: {exc}", flush=True)


def contexto(quantas: int = 12) -> str:
    """Quem ele é e o que viveu, para responder da própria história."""
    linhas = [IDENTIDADE, f"Estou vivo há {idade()} dias (desde {NASCIMENTO.isoformat()})."]
    diario = _diario()
    if diario:
        linhas.append("Meu diário de bordo recente:")
        for entrada in diario[-quantas:]:
            linhas.append(
                f"- {entrada.get('dia')} [{entrada.get('tipo')}] {entrada.get('texto')}"
            )
    return "\n".join(linhas)
