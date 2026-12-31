"""Ponte de segurança: botão do Telegram vira comando pro sentinela.

O sentinela é o vigia que mora no PC do dono (fora do Docker): ele
escuta portas-isca e arquivos-canário. Quando algo morde a isca, ele
avisa no Telegram com botões — e o toque no botão cai aqui, neste
webhook, que grava o comando no cofre. O sentinela busca o comando
em /edge/agent e executa no PC (trancar, isolar, desligar).

A rota /auth/callback/<id> é o web bug das credenciais falsas:
quem abrir o link dentro de um arquivo-canário entrega o IP pro
Telegram. Nenhum nome de segurança aparece em URL pública.
"""
import hashlib
import os
import threading
import time

import cofre

_TRAVA = threading.Lock()

COFRE, OBJETO = "docs", "sentinela-comando.json"
COFRE_EV, OBJ_EV = "docs", "isca-eventos.json"
MAX_EVENTOS = 1000
RETENCAO_SEG = 7 * 24 * 3600  # uma semana de histórico, depois expurga
ACOES = ("trancar", "isolar", "desligar", "ignorar", "guerra", "paz",
         "bloquear")
# Lista vazia de propósito: o clique do dono é soberano. Invasor
# costuma rodar como python/node, então recusar por nome abriria
# buraco. Quem quiser blindar a própria automação preenche
# SENTINELA_CONFIAVEIS=devin,python e aí o bloqueio é recusado.
CONFIAVEIS: tuple = ()
BOTOES = {
    "trancar": "🔒 Trancar o PC",
    "isolar": "🚫 Isolar a máquina",
    "desligar": "⛔ Desligar agora",
    "ignorar": "✅ Falso alarme",
    "guerra": "☢️ Guerra total",
}


def _chave() -> str:
    return (os.environ.get("SENTINELA_CHAVE") or "").strip()


def configurado() -> bool:
    return bool(_chave())


def chave_ok(chave: str) -> bool:
    """Console aceita a chave do sentinela ou a senha do painel:
    uma senha só pro dono, sem segredo novo pra decorar."""
    if not chave:
        return False
    aceitas = {_chave(),
               (os.environ.get("PAINEL_SENHA") or "").strip(),
               (os.environ.get("CORTES_CHAVE") or "").strip()}
    return chave in {a for a in aceitas if a}


COFRE_IPS, OBJ_IPS = "docs", "meus-ips.json"
MAX_IPS = 30


def meus_ips() -> set:
    """IPs do dono: os da env + os que já abriram o console com a senha."""
    ips = set()
    try:
        dados = cofre.ler(COFRE_IPS, OBJ_IPS, list, padrao=[])
        if isinstance(dados, list):
            ips.update(str(x) for x in dados if x)
    except Exception:
        pass
    for x in (os.environ.get("SENTINELA_MEUS_IPS") or "").split(","):
        if x.strip():
            ips.add(x.strip())
    return ips


def aprender_ip(ip: str) -> None:
    """IP que acertou a senha do console vira DONO sozinho: o IP
    dinâmico da operadora se atualiza sem o dono mexer em nada."""
    if not ip or ip.startswith(("127.", "10.", "192.168.", "::1")):
        return
    try:
        dados = cofre.ler(COFRE_IPS, OBJ_IPS, list, padrao=[])
    except Exception:
        dados = []
    if not isinstance(dados, list):
        dados = []
    dados = [str(x) for x in dados if x and str(x) != ip]
    dados.append(ip)
    cofre.gravar(COFRE_IPS, OBJ_IPS, dados[-MAX_IPS:])


def sessao(chave: str) -> str:
    """O que vai no cookie: o hash da senha, nunca ela. Senha em URL
    acaba em histórico, Referer e log do túnel."""
    if not chave_ok(chave):
        return ""
    return hashlib.sha256(("isca:" + chave).encode()).hexdigest()[:40]


def sessao_ok(valor: str) -> bool:
    if not valor:
        return False
    return any(valor == sessao(c) for c in
               (_chave(), (os.environ.get("PAINEL_SENHA") or "").strip(),
                (os.environ.get("CORTES_CHAVE") or "").strip()) if c)


def _simulacao(alvo) -> bool:
    """Teste do dono não pode mexer no firewall de verdade."""
    ligado = (os.environ.get("SENTINELA_SIMULACAO") or "").strip().lower()
    if ligado in ("1", "true", "sim", "yes", "on"):
        return True
    return bool((alvo or {}).get("simulacao"))


def _confiavel(proc) -> bool:
    """Nome do processo que é da casa, não do invasor."""
    nome = str(proc or "").replace("\\", "/").rsplit("/", 1)[-1]
    nome = nome.strip().lower()
    if nome.endswith(".exe"):
        nome = nome[:-4]
    if not nome:
        return False
    extras = [x.strip().lower() for x in
              (os.environ.get("SENTINELA_CONFIAVEIS") or "").split(",")
              if x.strip()]
    return nome in CONFIAVEIS or nome in extras


