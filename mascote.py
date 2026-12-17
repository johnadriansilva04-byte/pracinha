"""A cara do Pracinha: um monitorzinho bravo que muda de cor conforme o estresse.

O nível não é decorativo: sai do estado real do sistema. Presença ausente, gente
esperando resposta e emergência ligada pesam. Quanto mais coisa pendente, mais
vermelha fica a cara.
"""

from __future__ import annotations

CALMO = "calmo"
ATENTO = "atento"
TENSO = "tenso"
FERVENDO = "fervendo"

CORES = {
    CALMO: "#35d07f",
    ATENTO: "#f5b544",
    TENSO: "#f28c3a",
    FERVENDO: "#f0616d",
}

RECADOS = {
    CALMO: "tudo em ordem por aqui, mano",
    ATENTO: "tem coisa esperando, mas dá conta",
    TENSO: "tá acumulando, doutor",
    FERVENDO: "tô fervendo, precisa de você agora",
}

LIMITES = ((75, FERVENDO), (50, TENSO), (25, ATENTO), (0, CALMO))


def _faixa(nivel: int) -> str:
    for piso, estado in LIMITES:
        if nivel >= piso:
            return estado
    return CALMO


def medir(pendencias: int = 0, ausente: bool = False, sem_resposta: bool = False,
          emergencia: bool = False, atraso: bool = False) -> dict:
    """Nível de 0 a 100 a partir do que está acontecendo de verdade."""
    nivel = 0
    motivos = []
    if ausente:
        nivel += 50
        motivos.append("presença ausente")
    elif sem_resposta:
        nivel += 25
        motivos.append("presença sem resposta")
    if emergencia:
        nivel += 30
        motivos.append("emergência ligada")
    if pendencias:
        nivel += min(20, 5 * int(pendencias))
        motivos.append(f"{int(pendencias)} esperando resposta")
    if atraso:
        nivel += 10
        motivos.append("verificação atrasada")
    nivel = max(0, min(100, nivel))
    estado = _faixa(nivel)
    return {
        "nivel": nivel,
        "estado": estado,
        "cor": CORES[estado],
        "recado": RECADOS[estado],
        "motivos": motivos,
    }


def do_sistema(pendencias: int = 0) -> dict:
    """Lê presença e emergência; a fila de gente vem de quem já a consultou."""
    import emergencia
    import presenca

    try:
        presenca_atual = presenca.estado().get("estado")
    except Exception:
        presenca_atual = ""
    return medir(
        pendencias=pendencias,
        ausente=presenca_atual == presenca.AUSENTE,
        sem_resposta=presenca_atual == presenca.SEM_RESPOSTA,
        emergencia=bool(emergencia.ativo()),
    )


def _codigo(cor: str, colunas: int = 9) -> str:
    """Chuva de código verde atrás da cara. Fica atrás e apagada de propósito."""
    glifos = ("0", "1", "{", "}", ";", "=", "f", "a", "x", ">", "0", "1")
    linhas = []
    for indice in range(colunas):
        x = 7 + indice * 11
        atraso = (indice * 0.29) % 2.4
        velocidade = 1.9 + (indice % 4) * 0.35
        texto = "".join(
            f'<text x="{x}" y="{-6 - posicao * 9}" font-family="monospace" font-size="7" '
            f'fill="{cor}" opacity="{0.65 - posicao * 0.05:.2f}">{glifos[(indice + posicao) % len(glifos)]}</text>'
            for posicao in range(11)
        )
        linhas.append(
            f'<g class="coluna" style="animation-duration:{velocidade:.2f}s;animation-delay:-{atraso:.2f}s">{texto}</g>'
        )
    return "".join(linhas)


