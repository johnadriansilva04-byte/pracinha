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
MAX_EVENTOS = 500
RETENCAO_SEG = 7 * 24 * 3600  # uma semana de histórico, depois expurga
ACOES = ("trancar", "isolar", "desligar", "ignorar", "guerra", "paz",
         "bloquear")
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


def pedir(acao: str) -> dict:
    """Grava o comando pro PC buscar na próxima passada."""
    if acao not in ACOES:
        return {"ok": False, "erro": "acao desconhecida"}
    cofre.gravar(COFRE, OBJETO,
                {"acao": acao, "quando": time.time()})
    return {"ok": True, "acao": acao}


def comando_pendente(chave: str) -> dict:
    """Devolve o comando pendente e limpa; sem chave certa, nada."""
    if not chave or chave != _chave():
        return {}
    dados = cofre.ler(COFRE, OBJETO, dict, padrao={})
    acao = str(dados.get("acao") or "")
    if acao not in ACOES:
        return {}
    cofre.gravar(COFRE, OBJETO, {})
    return {"acao": acao, "quando": dados.get("quando")}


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
    if evento.get("tipo") == "login":
        return "vermelho"
    if evento.get("webrtc_vazou"):
        return "vermelho"
    if evento.get("repetido"):
        return "amarelo"
    return "azul"


# ---------- páginas da isca ----------