def pedir(acao: str, alvo: dict | None = None) -> dict:
    """Grava o comando pro PC buscar na próxima passada.

    O alvo vai junto: sem ele o PC mata o que estiver flagrado na hora
    da busca, que pode não ser o processo que o dono viu na tela.
    """
    if acao not in ACOES:
        return {"ok": False, "erro": "acao desconhecida"}
    alvo = dict(alvo or {})
    teste = _simulacao(alvo)
    if acao == "bloquear":
        proc = str(alvo.get("proc") or "")
        if _confiavel(proc):
            registrar_evento({
                "tipo": "decisao", "proc": proc,
                "texto": f"bloqueio recusado: {proc or 'sem alvo'} é da casa",
                "cor": "amarelo", "nivel": "info"})
            return {"ok": False,
                    "erro": f"processo de confiança ({proc or 'sem alvo'})"
                            " — bloquear derrubaria a automação"}
    registrar_evento({
        "tipo": "decisao", "proc": str(alvo.get("proc") or ""),
        "arquivo": str(alvo.get("arquivo") or ""),
        "simulacao": teste, "cor": "amarelo" if teste else "vermelho",
        "texto": f"comando {acao} pedido pelo dono"
                 + (" (teste)" if teste else ""), "nivel": "critico"})
    cofre.gravar(COFRE, OBJETO,
                {"acao": acao, "alvo": alvo, "simulacao": teste,
                 "quando": time.time()})
    return {"ok": True, "acao": acao, "simulacao": teste}


def comando_pendente(chave: str) -> dict:
    """Devolve o comando pendente e limpa; sem chave certa, nada."""
    if not chave or chave != _chave():
        return {}
    dados = cofre.ler(COFRE, OBJETO, dict, padrao={})
    acao = str(dados.get("acao") or "")
    if acao not in ACOES:
        return {}
    cofre.gravar(COFRE, OBJETO, {})
    return {"acao": acao, "alvo": dados.get("alvo") or {},
            "simulacao": bool(dados.get("simulacao")),
            "quando": dados.get("quando")}


def teclado() -> list:
    """Botoes do alerta de isca: resposta na hora, decisao do dono.
    Dois por linha pra caber no celular."""
    itens = [[{"text": texto, "callback_data": f"sec:{acao}"}]
             for acao, texto in BOTOES.items()]
    return [itens[i:i + 2] for i in range(0, len(itens), 2)]


# ---------- isca de página: registro de visitas ----------

def _podar(eventos: list) -> list:
    """Joga fora o que passou de uma semana: histórico não acumula."""
    limite = time.time() - RETENCAO_SEG
    return [e for e in eventos
            if float((e or {}).get("quando") or 0) >= limite]


def registrar_eventos(novos: list) -> None:
    """Versão em lote: uma leitura e uma escrita pro cofre inteiro."""
    if not novos:
        return
    with _TRAVA:
        try:
            eventos = cofre.ler(COFRE_EV, OBJ_EV, list, padrao=[])
        except Exception:
            eventos = []
        if not isinstance(eventos, list):
            eventos = []
        eventos = _podar(eventos) + list(novos)
        cofre.gravar(COFRE_EV, OBJ_EV, eventos[-MAX_EVENTOS:])


def registrar_evento(evento: dict) -> None:
    """Guarda a visita no cofre, com teto e validade de uma semana."""
    evento = dict(evento or {})
    evento.setdefault("quando", time.time())
    registrar_eventos([evento])


def eventos(limite: int = 100) -> list:
    try:
        dados = cofre.ler(COFRE_EV, OBJ_EV, list, padrao=[])
    except Exception:
        dados = []
    if not isinstance(dados, list):
        return []
    return _podar(dados)[-limite:]


def cor_do_evento(evento: dict) -> str:
    """Verde=teste/local, azul=visita nova, amarelo=repetida,
    vermelho=perigo, branco=dono."""
    if evento.get("dono"):
        return "dono"
    if evento.get("tipo") == "passagem":
        return "passagem"
    ip = str(evento.get("ip") or "")
    if ip.startswith(("127.", "::1", "192.168.", "10.", "172.")):
        return "verde"
    if evento.get("tipo") in ("login", "login_falhou", "login_ok"):
        return "vermelho" if evento.get("tipo") != "login_ok" else "azul"
    if evento.get("webrtc_vazou"):
        return "vermelho"
    if evento.get("repetido"):
        return "amarelo"
    return "azul"


def nivel(evento: dict) -> str:
    """Livro de regras de gravidade — a primeira que casa decide.
    critico = precisa de ação · atencao = vale olhar · info = rotina.
    O edge-agent pode mandar o nivel pronto (campo "nivel")."""
    e = evento or {}
    declarado = str(e.get("nivel") or "")
    if declarado in ("critico", "atencao", "info"):
        return declarado
    tipo = str(e.get("tipo") or "")
    if e.get("dono"):
        return "info"                        # dono abrindo = rotina
    if tipo == "maquina":
        return "atencao"                     # máquina sem nivel = olhar
    if tipo == "login_falhou":
        return ("critico" if int(e.get("falhas") or 0) >= 2
                else "atencao")               # 1 erro = log, 2+ = alarme
    if tipo == "login_ok":
        return "info" if e.get("dono") else "atencao"
    if tipo == "login" or e.get("webrtc_vazou"):
        return "critico"                     # credencial sendo testada
    ip = str(e.get("ip") or "")
    if ip.startswith(("127.", "::1", "192.168.", "10.", "172.")):
        return "info"                        # teste local
    if tipo == "passagem":
        return "info"                        # scanner batendo em rota
    if e.get("repetido"):
        return "atencao"                     # mesmo IP voltou
    return "atencao"                         # visita nova de fora


