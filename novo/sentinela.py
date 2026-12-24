"""Ponte de segurança: botão do Telegram vira comando pro sentinela.

O sentinela é o vigia que mora no PC do dono (fora do Docker): ele
escuta portas-isca e arquivos-canário. Quando algo morde a isca, ele
avisa no Telegram com botões — e o toque no botão cai aqui, neste
webhook, que grava o comando no cofre. O sentinela busca o comando
em /sentinela/comando e executa no PC (trancar, isolar, desligar).

A rota /isca/<id> é o web bug das credenciais falsas: quem abrir o
link dentro de um arquivo-canário entrega o IP pro Telegram.
"""
import os
import time

import cofre

COFRE, OBJETO = "docs", "sentinela-comando.json"
COFRE_EV, OBJ_EV = "docs", "isca-eventos.json"
MAX_EVENTOS = 500
ACOES = ("trancar", "isolar", "desligar")
BOTOES = {
    "trancar": "🔒 Trancar o PC",
    "isolar": "🚫 Isolar a máquina",
    "desligar": "⛔ Desligar agora",
}


def _chave() -> str:
    return (os.environ.get("SENTINELA_CHAVE") or "").strip()


def configurado() -> bool:
    return bool(_chave())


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
    """Botoes do alerta de isca: resposta na hora, decisao do dono."""
    return [[{"text": texto, "callback_data": f"sec:{acao}"}
             for acao, texto in BOTOES.items()]]


# ---------- isca de página: registro de visitas ----------

def registrar_evento(evento: dict) -> None:
    """Guarda a visita no cofre, com teto pra não inchar."""
    evento = dict(evento or {})
    evento.setdefault("quando", time.time())
    try:
        eventos = cofre.ler(COFRE_EV, OBJ_EV, list, padrao=[])
    except Exception:
        eventos = []
    if not isinstance(eventos, list):
        eventos = []
    eventos.append(evento)
    cofre.gravar(COFRE_EV, OBJ_EV, eventos[-MAX_EVENTOS:])


def eventos(limite: int = 100) -> list:
    try:
        dados = cofre.ler(COFRE_EV, OBJ_EV, list, padrao=[])
    except Exception:
        dados = []
    if not isinstance(dados, list):
        return []
    return dados[-limite:]


def cor_do_evento(evento: dict) -> str:
    """Verde=teste/local, azul=visita nova, amarelo=repetida, vermelho=perigo."""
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
var f=document.getElementById("f");f.style.display="none";
document.getElementById("spin").style.display="block";
enviar("login",{});
var i=0;setInterval(function(){
document.getElementById("msg").textContent=tentativas[i++%tentativas.length];
if(i%3==0)enviar("login",{});},9000);};
</script></body></html>"""

PAGINA_OBSERVADOR = """<!doctype html><html lang="pt-BR"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Console</title>
<style>
body{background:#000;color:#33ff66;font-family:'Cascadia Code',Consolas,monospace;
margin:0;padding:14px;font-size:12px;line-height:1.55}
#topo{color:#888;font-size:11px;margin-bottom:10px;border-bottom:1px solid #1a3a1a;
padding-bottom:8px}
.l{white-space:pre-wrap;word-break:break-all}
.v{color:#33ff66}.a{color:#55aaff}.y{color:#ffcc33}.r{color:#ff5555}.g{color:#66ff99}
</style></head><body>
<div id="topo">PRACINHA OS // console — atualiza a cada 5s</div>
<div id="log"></div>
<script>
var CORES={verde:"g",azul:"a",amarelo:"y",vermelho:"r"};
var CHAVE=new URLSearchParams(location.search).get("chave")||"";
function fmt(ts){var d=new Date(ts*1000);return d.toLocaleString("pt-BR");}
function linha(e){var h=new Date(e.quando*1000);var p=("0"+h.getHours()).slice(-2)+":"+
("0"+h.getMinutes()).slice(-2)+":"+("0"+h.getSeconds()).slice(-2);
var det=[];
if(e.pais)det.push(e.pais);
if(e.cidade)det.push(e.cidade);
if(e.webrtc&&e.webrtc.length)det.push("WEBRTC:"+e.webrtc.join(","));
if(e.navegador)det.push(e.navegador);
var cor=CORES[e.cor]||"a";
return '<div class="l '+cor+'">'+p+'  '+(e.ip||"?")+"  "+
(e.tipo==="login"?"[LOGIN] ":"")+(e.tipo==="visita"?"[visita] ":"")+
det.join(" · ")+"</div>";}
function puxar(){fetch("/auth/console/dados?chave="+CHAVE).then(function(r){
return r.json();}).then(function(d){
var ev=(d.eventos||[]).slice().reverse();
document.getElementById("log").innerHTML=ev.map(linha).join("");
window.scrollTo(0,document.body.scrollHeight);}).catch(function(){});}
puxar();setInterval(puxar,5000);
</script></body></html>"""