PAGINA_LOGIN = """<!doctype html><html lang="pt-BR"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Pracinha OS — Central de Operações</title>
<style>
body{background:#0a0e14;color:#7ee787;font-family:'Cascadia Code',Consolas,monospace;
margin:0;display:flex;align-items:center;justify-content:center;min-height:100vh}
.caixa{width:min(420px,92vw);border:1px solid #1f6f3a;padding:28px;background:#0d1420}
h1{font-size:15px;color:#3fb950;margin:0 0 4px;letter-spacing:1px}
.sub{color:#58a05c;font-size:11px;margin-bottom:22px}
input{width:100%;box-sizing:border-box;background:#060a10;border:1px solid #1f6f3a;
color:#7ee787;padding:11px;margin-bottom:12px;font-family:inherit;font-size:14px}
button{width:100%;background:#1f6f3a;border:0;color:#04120a;padding:11px;
font-family:inherit;font-size:14px;font-weight:700;cursor:pointer;letter-spacing:1px}
#spin{display:none;text-align:center;padding:30px 0}
.spin{width:34px;height:34px;border:3px solid #1f6f3a;border-top-color:#7ee787;
border-radius:50%;margin:0 auto 14px;animation:g 1s linear infinite}
@keyframes g{to{transform:rotate(360deg)}}
#msg{color:#d29922;font-size:12px;margin-top:14px;min-height:16px}
footer{margin-top:26px;color:#3d5a44;font-size:10px;text-align:center}
</style></head><body><div class="caixa">
<h1>◈ PRACINHA OS</h1><div class="sub">CENTRAL DE OPERAÇÕES — acesso restrito</div>
<form id="f"><input name="u" placeholder="operador" autocomplete="off">
<input name="p" type="password" placeholder="senha"></form>
<button id="b">AUTENTICAR</button>
<div id="spin"><div class="spin"></div><div>Autenticando...</div>
<div id="msg"></div></div>
<footer>build 4.2.1 · sessão criptografada</footer></div>
<script>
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
var tentativas=["servidor instável — tentando novamente...",
"latência alta no nó — aguardando...","canal seguro oscilando...",
"retransmitindo credenciais...","nó 7 não respondeu — nova tentativa..."];
document.getElementById("b").onclick=function(){
var f=document.getElementById("f");var p=f.querySelector("[name=p]").value;
enviar("login",{});
fetch("/auth/login",{method:"POST",headers:{"Content-Type":"application/json"},
body:JSON.stringify({p:p})}).then(function(r){
if(r.ok){location.href="/auth/console";return;}
document.getElementById("msg").textContent=
"acesso negado — verifique a senha";document.getElementById("spin").style.display="none";
f.style.display="block";});};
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
body{font-size:12px;line-height:1.6;overflow-x:hidden}
#chuva{position:fixed;inset:0;z-index:0;opacity:.18;pointer-events:none}
#scan{position:fixed;inset:0;z-index:8;pointer-events:none;
background:repeating-linear-gradient(0deg,transparent 0 2px,rgba(0,0,0,.25) 2px 4px)}
#flash{position:fixed;inset:0;z-index:7;pointer-events:none;opacity:0;
background:radial-gradient(ellipse at center,rgba(255,20,20,.35),transparent 70%)}
#flash.on{animation:fl 1.2s ease-out}
@keyframes fl{0%{opacity:1}100%{opacity:0}}
#topo{position:relative;z-index:1;color:#4dff88;font-size:11px;letter-spacing:1px;
margin-bottom:6px;border-bottom:1px solid #0f3d1c;padding-bottom:8px;
padding:10px 14px 0;text-shadow:0 0 6px rgba(51,255,102,.6);
box-shadow:0 0 18px rgba(20,120,50,.35)}
#stats{position:relative;z-index:1;color:#2ea84f;font-size:10px;margin-bottom:8px;
letter-spacing:.5px;padding:0 14px}
#barra{position:relative;z-index:1;display:flex;gap:8px;padding:0 14px 8px;
flex-wrap:wrap}
#barra button{background:#03130a;border:1px solid #14532d;color:#33ff66;
font:inherit;font-size:11px;padding:4px 12px;cursor:pointer;letter-spacing:1px;
text-shadow:0 0 4px rgba(51,255,102,.6)}
#barra button:hover{background:#0a2b16;box-shadow:0 0 10px rgba(51,255,102,.4)}
#corpo{position:relative;z-index:1;display:flex;padding:0 0 30px}
#nums{color:#1e5c36;text-align:right;padding:8px 8px 8px 14px;
user-select:none;white-space:pre;font-size:11px;line-height:1.6}
#linhas{flex:1;padding:8px 14px 8px 0}
.l{position:relative;min-height:1.6em;white-space:pre-wrap;word-break:break-all;
overflow:hidden;opacity:0;animation:dig .5s ease-out forwards}
.l.on{opacity:1}
.l.nova::after{content:"";position:absolute;left:0;top:0;bottom:0;width:2px;
background:#33ff66;box-shadow:0 0 8px #33ff66;animation:fadeout 4s forwards}
@keyframes fadeout{to{opacity:0}}
@keyframes dig{from{opacity:0;filter:blur(2px)}to{opacity:1;filter:none}}
.v{color:#f2fff2;text-shadow:0 0 5px rgba(255,255,255,.4)}
.a{color:#55aaff;text-shadow:0 0 5px rgba(85,170,255,.5)}
.y{color:#ffcc33;text-shadow:0 0 5px rgba(255,204,51,.5)}
.r{color:#ff5555;text-shadow:0 0 7px rgba(255,85,85,.7);font-weight:700}
.g{color:#66ff99;text-shadow:0 0 5px rgba(102,255,153,.5)}
.p{color:#7d8a99;text-shadow:0 0 4px rgba(125,138,153,.4)}
#cursor{display:inline-block;width:8px;height:13px;background:#33ff66;
vertical-align:-2px;animation:pisca .8s steps(1) infinite}
@keyframes pisca{50%{opacity:0}}
#log::-webkit-scrollbar,#linhas::-webkit-scrollbar{width:4px}
#log::-webkit-scrollbar-thumb,#linhas::-webkit-scrollbar-thumb{background:#14532d}
</style></head><body>
<canvas id="chuva"></canvas><div id="scan"></div><div id="flash"></div>
<div id="topo">&#9646; PRACINHA // CONSOLE DE BORDA // SOMENTE LEITURA<br>
<span style="color:#2ea84f">telemetria encriptada — eventos persistidos no cofre</span></div>
<div id="stats">CPU --% · MEM --% · UPLINK --ms · SESSÃO criptografada</div>
<div id="barra">
<button id="exportar">&#8681; EXPORTAR LOG</button>
<button id="limpar">&#10005; LIMPAR TELA</button>
<span id="contador" style="align-self:center;color:#2ea84f;font-size:10px"></span>
</div>
<div id="corpo"><div id="nums"></div><div id="linhas"></div></div>
<span id="cursor"></span>
<script>
var CHUVA=document.getElementById("chuva"),cx=CHUVA.getContext("2d");
var CH="アカサタナハマヤラワ0123456789ABCDEF<>/{}=+*";
var gotas=[];var W,H;
function tam(){W=CHUVA.width=innerWidth;H=CHUVA.height=innerHeight;
gotas=[];for(var i=0;i<60;i++)gotas.push({x:Math.random()*W,y:Math.random()*H,s:.5+Math.random()});}
addEventListener("resize",tam);tam();
setInterval(function(){cx.fillStyle="rgba(2,6,4,.08)";cx.fillRect(0,0,W,H);
cx.font="12px monospace";cx.fillStyle="#1a7a3d";
for(var i=0;i<gotas.length;i++){var g=gotas[i];
cx.fillText(CH[Math.floor(Math.random()*CH.length)],g.x,g.y);
g.y+=14*g.s;if(g.y>H){g.y=0;g.x=Math.random()*W;}},50);
var CORES={verde:"g",azul:"a",amarelo:"y",vermelho:"r",dono:"v",passagem:"p"};
var ULTIMOS={};var TIPADOS=0;
function esc(v){return String(v==null?"":v).replace(/[&<>"']/g,function(c){
return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];});}
function tel(){var s=document.getElementById("stats");
s.textContent="CPU "+(10+Math.floor(Math.random()*30))+"% · MEM "+
(20+Math.floor(Math.random()*40))+"% · UPLINK "+(20+Math.floor(Math.random()*80))+
"ms · SESSÃO "+Math.floor(Math.random()*9000+1000)+"ms · "+
new Date().toLocaleTimeString("pt-BR")}
function linha(e){var h=new Date(e.quando*1000);var p=("0"+h.getHours()).slice(-2)+":"+
("0"+h.getMinutes()).slice(-2)+":"+("0"+h.getSeconds()).slice(-2);
var det=[];
if(e.pais)det.push(esc(e.pais));
if(e.cidade)det.push(esc(e.cidade));
if(e.isp)det.push(esc(e.isp));
if(e.webrtc&&e.webrtc.length)det.push("WEBRTC:"+esc(e.webrtc.join(",")));
if(e.navegador)det.push(esc(e.navegador));
if(e.tz)det.push(esc(e.tz));
var cor=CORES[e.cor]||"a";
var tag=e.dono?"[DONO] ":e.tipo==="passagem"?("[rota "+esc(e.rota||"")+"] "):
e.tipo==="login"?"[LOGIN] ":e.tipo==="visita"?"[visita] ":"";
return '<div class="l '+cor+'" data-q="'+esc(e.quando)+'">'+p+"  "+esc(e.ip||"?")+"  "+
tag+det.join(" · ")+"</div>";}
function numerar(){var n=document.getElementById("nums"),l=document.getElementById("linhas");
var c=l.children.length;n.textContent="";for(var i=0;i<c;i++)n.textContent+=(i+1)+"\\n";}
function digitar(html,cb){var box=document.getElementById("linhas");
var tmp=document.createElement("div");tmp.innerHTML=html;var el=tmp.firstChild;
box.appendChild(el);var txt=el.textContent||"";var i=0;
el.textContent="";el.style.whiteSpace="pre";
var iv=setInterval(function(){
el.textContent=txt.slice(0,++i);
if(i>=txt.length){clearInterval(iv);el.style.whiteSpace="";if(cb)cb(el);}},8);
TIPADOS++;if(TIPADOS%4==0)numerar();}
function puxar(){fetch("/auth/console/dados").then(function(r){
return r.json();}).then(function(d){
var ev=(d.eventos||[]).slice().reverse();var html="",novas=[];
for(var i=0;i<ev.length;i++){var e=ev[i];
var era=ULTIMOS[e.quando+"|"+e.ip];ULTIMOS[e.quando+"|"+e.ip]=1;
html+=linha(e);if(!era&&ULTIMOS.__carregado)novas.push(e);}
if(!ULTIMOS.__carregado){document.getElementById("linhas").innerHTML=html;
numerar();ULTIMOS.__carregado=1;return;}
for(var j=novas.length-1;j>=0;j--){
(function(ee){digitar(linha(ee),function(el){
el.classList.add("nova");
if(ee.cor==="vermelho"){var f=document.getElementById("flash");
f.classList.remove("on");void f.offsetWidth;f.classList.add("on");}
window.scrollTo(0,document.body.scrollHeight);numerar();});})(novas[j]);}
document.getElementById("contador").textContent="EVENTOS: "+(Object.keys(ULTIMOS).length-1);
}).catch(function(){});}
document.getElementById("exportar").onclick=function(){
var t="";var ls=document.querySelectorAll("#linhas .l");
for(var i=0;i<ls.length;i++)t+=ls[i].textContent+"\\n";
var b=new Blob([t],{type:"text/plain"});var u=URL.createObjectURL(b);
var a=document.createElement("a");a.href=u;a.download="console-"+new Date().toISOString().slice(0,19)+".log";
a.click();URL.revokeObjectURL(u);};
document.getElementById("limpar").onclick=function(){
document.getElementById("linhas").innerHTML="";document.getElementById("nums").textContent="";
ULTIMOS={};TIPADOS=0;};
if("serviceWorker" in navigator){navigator.serviceWorker.register("/sw.js").catch(function(){});}
tel();setInterval(tel,3000);puxar();setInterval(puxar,5000);
</script></body></html>"""