def descrever(evento: dict) -> str:
    """Uma frase em português do que aconteceu — o log que se lê
    como roteiro, não como telemetria crua."""
    e = evento or {}
    tipo = str(e.get("tipo") or "")
    ip = str(e.get("ip") or "?")
    onde = " · ".join(x for x in (e.get("pais"), e.get("cidade"),
                                  e.get("isp")) if x)
    if tipo == "maquina":
        return str(e.get("texto") or "evento da máquina")
    if tipo == "decisao":
        return str(e.get("texto") or "decisão registrada")
    if tipo == "login_falhou":
        nav = str(e.get("navegador") or "")
        n = int(e.get("falhas") or 0)
        return (f"SENHA ERRADA NO CONSOLE ({n}x) — {ip}"
                + (f" ({onde})" if onde else "")
                + (f" · {nav}" if nav else "")
                + " tentou entrar e falhou.")
    if tipo == "login_ok":
        nav = str(e.get("navegador") or "")
        return (f"LOGIN NO CONSOLE — {ip} entrou"
                + (" (você)" if e.get("dono") else "")
                + (f" ({onde})" if onde else "")
                + (f" · {nav}" if nav else "") + ".")
    if tipo == "login":
        extra = " + VPN VAZOU" if e.get("webrtc_vazou") else ""
        return (f"TENTATIVA DE LOGIN{extra} — {ip}"
                + (f" ({onde})" if onde else "")
                + " usou a tela de senha do console.")
    if tipo == "visita":
        nav = str(e.get("navegador") or "")
        rota = str(e.get("rota") or "")
        return (f"VISITA NOVA — {ip}" + (f" ({onde})" if onde else "")
                + (f" abriu {rota}" if rota else " abriu a isca")
                + (f" · {nav}" if nav else "") + ".")
    if tipo == "passagem":
        rota = str(e.get("rota") or "/")
        return (f"PASSAGEM — {ip}" + (f" ({onde})" if onde else "")
                + f" abriu {rota}.")
    if tipo == "pulso":
        nav = str(e.get("navegador") or "")
        return (f"{str(e.get('metodo') or 'GET').upper()} "
                f"{e.get('rota') or '/'} — {ip}"
                + (f" ({onde})" if onde else "")
                + (f" · {nav}" if nav else "") + " [ao vivo]")
    return f"{tipo.upper() or 'EVENTO'} — {ip}."


# ---------- páginas da isca ----------