def _olho(x: int, cor: str) -> str:
    """Olho em onda: a pálpebra abre e a onda corre dentro."""
    return f"""<g class="olho" transform="translate({x} 30)">
  <ellipse cx="0" cy="0" rx="11" ry="9" fill="#07100b" stroke="{cor}" stroke-width="2"/>
  <clipPath id="recorte{x}"><ellipse cx="0" cy="0" rx="9" ry="7"/></clipPath>
  <g clip-path="url(#recorte{x})">
    <path class="onda" d="M-10 0 q2.5 -4 5 0 t5 0 t5 0 t5 0" fill="none" stroke="{cor}" stroke-width="3.6" stroke-linecap="round">
      <animate attributeName="d" dur="1.6s" repeatCount="indefinite"
        values="M-10 0 q2.5 -4 5 0 t5 0 t5 0 t5 0;
                M-10 0 q2.5 4 5 0 t5 0 t5 0 t5 0;
                M-10 0 q2.5 -4 5 0 t5 0 t5 0 t5 0"/>
    </path>
    <circle class="pupila" cx="0" cy="0" r="1.8" fill="#ffffff" opacity=".85">
      <animate attributeName="cx" dur="4s" repeatCount="indefinite" values="-4;4;0;-4"/>
      <animate attributeName="cy" dur="6s" repeatCount="indefinite" values="1;-1;0;1"/>
    </circle>
  </g>
</g>"""


def _boca(cor: str) -> str:
    """Boca fininha que ondula como som, sem virar sorriso de desenho."""
    return f"""<g transform="translate(32 52)">
  <path d="M-12 0 q3 -3 6 0 t6 0 t6 0 t6 0" fill="none" stroke="{cor}" stroke-width="2.2" stroke-linecap="round">
    <animate attributeName="d" dur="1.1s" repeatCount="indefinite"
      values="M-12 0 q3 -3 6 0 t6 0 t6 0 t6 0;
              M-12 0 q3 3 6 0 t6 0 t6 0 t6 0;
              M-12 0 q3 -2 6 0 t6 0 t6 0 t6 0;
              M-12 0 q3 2 6 0 t6 0 t6 0 t6 0;
              M-12 0 q3 -3 6 0 t6 0 t6 0 t6 0"/>
  </path>
</g>"""


def svg(cor: str = CORES[CALMO], estado: str = CALMO, tamanho: int = 72) -> str:
    """A cara do Pracinha: dois olhos em onda, boca fina e código correndo atrás."""
    intensidade = {"calmo": 0.9, "atento": 1.1, "tenso": 1.4, "fervendo": 1.9}.get(estado, 1.0)
    return f"""<svg viewBox="0 0 100 100" width="{tamanho}" height="{tamanho}" role="img"
 aria-label="Pracinha {estado}" xmlns="http://www.w3.org/2000/svg">
<style>
  .coluna{{animation: cair 2.6s linear infinite}}
  @keyframes cair{{from{{transform:translateY(0)}}to{{transform:translateY(220px)}}}}
  .cara{{animation: respirar {4.2 / intensidade:.2f}s ease-in-out infinite alternate}}
  @keyframes respirar{{from{{transform:translate(0,0) rotate(-1.2deg)}}to{{transform:translate(1.2px,-1.4px) rotate(1.4deg)}}}}
  .pisca{{animation: piscar 5.4s infinite}}
  @keyframes piscar{{0%,94%,100%{{transform:scaleY(1)}}97%{{transform:scaleY(.08)}}}}
</style>
<defs>
  <filter id="brilho" x="-30%" y="-30%" width="160%" height="160%">
    <feGaussianBlur stdDeviation="1.1" result="borrado"/>
    <feMerge><feMergeNode in="borrado"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
  <radialGradient id="veu" cx="50%" cy="45%" r="62%">
    <stop offset="55%" stop-color="#04120a" stop-opacity=".0"/>
    <stop offset="100%" stop-color="#04120a" stop-opacity=".85"/>
  </radialGradient>
</defs>
<g opacity=".45">{_codigo(cor)}</g>
<rect width="100" height="100" fill="url(#veu)"/>
<g class="cara" filter="url(#brilho)">
  <g class="pisca">{_olho(25, cor)}{_olho(75, cor)}</g>
  {_boca(cor)}
</g>
</svg>"""