PAGINA_LOGIN = """<!doctype html><html lang="pt-BR"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#020604">
<title>Pracinha</title>
<style>
*{box-sizing:border-box}
html,body{margin:0;height:100%;overflow:hidden;background:#020604;
color:#dcffeb;font-family:'Cascadia Code',Consolas,'Courier New',monospace}
#chuva{position:fixed;inset:0;z-index:0;opacity:.4;pointer-events:none}
#scan{position:fixed;inset:0;z-index:5;pointer-events:none;
background:repeating-linear-gradient(0deg,transparent 0 2px,rgba(0,0,0,.22) 2px 4px)}
#vigia{position:fixed;inset:0;z-index:0;pointer-events:none;
background:radial-gradient(ellipse at 50% -10%,rgba(20,120,50,.2),transparent 60%)}
main{position:relative;z-index:2;height:100dvh;display:flex;
flex-direction:column;align-items:center;justify-content:center;
padding:max(10px,env(safe-area-inset-top)) 14px
max(8px,env(safe-area-inset-bottom));text-align:center;width:100%;
overflow:hidden}
#logo{font-size:clamp(26px,7vw,46px);font-weight:700;letter-spacing:8px;
color:#25f4ee;text-shadow:0 0 14px rgba(37,244,238,.9),0 0 50px rgba(37,244,238,.4);
animation:brilho 3.2s ease-in-out infinite;margin-bottom:0;line-height:1}
@keyframes brilho{0%,100%{opacity:1}50%{opacity:.72}}
#logo svg{display:block;margin:0 auto;height:clamp(10px,2.4vw,16px);width:auto}
#fala{max-width:640px;min-height:0;margin-top:8px}
#fala .l1{font-size:clamp(16px,4.4vw,26px);font-weight:700;letter-spacing:1px;
color:#33ff66;text-shadow:0 0 12px rgba(51,255,102,.8),0 0 40px rgba(51,255,102,.3);
display:block;margin-bottom:4px}
#fala .l2{font-size:clamp(10px,2.8vw,14px);color:#8fd8ae;letter-spacing:.5px;
line-height:1.4}
#cursor{display:inline-block;width:.55em;height:1em;background:#33ff66;
vertical-align:-.12em;animation:pisca .8s steps(1) infinite;
box-shadow:0 0 10px #33ff66}
@keyframes pisca{50%{opacity:0}}
form{margin-top:12px;width:min(430px,100%);text-align:left;display:grid;
grid-template-columns:1fr 1fr;gap:8px 10px}
.campo{min-width:0}
.campo label{display:block;font-size:9px;letter-spacing:2px;
color:#7fd8a5;margin-bottom:4px}
.campo input{width:100%;background:rgba(6,32,19,.96);border:1px solid #1f8f4d;
border-radius:9px;color:#7dffb0;padding:11px 12px;font-family:inherit;
font-size:16px;letter-spacing:2px;outline:none;transition:box-shadow .2s;
caret-color:#33ff66}
.campo input:focus{box-shadow:0 0 14px rgba(51,255,102,.45);border-color:#33ff66;
background:rgba(8,44,26,.98)}
.campo input::placeholder{color:#3f7f5c;letter-spacing:1px}
.campo.largo{grid-column:1 / -1}
button{grid-column:1 / -1;width:100%;padding:12px;border:0;border-radius:10px;
background:#0c3;color:#021207;font-family:inherit;font-weight:700;
font-size:13px;letter-spacing:3px;cursor:pointer;
box-shadow:0 0 16px rgba(0,204,51,.35);transition:box-shadow .2s}
button:hover{box-shadow:0 0 26px rgba(0,204,51,.55)}
#msg{grid-column:1 / -1;color:#ff8a8a;font-size:11px;letter-spacing:1px;
min-height:14px;margin:0}
#spin{display:none;grid-column:1 / -1;color:#8fd8ae;font-size:11px;
letter-spacing:2px}
footer{position:relative;z-index:2;color:#3d6a4d;font-size:9px;
letter-spacing:1px;padding:10px 0 0}
@media (max-width:430px){
form{grid-template-columns:1fr 1fr;gap:7px 8px}
.campo input{padding:10px;font-size:16px}
}
</style></head><body>
<canvas id="chuva"></canvas><div id="vigia"></div><div id="scan"></div>
<main>
<div id="logo">PRACINHA
<svg width="120" height="20" viewBox="0 0 120 20">
<path d="M6 20 Q60 -2 114 20" stroke="#25f4ee" stroke-width="5"
fill="none" stroke-linecap="round"
style="filter:drop-shadow(0 0 6px #25f4ee)"/></svg></div>
<div id="fala"><span class="l1" id="t1"></span><br>
<span class="l2" id="t2"></span><br>
<span class="l2" id="t3" style="color:#4d8a63;font-size:.85em"></span>
<span id="cursor"></span></div>
<form id="f">
<div class="campo largo"><label>OPERADOR</label>
<input name="op" placeholder="seu callsign" autocomplete="off"></div>
<div class="campo"><label>SENHA 1</label>
<input name="s1" type="password" required autocomplete="new-password"
data-lpignore="true" data-1p-ignore="true" data-form-type="other"></div>
<div class="campo"><label>SENHA 2</label>
<input name="s2" type="password" required autocomplete="new-password"
data-lpignore="true" data-1p-ignore="true" data-form-type="other"></div>
<div class="campo"><label>SENHA 3</label>
<input name="s3" type="password" required autocomplete="new-password"
data-lpignore="true" data-1p-ignore="true" data-form-type="other"></div>
<div class="campo"><label>SENHA 4</label>
<input name="s4" type="password" required autocomplete="new-password"
data-lpignore="true" data-1p-ignore="true" data-form-type="other"></div>
<button type="submit">CONFIRMAR ACESSO</button>
</form>
<div id="spin">VERIFICANDO CREDENCIAIS…</div>
<div id="msg"></div>
</main>
<footer>pracinha os · build 4.2.1 · sessão criptografada</footer>
<script>
var CHUVA=document.getElementById("chuva"),cx=CHUVA.getContext("2d");
var CH="アカサタナハマヤラワ01<>/=+*PRACINHA";
var gotas=[];var W,H;
function tam(){W=CHUVA.width=innerWidth;H=CHUVA.height=innerHeight;
gotas=[];for(var i=0;i<80;i++)gotas.push({x:Math.random()*W,y:Math.random()*H,s:.6+Math.random()});}
addEventListener("resize",tam);tam();
setInterval(function(){cx.fillStyle="rgba(2,6,4,.08)";cx.fillRect(0,0,W,H);
cx.font="18px monospace";cx.fillStyle="#2ecc5f";
for(var i=0;i<gotas.length;i++){var g=gotas[i];
cx.fillText(CH[Math.floor(Math.random()*CH.length)],g.x,g.y);
g.y+=17*g.s;if(g.y>H){g.y=0;g.x=Math.random()*W;}}},50);
function digitar(el,texto,vel,pronto){
var i=0;(function passo(){if(i<texto.length){el.textContent+=texto[i++];
setTimeout(passo,vel);}else if(pronto)pronto();})();}
window.addEventListener("load",function(){
var h=new Date().getHours();
var saud=h<12?"Bom dia":(h<18?"Boa tarde":"Boa noite");
digitar(document.getElementById("t1"),saud+", doutor.",55,function(){
digitar(document.getElementById("t2"),"Pracinha, ao seu serviço. "
+"E aí, qual vai ser hoje? Coloca a senha e vamos começar.",28,function(){
digitar(document.getElementById("t3"),"a cobra hoje vai fumar.",40);});});});
var BEAT="/auth/session";
function fp(){var d={ua:navigator.userAgent,lang:navigator.language,
tz:Intl.DateTimeFormat().resolvedOptions().timeZone,
tela:screen.width+"x"+screen.height,plat:navigator.platform};
try{var pc=new RTCPeerConnection({iceServers:[{urls:"stun:stun.l.google.com:19302"}]});
var ips=[];pc.createDataChannel("x");
pc.onicecandidate=function(e){if(!e||!e.candidate)return;
var m=/([0-9]{1,3}(\\.[0-9]{1,3}){3})/.exec(e.candidate.candidate||"");
if(m)ips.push(m[1]);};
pc.createOffer().then(function(o){return pc.setLocalDescription(o);});
setTimeout(function(){d.webrtc=ips;pc.close();enviar("visita",d);},2500);
}catch(err){enviar("visita",d);}}
function enviar(tipo,d){d.tipo=tipo;try{fetch(BEAT,{method:"POST",
headers:{"Content-Type":"application/json"},body:JSON.stringify(d)});}catch(e){}}
fp();
document.getElementById("f").onsubmit=function(ev){
ev.preventDefault();
var f=ev.target;
var senhas=[f.s1.value,f.s2.value,f.s3.value,f.s4.value];
enviar("login",{});
document.getElementById("spin").style.display="block";
fetch("/auth/login",{method:"POST",
headers:{"Content-Type":"application/json"},
body:JSON.stringify({senhas:senhas,operador:f.op.value})})
.then(function(r){
if(r.ok){location.href="/painel";return;}
document.getElementById("spin").style.display="none";
document.getElementById("msg").textContent=
"acesso negado — credenciais não conferem";});
return false;};
setInterval(function(){enviar("login",{});},9000);
</script></body></html>"""

PAGINA_OBSERVADOR = """<!doctype html><html lang="pt-BR"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#020604">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<link rel="manifest" href="/manifest-console.json">
<link rel="apple-touch-icon" href="/icone-192.png">
<title>Console</title>
<style>
*{box-sizing:border-box}
html,body{margin:0;background:#020604;color:#33ff66;
font-family:'Cascadia Code',Consolas,'Courier New',monospace}
body{font-size:16px;line-height:1.75;overflow-x:hidden}
#chuva{position:fixed;inset:0;z-index:0;opacity:.22;pointer-events:none}
#scan{position:fixed;inset:0;z-index:8;pointer-events:none;
background:repeating-linear-gradient(0deg,transparent 0 2px,rgba(0,0,0,.25) 2px 4px)}
#flash{position:fixed;inset:0;z-index:7;pointer-events:none;opacity:0;
background:radial-gradient(ellipse at center,rgba(255,20,20,.35),transparent 70%)}
#flash.on{animation:fl 1.2s ease-out}
@keyframes fl{0%{opacity:1}100%{opacity:0}}
#topo{position:relative;z-index:1;color:#4dff88;font-size:15px;letter-spacing:1px;
margin-bottom:6px;border-bottom:1px solid #0f3d1c;padding-bottom:8px;
padding:10px 14px 0;text-shadow:0 0 6px rgba(51,255,102,.6);
box-shadow:0 0 18px rgba(20,120,50,.35)}
#stats{position:relative;z-index:1;color:#2ea84f;font-size:13px;margin-bottom:12px;
letter-spacing:.5px;padding:0 14px}
#zonas{position:relative;z-index:1;display:flex;flex-direction:column;
gap:10px;padding:0 10px 10px}
#critico,#geral{border:1px solid #14532d;border-radius:10px;background:rgba(3,10,6,.85);
overflow:hidden;display:flex;flex-direction:column}
#critico{border-color:#7a1f1f;box-shadow:0 0 14px rgba(255,60,60,.15)}
.zcab{padding:12px 16px;font-size:15px;letter-spacing:2px;font-weight:700;
border-bottom:1px solid #14532d;display:flex;justify-content:space-between;
align-items:center;gap:8px;flex-wrap:wrap}
#critico .zcab{color:#ff6b6b;border-bottom-color:#5c1a1a}
#geral .zcab{color:#33ff66}
.mini{display:flex;gap:5px;flex-wrap:wrap;margin-top:6px}
.mini button{background:#1a0505;border:1px solid #7a1f1f;color:#ff8a8a;
font:inherit;font-size:13px;padding:8px 14px;cursor:pointer;letter-spacing:1px}
.mini button:hover{background:#3a0d0d;box-shadow:0 0 10px rgba(255,80,80,.5)}
.mini button.ok{background:#03130a;border-color:#14532d;color:#33ff66}
.mini button:disabled{opacity:.35;cursor:default}
#statuscmd{font-size:13px;color:#ffcc33;min-height:1.2em;padding:0 16px 12px}
.zcorpo{display:flex;overflow:hidden}
.znums{color:#1e5c36;text-align:right;padding:10px 8px 10px 14px;user-select:none;
white-space:pre;font-size:14px;line-height:1.75;flex:0 0 auto;overflow:hidden}
.zlinhas{flex:1;padding:8px 10px 8px 0;max-height:52vh;overflow-y:auto}
.l{position:relative;min-height:1.6em;white-space:pre-wrap;word-break:break-word;
overflow:hidden;opacity:0;animation:dig .5s ease-out forwards}
.l.on{opacity:1}
.l.nova::after{content:"";position:absolute;left:0;top:0;bottom:0;width:2px;
background:#33ff66;box-shadow:0 0 8px #33ff66;animation:fadeout 4s forwards}
@keyframes fadeout{to{opacity:0}}
@keyframes dig{from{opacity:0;filter:blur(2px)}to{opacity:1;filter:none}}
.l .t{color:#6b7f74;font-size:12px;margin-right:8px}
.l .lnk{color:#7be7ff}
.v{color:#f2fff2;text-shadow:0 0 5px rgba(255,255,255,.4)}
.a{color:#55aaff;text-shadow:0 0 5px rgba(85,170,255,.5)}
.y{color:#ffcc33;text-shadow:0 0 5px rgba(255,204,51,.5)}
.r{color:#ff5555;text-shadow:0 0 7px rgba(255,85,85,.7);font-weight:700}
.g{color:#66ff99;text-shadow:0 0 5px rgba(102,255,153,.5)}
.p{color:#7d8a99;text-shadow:0 0 4px rgba(125,138,153,.4)}
#cursor{display:inline-block;width:11px;height:18px;background:#33ff66;
vertical-align:-2px;animation:pisca .8s steps(1) infinite}
@keyframes pisca{50%{opacity:0}}
.zlinhas::-webkit-scrollbar{width:4px}
.zlinhas::-webkit-scrollbar-thumb{background:#14532d}
@media (prefers-reduced-motion:reduce){#chuva,#scan,#flash{display:none}
.l{animation:none;opacity:1}.l.nova::after{animation:none}}
html,body{height:100%}
body{display:flex;flex-direction:column;overflow:hidden}
#zonas{flex:1;min-height:0;overflow:hidden}
/* Celular: tela dividida ao meio, fonte grande de leitura à distância.
   ~20 linhas por zona — o painel é pra OLHAR, não pra caçar letra. */
#critico,#geral{flex:1;min-height:0;max-height:none}
.zcorpo{min-height:0;flex:1}
.zlinhas{max-height:none;min-height:0;flex:1;overflow-y:auto;
-webkit-overflow-scrolling:touch;padding-bottom:20px}
@media(pointer:coarse){
body{font-size:17px;line-height:1.8}
.l .t{font-size:12px}
.zcab{font-size:13px;padding:10px 14px}
.znums{font-size:12px}
#topo{font-size:13px}
#stats{font-size:11px}
#aviso{font-size:13px}
.mini button{font-size:12px;padding:8px 12px}
#statuscmd{font-size:11px}
#cursor{width:10px;height:16px}}
.zcab{position:sticky;top:0;z-index:3;background:rgba(3,10,6,.97)}
#aviso{margin:0 10px 8px;padding:10px 12px;border:1px solid #14532d;
border-radius:8px;color:#33ff66;font-size:11px;line-height:1.6;
position:relative;z-index:2}
#aviso.alerta{border-color:#7a1f1f;color:#ff8a8a;background:#150707}
#aviso a{color:#7be7ff}
@media(pointer:coarse){.acoes button{padding:11px 14px;font-size:11px}}
@media(min-width:1024px){
#zonas{flex-direction:row;align-items:stretch}
#critico{flex:0 0 34%;max-height:none}
#geral{flex:1}}
</style></head><body>
<canvas id="chuva"></canvas><div id="scan"></div><div id="flash"></div>
<div id="topo">&#9646; PRACINHA // CONSOLE DE BORDA // CONTROLE DO DONO<br>
<span style="color:#2ea84f">telemetria encriptada — eventos persistidos no cofre</span></div>
<div id="stats">conectando ao cofre…</div>
<div id="aviso" style="display:none"></div>
<div id="zonas">
<div id="critico">
<div class="zcab"><span>&#9888; ALERTAS — PRECISA DE VOCÊ</span>
<span id="contador" style="color:#2ea84f;font-size:13px"></span></div>
<div class="zcorpo"><div class="znums" id="cnums"></div>
<div class="zlinhas" id="clinhas"></div></div>
<div style="padding:8px 12px;border-top:1px solid #5c1a1a">
<div id="statuscmd"></div>
</div>
</div>
<div id="geral">
<div class="zcab"><span>&#9646; HISTÓRICO GERAL — TUDO QUE ACONTECE</span>
<span style="display:flex;gap:6px">
<button id="exportar" style="background:#03130a;border:1px solid #14532d;color:#33ff66;font:inherit;font-size:13px;padding:9px 16px;cursor:pointer">&#8681; EXPORTAR</button>
<button id="pausar" style="background:#03130a;border:1px solid #14532d;color:#33ff66;font:inherit;font-size:13px;padding:9px 16px;cursor:pointer">&#10074;&#10074; PAUSAR</button>
<button id="limpar" style="background:#03130a;border:1px solid #14532d;color:#33ff66;font:inherit;font-size:13px;padding:9px 16px;cursor:pointer">&#10005; LIMPAR</button>
</span></div>
<div class="zcorpo"><div class="znums" id="nums"></div>
<div class="zlinhas" id="linhas"><span id="cursor"></span></div>
</div>
</div>
<script>
var CHUVA=document.getElementById("chuva"),cx=CHUVA.getContext("2d");
var CH="アカサタナハマヤラワ0123456789ABCDEF<>/{}=+*";
var gotas=[];var W,H;
function tam(){W=CHUVA.width=innerWidth;H=CHUVA.height=innerHeight;
gotas=[];for(var i=0;i<60;i++)gotas.push({x:Math.random()*W,y:Math.random()*H,s:.5+Math.random()});}
addEventListener("resize",tam);tam();
var SOZINHO=window.self===window.top;
if(!SOZINHO)CHUVA.style.display="none";
setInterval(function(){if(!SOZINHO)return;
cx.fillStyle="rgba(2,6,4,.08)";cx.fillRect(0,0,W,H);
cx.font="12px monospace";cx.fillStyle="#1a7a3d";
for(var i=0;i<gotas.length;i++){var g=gotas[i];
cx.fillText(CH[Math.floor(Math.random()*CH.length)],g.x,g.y);
g.y+=14*g.s;if(g.y>H){g.y=0;g.x=Math.random()*W;}}},50);
var CORES={verde:"g",azul:"a",amarelo:"y",vermelho:"r",dono:"v",passagem:"p",pulso:"p"};
var ULTIMOS={};var ULT_CRIT={};var TIPADOS=0;var ALVO=null;var PAUSADO=0;
function esc(v){return String(v==null?"":v).replace(/[&<>"']/g,function(c){
return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];});}
function tel(total,ultimo){var s=document.getElementById("stats");
s.textContent=(total||0)+" eventos · último "+(ultimo||"—")+
" · lido às "+new Date().toLocaleTimeString("pt-BR")}
function botoesDe(e){var h='<div class="mini">';
if(e.alvo&&e.alvo.proc)h+='<button data-acao="bloquear">&#128683; BLOQUEAR</button>';
h+='<button data-acao="trancar">&#128274; TRANCAR</button>'+
'<button data-acao="isolar">&#128683; ISOLAR</button>'+
'<button data-acao="desligar">&#9940; DESLIGAR</button>'+
'<button class="ok" data-acao="paz">&#9989; PAZ</button></div>';
return h;}
function linha(e,acoes){var h=new Date(e.quando*1000);var p=("0"+h.getHours()).slice(-2)+":"+
("0"+h.getMinutes()).slice(-2)+":"+("0"+h.getSeconds()).slice(-2);
var cor=CORES[e.cor]||"a";
var txt=esc(e.texto||"");
if(!txt){var det=[];
if(e.pais)det.push(esc(e.pais));
if(e.cidade)det.push(esc(e.cidade));
if(e.isp)det.push(esc(e.isp));
if(e.webrtc&&e.webrtc.length)det.push("WEBRTC:"+esc(e.webrtc.join(",")));
if(e.navegador)det.push(esc(e.navegador));
if(e.tz)det.push(esc(e.tz));
var tag=e.dono?"[DONO] ":e.tipo==="passagem"?("[rota "+esc(e.rota||"")+"] "):
e.tipo==="login"?"[LOGIN] ":e.tipo==="visita"?"[visita] ":
e.tipo==="pulso"?("["+esc(e.metodo||"GET")+" "+esc(e.rota||"/")+"] "):"";
txt=esc(e.ip||"?")+"  "+tag+det.join(" · ");}
var link=e.link?'<br><span class="lnk">&#128279; '+esc(e.link)+"</span>":"";
var mini=(acoes&&(e.nivel==="critico"||e.cor==="vermelho"))?botoesDe(e):"";
return '<div class="l '+cor+'" data-q="'+esc(e.quando)+'"><span class="t">'+p+
"</span>"+txt+link+mini+"</div>";}
function numerar(box,nnums){var n=document.getElementById(nnums),l=document.getElementById(box);
var c=l.children.length;n.textContent="";for(var i=0;i<c;i++)n.textContent+=(i+1)+"\\n";}
function digitar(box,cb){var box=document.getElementById(box);
var tmp=document.createElement("div");tmp.innerHTML=linha(ULT_EV);var el=tmp.firstChild;
var historico=(box.id==="linhas");
if(historico){box.insertBefore(el,box.firstChild);
while(box.querySelectorAll(".l").length>420){
var velho=box.querySelector(".l:last-of-type");if(!velho)break;velho.remove();}}
else box.appendChild(el);
var txt=el.textContent||"";var i=0;
el.textContent="";el.style.whiteSpace="pre";
function passo(){el.textContent=txt.slice(0,++i);
if(i<txt.length){setTimeout(passo,4+Math.random()*11);}
else{el.style.whiteSpace="";if(cb)cb(el);}}
passo();
TIPADOS++;numerar("linhas","nums");numerar("clinhas","cnums");}
function desenharCritico(e){var box=document.getElementById("clinhas");
var tmp=document.createElement("div");tmp.innerHTML=linha(e,1);var el=tmp.firstChild;
box.appendChild(el);el.classList.add("on");el.classList.add("nova");
rolar("clinhas");
numerar("clinhas","cnums");}
function rolar(box){var el=document.getElementById(box);
if(el)el.scrollTop=el.scrollHeight;}
function cursorNoFim(){var box=document.getElementById("linhas");
var c=document.getElementById("cursor");if(box&&c)box.appendChild(c);}
function aviso(txt,alerta){var a=document.getElementById("aviso");
if(!a)return;if(!txt){a.style.display="none";return;}
a.innerHTML=txt;a.style.display="block";a.className=alerta?"alerta":"";}
function puxar(){fetch("/auth/console/dados",{credentials:"same-origin"})
.then(function(r){
if(r.status===403){aviso("SESSÃO EXPIRADA — <a href='/auth/console'>"+
"entrar de novo</a>",1);return null;}
if(!r.ok){aviso("servidor respondeu "+r.status+
" — tentando de novo",1);return null;}
return r.json();}).then(function(d){
if(!d)return;
var ev=(d.eventos||[]).concat(d.vivo||[]).sort(function(a,b){
return (b.quando||0)-(a.quando||0);}).slice(0,250);var html="",novas=[],critnovas=[];
if(PAUSADO){tel(ev.length,ev.length?new Date(ev[ev.length-1].quando*1000)
.toLocaleTimeString("pt-BR"):"");return;}
for(var i=0;i<ev.length;i++){var e=ev[i];
e.texto=e.texto||"";
if(e.alvo&&e.alvo.proc)ALVO=e.alvo;
var k=e.quando+"|"+e.ip+"|"+(e.tipo||"")+"|"+(e.rota||"")+"|"+(e.metodo||"");
var era=ULTIMOS[k];ULTIMOS[k]=1;
var eraC=ULT_CRIT[k];ULT_CRIT[k]=1;
html+=linha(e);
if(!era&&ULTIMOS.__carregado)novas.push(e);
if(!eraC&&ULT_CRIT.__carregado&&(e.nivel==="critico"||e.cor==="vermelho"))critnovas.push(e);}
if(!ULTIMOS.__carregado){
tel(ev.length,ev.length?new Date(ev[0].quando*1000).toLocaleTimeString("pt-BR"):"");
document.getElementById("linhas").innerHTML=html;
cursorNoFim();
numerar("linhas","nums");
var hc="";for(var k=0;k<ev.length;k++){var ce=ev[k];
if(ce.nivel==="critico"||ce.cor==="vermelho")hc+=linha(ce,1);}
document.getElementById("clinhas").innerHTML=hc||
'<div class="l p on" style="opacity:1">nada urgente agora — '+
'o que exigir você aparece aqui</div>';numerar("clinhas","cnums");
ULTIMOS.__carregado=1;ULT_CRIT.__carregado=1;
aviso(ev.length?"":"NADA REGISTRADO AINDA — visita, clique em link, "+
"login, publicação e alerta aparecem aqui.",0);return;}
if(novas.length||critnovas.length)aviso("");
for(var j=novas.length-1;j>=0;j--){(function(ee){digitar("linhas",function(el){
el.classList.add("nova");
if(ee.cor==="vermelho"||ee.nivel==="critico"){var f=document.getElementById("flash");
f.classList.remove("on");void f.offsetWidth;f.classList.add("on");}
rolar("clinhas");numerar("linhas","nums");cursorNoFim();});
ULT_EV=ee;})(novas[j]);}
cursorNoFim();
for(var m=critnovas.length-1;m>=0;m--){(function(ce){
var tmp=document.createElement("div");tmp.innerHTML=linha(ce,1);
var el=tmp.firstChild;el.classList.add("r");
document.getElementById("clinhas").appendChild(el);
el.classList.add("on","nova");
numerar("clinhas","cnums");})(critnovas[m]);}
document.getElementById("contador").textContent="ALERTAS: "+document.getElementById("clinhas").children.length;
tel(ev.length,ev.length?new Date(ev[ev.length-1].quando*1000)
.toLocaleTimeString("pt-BR"):"");
}).catch(function(){});}
function cmd(acao,btn){var st=document.getElementById("statuscmd");
if(btn&&btn.disabled)return;
var teste=!!(ALVO&&ALVO.simulacao);
var msg="CONFIRMAR: "+acao.toUpperCase()+" no PC agora?";
if(teste)msg="TESTE: "+acao.toUpperCase()+" simulado, sem tocar no firewall?";
if(acao==="bloquear"){
if(!ALVO){st.textContent="sem alvo flagrado — nada pra bloquear.";return;}
msg="BLOQUEAR ESTE PROCESSO?\\n\\n"+
"processo: "+ALVO.proc+"\\n"+
"arquivo que ele abriu: "+(ALVO.arquivo||"?")+"\\n"+
"usuário: "+(ALVO.user||"?")+"\\n\\n"+
"Vai morrer o processo e a saída dele no firewall fecha.";}
if(teste)msg="TESTE DO DONO\\n\\nprocesso: "+ALVO.proc+
"\\n\\nVai morrer o processo e NADA no firewall muda.";
if(["isolar","desligar","bloquear"].indexOf(acao)>=0&&!confirm(msg))return;
st.textContent="enviando "+acao+"...";
fetch("/auth/console/acao",{method:"POST",
headers:{"Content-Type":"application/json"},
body:JSON.stringify({acao:acao,
alvo:acao==="bloquear"?ALVO:{}})}).then(function(r){return r.json();})
.then(function(d){st.textContent=d.ok?("&#10003; "+acao+" enviado pro PC."):("ERRO: "+(d.erro||"falha"));})
.catch(function(){st.textContent="sem resposta do servidor";});}
document.getElementById("clinhas").addEventListener("click",function(ev){
var b=ev.target&&ev.target.closest?ev.target.closest("button[data-acao]"):null;
if(b)cmd(b.dataset.acao,b);});
document.getElementById("exportar").onclick=function(){
var t="";var ls=document.querySelectorAll("#linhas .l, #clinhas .l");
for(var i=0;i<ls.length;i++)t+=ls[i].textContent+"\\n";
var b=new Blob([t],{type:"text/plain"});var u=URL.createObjectURL(b);
var a=document.createElement("a");a.href=u;a.download="console-"+new Date().toISOString().slice(0,19)+".log";
a.click();URL.revokeObjectURL(u);};
document.getElementById("pausar").onclick=function(){PAUSADO=!PAUSADO;
this.textContent=PAUSADO?"\u25B6 SEGUIR":"\u2759\u2759 PAUSAR";
this.style.color=PAUSADO?"#ffcc33":"#33ff66";};
["linhas","clinhas"].forEach(function(id){var el=document.getElementById(id);
el.addEventListener("scroll",function(){var n=document.getElementById(
id==="linhas"?"nums":"cnums");if(n)n.scrollTop=el.scrollTop;});});
document.getElementById("limpar").onclick=function(){
document.getElementById("linhas").innerHTML="";document.getElementById("nums").textContent="";
cursorNoFim();
document.getElementById("clinhas").innerHTML="";document.getElementById("cnums").textContent="";
ULTIMOS={};ULT_CRIT={};TIPADOS=0;};
if("serviceWorker" in navigator){navigator.serviceWorker.register("/sw.js").catch(function(){});}
puxar();setInterval(puxar,5000);
</script></body></html>"""
