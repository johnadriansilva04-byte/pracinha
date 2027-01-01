"""Uma cara só pro app inteiro: painel, redes e telas de canal.

Antes cada página tinha o seu CSS copiado, e o dono via três produtos
diferentes (e no celular tudo amontoado no canto). Aqui fica a casca
única: tela cheia sem rolagem de página, conteúdo centralizado,
código correndo no fundo e o player de vídeo dentro do próprio app.
"""
import html


def _esc(valor):
    return html.escape(str(valor if valor is not None else ""))


NAV = [
    ("producao", "PRODUÇÃO"),
    ("videos", "VÍDEOS"),
    ("redes", "REDES"),
    ("logs", "LOGS"),
    ("sistema", "SISTEMA"),
]

CSS = """
:root{
--fundo:#03080a;--fundo2:#04120c;--linha:#0f4a2c;--linha2:#127a45;
--verde:#31ffa8;--verde2:#0af27c;--ciano:#5ef1ff;--rosa:#ff3ea5;
--ambar:#ffc14d;--texto:#dcffeb;--fraco:#7fb79a;--preto:#021207;
--sombra:0 0 24px rgba(49,255,168,.22);
}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
::selection{background:rgba(49,255,168,.28);color:#f2fff2}
html,body{height:100%;overflow:hidden;background:var(--fundo)}
body{margin:0;color:var(--texto);font-family:'Cascadia Code',ui-monospace,
Consolas,'Courier New',monospace;font-size:13px;height:100dvh;
display:grid;grid-template-rows:auto auto minmax(0,1fr) auto;
padding:max(8px,env(safe-area-inset-top)) max(10px,env(safe-area-inset-right))
max(6px,env(safe-area-inset-bottom)) max(10px,env(safe-area-inset-left))}
#chuva{position:fixed;inset:0;z-index:0;opacity:.7;pointer-events:none}
#vigia{position:fixed;inset:0;z-index:0;pointer-events:none;
background:radial-gradient(ellipse at 50% -20%,rgba(20,180,90,.22),transparent 62%),
linear-gradient(180deg,rgba(0,0,0,.5),transparent 30%,rgba(0,0,0,.55))}
#scan{position:fixed;inset:0;z-index:1;pointer-events:none;opacity:.32;
background:repeating-linear-gradient(0deg,transparent 0 3px,rgba(0,0,0,.28) 3px 6px)}

/* ---------- topo ---------- */
header{position:relative;z-index:3;display:flex;align-items:center;
justify-content:space-between;gap:10px;padding:2px 2px 6px;min-width:0}
.marca{display:flex;align-items:center;gap:10px;min-width:0;flex:1 1 auto;
overflow:hidden}
.avatar{width:clamp(38px,9vw,54px);height:clamp(38px,9vw,54px);
flex:0 0 auto;border-radius:14px;overflow:hidden;border:1px solid var(--linha2);
box-shadow:0 0 16px rgba(49,255,168,.3),inset 0 0 12px rgba(0,0,0,.6)}
.avatar svg{width:100%;height:100%;display:block}
.marca h1{margin:0;font-size:clamp(18px,4.6vw,26px);letter-spacing:.22em;
line-height:1;color:var(--verde);white-space:nowrap;
text-shadow:0 0 10px rgba(49,255,168,.85),0 0 34px rgba(49,255,168,.4)}
.marca .sub{margin:3px 0 0;font-size:9px;letter-spacing:.34em;
color:var(--fraco);text-transform:uppercase;white-space:nowrap;
overflow:hidden;text-overflow:ellipsis}
.selo{flex:0 0 auto;padding:5px 10px;white-space:nowrap;border-radius:999px;font-size:10px;
font-weight:700;letter-spacing:.18em;border:1px solid var(--linha2);
color:var(--verde);background:rgba(3,20,10,.8);
box-shadow:0 0 14px rgba(49,255,168,.28),inset 0 0 10px rgba(49,255,168,.1)}
.selo.erro{color:#ff8080;border-color:#7a1f1f;background:#180606;
box-shadow:0 0 14px rgba(255,64,64,.3);animation:pisca 1.1s steps(1) infinite}
@keyframes pisca{50%{opacity:.45}}

/* ---------- abas ---------- */
nav{position:relative;z-index:3;display:grid;grid-auto-flow:column;
grid-auto-columns:1fr;gap:6px;padding:0 2px 8px;min-width:0}
nav a{border:1px solid var(--linha);border-radius:9px;padding:8px 2px;
text-align:center;text-decoration:none;font-weight:700;font-size:10px;
letter-spacing:.12em;color:var(--fraco);background:rgba(4,18,12,.85);
transition:color .18s,box-shadow .18s,border-color .18s,background .18s;
white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
nav a:hover{color:var(--verde);border-color:var(--linha2)}
nav a.on{color:var(--preto);border-color:var(--verde2);background:linear-gradient(
180deg,var(--verde),var(--verde2));box-shadow:0 0 18px rgba(10,242,124,.45)}

/* ---------- palco ---------- */
main{position:relative;z-index:2;min-height:0;height:100%;
display:grid;grid-template-rows:minmax(0,1fr)}
.aba{display:none;min-height:0;height:100%}
.aba.on{display:grid;min-height:0;gap:10px;
animation:entra .32s ease-out;grid-auto-rows:minmax(0,auto)}
@keyframes entra{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}

/* ---------- cards ---------- */
.card.vazia,.card.curto{flex:0 0 auto;align-self:start}
.card.vazia .vazio{margin:0;color:var(--fraco);font-size:11px;letter-spacing:.08em}
.card{position:relative;display:flex;flex-direction:column;gap:7px;
background:linear-gradient(160deg,rgba(6,26,16,.94),rgba(3,14,9,.94));
border:1px solid var(--linha);border-radius:14px;padding:12px 13px;
min-width:0;min-height:0;overflow:hidden;
box-shadow:inset 0 1px 0 rgba(49,255,168,.08),0 10px 26px rgba(0,0,0,.45);
transition:border-color .2s,box-shadow .2s}
.card:hover{border-color:var(--linha2);box-shadow:var(--sombra),
inset 0 1px 0 rgba(49,255,168,.12)}
.card::before,.card::after{content:"";position:absolute;width:12px;height:12px;
border:2px solid var(--verde);opacity:.55;pointer-events:none}
.card::before{left:-1px;top:-1px;border-right:0;border-bottom:0;
border-radius:14px 0 0 0}
.card::after{right:-1px;bottom:-1px;border-left:0;border-top:0;
border-radius:0 0 14px 0}
.card h2{flex:0 0 auto;margin:0;font-size:10px;letter-spacing:.24em;color:var(--ciano);
text-transform:uppercase;display:flex;align-items:center;gap:8px;
text-shadow:0 0 10px rgba(94,241,255,.45)}
.card h2::before{content:"▍";color:var(--verde);text-shadow:0 0 10px var(--verde)}
.card.erro{border-color:#7a1f1f;background:linear-gradient(160deg,
rgba(30,6,6,.95),rgba(14,4,4,.95))}
.card.erro h2{color:#ff7b7b}
.card.erro h2::before{color:#ff4d4d}

/* ---------- lado a lado ---------- */
.colunas{display:grid;grid-template-columns:minmax(0,1.05fr) minmax(0,1fr);
gap:10px;min-height:0;height:100%;grid-auto-rows:minmax(0,1fr)}
.pilha{display:grid;grid-auto-rows:min-content;gap:10px;min-height:0;
align-content:start;overflow:hidden}
.pilha.rola{flex:1 1 auto;overflow-y:auto;overscroll-behavior:contain;
padding-right:2px;display:grid;grid-auto-rows:min-content;align-content:start}
.vazio{color:var(--fraco);font-size:11px;letter-spacing:.06em;margin:6px 0}

/* ---------- fila / linhas ---------- */
.linha{display:grid;grid-template-columns:auto minmax(0,1fr) auto;
gap:10px;align-items:center;padding:8px 0;align-self:start;
border-top:1px solid #0c3a22}
.linha:first-of-type{border-top:0;padding-top:2px}
.linha img{width:38px;height:52px;object-fit:cover;border-radius:8px;
border:1px solid var(--linha);background:#03130a;display:block}
.linha .vazioThumb{width:38px;height:52px;border-radius:8px;
border:1px dashed var(--linha);display:grid;place-items:center;
font-size:9px;color:#2f6b50}
.linha b{display:block;font-size:12px;font-weight:600;line-height:1.35;
color:#eafff3;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;
-webkit-box-orient:vertical}
.linha small{display:block;color:var(--fraco);font-size:9px;letter-spacing:.1em;
margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.toca{border:1px solid var(--linha2);border-radius:8px;padding:7px 10px;
background:rgba(3,20,12,.9);color:var(--verde);font-family:inherit;
font-size:9px;font-weight:700;letter-spacing:.14em;cursor:pointer;
transition:box-shadow .18s,color .18s}
.toca:hover{box-shadow:0 0 14px rgba(49,255,168,.4)}
.chips{display:flex;flex-wrap:wrap;gap:6px;align-content:flex-start;
align-items:flex-start}
.chip{display:inline-flex;align-items:center;gap:6px;border:1px solid var(--linha);
border-radius:999px;padding:5px 10px;font-size:9px;letter-spacing:.1em;
color:#b9f4d2;background:rgba(3,20,12,.75);white-space:nowrap}
.chip b{color:var(--ciano);font-size:10px}
.chip.hoje{border-color:var(--linha2);box-shadow:0 0 10px rgba(49,255,168,.16)}

/* ---------- destaque ---------- */
.destaque{display:grid;gap:5px;align-content:start;
grid-auto-rows:min-content;flex:1 1 auto;min-height:0}
.destaque .quando{color:var(--ciano);font-size:11px;letter-spacing:.12em;
font-weight:700;text-shadow:0 0 10px rgba(94,241,255,.5)}
.destaque b.tema{font-size:clamp(15px,4vw,20px);line-height:1.25;color:#f2fff2}
.destaque .conta{font-size:11px;letter-spacing:.14em;color:var(--verde);
text-shadow:0 0 12px rgba(49,255,168,.5)}
.destaque .meta{font-size:10px;letter-spacing:.1em;color:var(--fraco)}

/* ---------- redes ---------- */
.canais{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);
gap:8px;min-width:0;align-content:start;grid-auto-rows:min-content}
.canal{position:relative;display:grid;gap:5px;justify-items:center;
overflow:hidden;
padding:10px 6px;border:1px solid var(--linha);border-radius:12px;
text-decoration:none;color:inherit;background:radial-gradient(ellipse at 50% 0%,
color-mix(in srgb,var(--cor) 22%,transparent),rgba(3,14,9,.9) 70%);
transition:transform .18s,box-shadow .18s,border-color .18s;min-width:0}
.canal:hover{transform:translateY(-2px);border-color:var(--cor);
box-shadow:0 0 20px color-mix(in srgb,var(--cor) 45%,transparent)}
.canal .ponto{width:9px;height:9px;border-radius:50%;background:var(--cor);
box-shadow:0 0 10px var(--cor),0 0 22px var(--cor)}
.canal .nome{font-size:9px;font-weight:700;letter-spacing:.1em;
color:var(--cor);text-align:center;overflow:hidden;text-overflow:ellipsis;
max-width:100%}
.canal .est{font-size:7px;letter-spacing:.06em;color:var(--fraco);
text-transform:uppercase;text-align:center;max-width:100%;
overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.canal .est.ok{color:var(--verde)}
.canal .est.fora{color:#ff8b8b}
.canal .nums{display:flex;gap:6px;font-size:7px;color:var(--fraco);
letter-spacing:.04em;flex-wrap:wrap;justify-content:center}
.canal .nums b{color:#f2fff2;font-size:10px}

/* ---------- cockpit do painel ---------- */
.painelGrid{display:grid;gap:10px;min-height:0;height:100%;
grid-template-columns:repeat(4,minmax(0,1fr));
grid-template-rows:minmax(0,1fr)}
@media (max-width:1199px){
.painelGrid{grid-template-columns:repeat(2,minmax(0,1fr));
grid-template-rows:repeat(2,minmax(0,1fr))}
}
.capaGrande{flex:1 1 auto;min-height:0;border-radius:10px;overflow:hidden;
border:1px solid var(--linha);background:#04120c;display:grid;
place-items:center}
.capaGrande img{width:100%;height:100%;object-fit:cover;display:block}
.capaGrande span{font-size:9px;letter-spacing:.16em;color:#2f6b50}
@media (max-width:719px){
.painelGrid{grid-template-columns:minmax(0,1fr);grid-template-rows:none;
grid-auto-rows:auto;height:auto;overflow-y:auto;overscroll-behavior:contain}
.capaGrande{aspect-ratio:16/9;flex:0 0 auto}
}
/* ---------- produção: métricas e fluxo ---------- */
#aba-producao.on{display:grid;gap:10px;min-height:0;overflow:hidden;
grid-template-rows:minmax(0,1fr) auto}
.fluxo{display:grid;gap:7px;min-height:0;overflow-y:auto;
overscroll-behavior:contain}
.etapa{display:grid;grid-template-columns:10px minmax(0,1fr) auto;gap:10px;
align-items:center;padding:8px 10px;border:1px solid var(--linha);
border-radius:12px;background:rgba(3,20,14,.55)}
.etapa .ponto{width:8px;height:8px;border-radius:50%;background:currentColor;
box-shadow:0 0 10px currentColor}
.etapa b{display:block;font-size:11px;letter-spacing:.1em;color:#eafff2}
.etapa small{display:block;font-size:9px;color:var(--fraco);margin-top:2px}
.etapa .n{font-size:19px;font-weight:700;color:#31ffa8;line-height:1;
text-shadow:0 0 12px rgba(49,255,168,.45)}
.etapa.roteiro{color:#8f9dff}
.etapa.forno{color:#ffb547}
.etapa.fila{color:#31ffa8}
.etapa.noar{color:#25f4ee}
.gradeDia{display:flex;align-items:center;gap:6px;flex-wrap:wrap;
margin-top:9px;border-top:1px solid rgba(49,255,168,.14);padding-top:8px}
.gradeDia .rotulo{font-size:8px;letter-spacing:.16em;color:var(--fraco);
white-space:nowrap}
.canalNum{display:grid;grid-template-columns:repeat(3,1fr);gap:3px;
margin-top:7px;width:100%;border-top:1px solid rgba(49,255,168,.14);
padding-top:6px}
.canalNum div{text-align:center;min-width:0}
.canalNum b{display:block;font-size:13px;color:#eafff2;line-height:1.15;
overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.canalNum span{font-size:7.5px;letter-spacing:.06em;color:var(--fraco);
white-space:nowrap}
.canalNum i{font-style:normal}
.canalNum em{font-style:normal;margin-left:2px}
.segue{display:flex;flex-wrap:wrap;gap:5px}
/* ---------- números ---------- */
.num{display:flex;gap:18px;flex-wrap:wrap;margin:2px 0}
.num div{text-align:center;min-width:56px}
.num b{display:block;font-size:19px;color:#f2fff2;line-height:1.1;
text-shadow:0 0 10px rgba(49,255,168,.45)}
.num span{font-size:8px;letter-spacing:.16em;color:var(--fraco)}
.nums{display:flex;gap:6px;font-size:7px;color:var(--fraco);flex-wrap:wrap;
justify-content:center}
.nums div{text-align:center}
.nums b{display:block;font-size:10px;color:#f2fff2}
.nums span{font-size:7px;letter-spacing:.04em}
#aba-redes.soltinho{grid-template-rows:auto minmax(0,1fr) auto;height:100%}
#aba-producao.com-erro{grid-template-rows:auto minmax(0,1fr) auto}
#aba-producao.com-erro .painelGrid{height:auto;min-height:0}
.card.erro p{margin:0;font-size:11px;line-height:1.5;color:#ffb3b3;
word-break:break-word;max-height:3.1em;overflow:hidden}
@media (max-width:719px){
#aba-redes.soltinho{grid-template-rows:none;grid-auto-rows:auto;
overflow-y:auto;height:auto}
}
/* ---------- vídeos ---------- */
details.recolhido>summary{cursor:pointer;list-style:none;font-size:10px;
letter-spacing:.24em;color:var(--ciano);padding:2px 0}
details.recolhido>summary::-webkit-details-marker{display:none}
details.recolhido>summary::before{content:"▸ ";color:var(--verde);
text-shadow:0 0 10px var(--verde)}
details.recolhido[open]>summary::before{content:"▾ "}
.gradeVideos{display:grid;gap:12px;min-height:0;flex:1 1 auto;
grid-template-columns:repeat(auto-fill,minmax(150px,196px));
justify-content:center;align-content:start;overflow-y:auto;
overscroll-behavior:contain;padding:2px}
.video{position:relative;display:grid;gap:0;border:1px solid var(--linha);
border-radius:12px;overflow:hidden;background:#04120c;cursor:pointer;
padding:0;text-align:left;font-family:inherit;color:inherit;
transition:transform .18s,box-shadow .18s,border-color .18s}
.video:hover{transform:translateY(-2px);border-color:var(--ciano);
box-shadow:0 0 20px rgba(94,241,255,.35)}
.video .poster{position:relative;aspect-ratio:9/16;width:100%;
background:linear-gradient(160deg,#062018,#020a06);display:grid;
place-items:center;overflow:hidden}
.video .poster img{width:100%;height:100%;object-fit:cover;display:block}
.video .poster .play{position:absolute;width:38px;height:38px;border-radius:50%;
border:1px solid var(--verde);display:grid;place-items:center;color:var(--verde);
background:rgba(2,18,7,.7);box-shadow:0 0 18px rgba(49,255,168,.5);
font-size:13px;padding-left:3px}
.video .info{padding:7px 8px}
.video .info b{display:block;font-size:10px;line-height:1.35;color:#eafff3;
overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.video .info span{display:block;font-size:8px;letter-spacing:.1em;
color:var(--fraco);margin-top:3px}
/* toque sem delay de 300ms e sem zoom acidental no duplo toque */
a,button,.mod,.video,.canal,.fchip,.zbtn,.toca,.sysgrid a{
touch-action:manipulation}
:focus-visible{outline:2px solid var(--verde);outline-offset:2px;
border-radius:6px}
@media (prefers-reduced-motion:reduce){
#chuva,#vigia,#scan{display:none}
*,*::before,*::after{animation-duration:.01ms !important;
animation-iteration-count:1 !important;
transition-duration:.01ms !important}}
.video .seloVideo{position:absolute;top:6px;left:6px;font-size:8px;
letter-spacing:.1em;padding:2px 6px;border-radius:999px;
background:rgba(2,18,7,.85);border:1px solid var(--linha2);color:var(--verde)}

/* ---------- player dentro do app ---------- */
#tela{position:fixed;inset:0;z-index:40;display:none;place-items:center;
padding:14px;background:rgba(1,6,4,.9);backdrop-filter:blur(6px)}
#tela.on{display:grid;animation:entra .22s ease-out}
#tela .caixa{position:relative;width:min(520px,100%);max-height:100%;
display:grid;gap:8px}
#tela video{width:100%;min-height:42dvh;max-height:min(80dvh,820px);
object-fit:contain;border-radius:14px;border:1px solid var(--linha2);
background:#000;box-shadow:0 0 30px rgba(49,255,168,.3)}
#tela .titulo{font-size:11px;letter-spacing:.1em;color:var(--ciano);
text-align:center;padding-right:34px;text-align:left}
#tela .fecha{position:absolute;top:-6px;right:-4px;width:34px;height:34px;
border-radius:50%;border:1px solid var(--linha2);background:rgba(3,20,12,.95);
color:var(--verde);font-size:15px;cursor:pointer;font-family:inherit;
box-shadow:0 0 14px rgba(49,255,168,.4)}
#tela .semVideo{color:var(--fraco);font-size:12px;text-align:center;padding:24px}

/* ---------- botões de ação ---------- */
.acoes{display:grid;grid-auto-flow:column;gap:8px;min-width:0}
.acoes button,.acoes a{border:1px solid var(--linha2);border-radius:10px;
padding:10px;background:rgba(3,20,12,.9);color:var(--verde);
font-family:inherit;font-size:10px;font-weight:700;letter-spacing:.14em;
text-align:center;text-decoration:none;cursor:pointer;
transition:box-shadow .18s,background .18s,color .18s;min-width:0;
white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.acoes .forte{background:linear-gradient(180deg,var(--verde),var(--verde2));
border-color:var(--verde2);color:var(--preto)}
.acoes button:hover,.acoes a:hover{box-shadow:0 0 16px rgba(49,255,168,.4)}
.acoes .forte:hover{box-shadow:0 0 22px rgba(10,242,124,.55)}
.acoes button[disabled]{opacity:.6;cursor:progress}
.msg{font-size:10px;letter-spacing:.06em;color:var(--fraco);margin:0;
line-height:1.45;min-height:2.2em;padding:7px 10px;border-radius:9px;
border:1px solid transparent;background:transparent}
.msg:empty{display:none}
.msg.ok{color:#b6ffd8;border-color:var(--linha2);background:rgba(6,40,22,.85)}
.msg.erro{color:#ffc9c9;border-color:#7a1f1f;background:rgba(40,8,8,.9)}
iframe.logs{width:100%;height:100%;flex:1 1 auto;min-height:0;border:1px solid var(--linha);
border-radius:12px;background:#020a06}
pre.logs{display:block;overflow:auto;white-space:pre-wrap;word-break:break-all;
background:#020604;padding:8px;font-size:11px;line-height:1.5;margin:0;
width:100%;height:100%;min-height:0;border:1px solid var(--linha);
border-radius:12px}
.sysgrid{display:grid;gap:8px;
grid-template-columns:repeat(auto-fit,minmax(120px,1fr))}
.sysgrid a{display:grid;place-items:center;gap:3px;border:1px solid var(--linha);
border-radius:10px;padding:12px 8px;text-decoration:none;color:var(--verde);
font-size:10px;font-weight:700;letter-spacing:.12em;text-align:center;
background:rgba(3,20,12,.85);transition:box-shadow .18s,border-color .18s}
.sysgrid a:hover{border-color:var(--linha2);box-shadow:0 0 16px rgba(49,255,168,.35)}
.sysgrid a small{color:var(--fraco);font-size:8px;font-weight:400;
letter-spacing:.04em}
footer{position:relative;z-index:3;color:#3f7d5f;font-size:9px;
letter-spacing:.08em;padding-top:5px;text-align:center;white-space:nowrap;
overflow:hidden;text-overflow:ellipsis}

/* ---------- celular: uma coluna, tudo cabe ---------- */
@media (max-width:719px){
.gradeVideos{grid-template-columns:repeat(auto-fill,minmax(128px,1fr));
justify-content:stretch;gap:9px}
.canais{grid-auto-flow:row;grid-auto-columns:auto;
grid-template-columns:repeat(auto-fit,minmax(84px,1fr));
grid-auto-rows:min-content}
.colunas{grid-template-columns:minmax(0,1fr);grid-auto-rows:auto;
height:auto;overflow-y:auto;overscroll-behavior:contain}
.pilha{overflow:visible}
nav a{font-size:9px;letter-spacing:.06em;padding:9px 0}
header{gap:8px}
/* Celular: o painel é pra olhar de longe, não pra caçar letra miúda. */
.num b{font-size:23px}
.num span{font-size:9px}
.video .info b{font-size:12px}
.video .info span{font-size:8px}
.card h2{letter-spacing:.12em}
footer{font-size:8.5px}
/* Painel no celular: rola, mas nada cortado. */
main{height:auto;min-height:0;overflow-y:auto;overscroll-behavior:contain}
.aba.on{grid-auto-rows:max-content}
#aba-producao.on{grid-template-rows:none;grid-auto-rows:max-content;
height:auto;overflow:visible}
.painelGrid{grid-auto-rows:max-content}
.card{height:auto}
.fluxo{overflow:visible}
.canais{grid-template-columns:repeat(2,minmax(0,1fr))}
.canalNum b{font-size:12px}
.canalNum em{display:none}
.canal .est{font-size:6.5px}
footer{white-space:normal;line-height:1.6;
background:linear-gradient(180deg,transparent,rgba(3,8,10,.92) 45%)}
}
@media (max-height:850px){
.etapa{padding:4px 8px;gap:6px}
.etapa small+small{display:none}
.etapa .n{font-size:16px}
}
@media (prefers-reduced-motion:reduce){
*{animation:none!important;transition:none!important}
#chuva{display:none}
}
"""


CHUVA = """
(function(){
var c=document.getElementById("chuva");if(!c)return;
var x=c.getContext("2d"),GLIFOS="アイウエオカキクケコサシスセソタチツテトナニヌネノ01<>/=+*#$%&@PRACINHA:-_",
    colunas=[],passo=0,W=0,H=0,tamFonte=0;
function medir(){
  W=c.width=Math.floor(innerWidth*devicePixelRatio);
  H=c.height=Math.floor(innerHeight*devicePixelRatio);
  c.style.width=innerWidth+"px";c.style.height=innerHeight+"px";
  tamFonte=Math.round((innerWidth<520?19:26)*devicePixelRatio);
  x.font="700 "+tamFonte+"px ui-monospace,monospace";
  var n=Math.ceil(W/(tamFonte*0.86));
  colunas=[];
  for(var i=0;i<n;i++){
    colunas.push({y:Math.random()*-H,
                  v:(1.1+Math.random()*1.9)*tamFonte*0.42,
                  brilho:Math.random()<0.22});
  }
}
addEventListener("resize",medir,{passive:true});medir();
function quadro(){
  x.fillStyle="rgba(3,8,10,0.075)";x.fillRect(0,0,W,H);
  x.font="700 "+tamFonte+"px ui-monospace,monospace";
  for(var i=0;i<colunas.length;i++){
    var col=colunas[i],px=i*tamFonte*0.92+tamFonte*0.2;
    var g=GLIFOS[(Math.random()*GLIFOS.length)|0];
    // cabeça clara: dá o brilho de terminal de verdade
    x.fillStyle=col.brilho?"rgba(215,255,238,1)":"rgba(64,255,178,0.95)";
    x.shadowColor="rgba(49,255,168,0.85)";x.shadowBlur=col.brilho?16:9;
    x.fillText(g,px,col.y);
    x.shadowBlur=0;x.fillStyle="rgba(10,242,124,0.6)";
    x.fillText(GLIFOS[(Math.random()*GLIFOS.length)|0],px,col.y-tamFonte*0.95);
    col.y+=col.v;
    if(col.y>H+tamFonte*2){col.y=Math.random()*-H*0.4;
      col.v=(0.9+Math.random()*1.6)*tamFonte*0.42;
      col.brilho=Math.random()<0.22;}
    if(Math.random()<0.012)col.brilho=!col.brilho;
  }
  passo=requestAnimationFrame(quadro);
}
quadro();
document.addEventListener("visibilitychange",function(){
  if(document.visibilityState==="hidden"){cancelAnimationFrame(passo);}
  else{passo=requestAnimationFrame(quadro);}
});
})();
"""


PLAYER = """
(function(){
var tela=document.getElementById("tela");if(!tela)return;
var caixa=tela.querySelector("video"),titulo=tela.querySelector(".titulo"),
    mapa={};
document.querySelectorAll("[data-video]").forEach(function(el){
  mapa[el.getAttribute("data-video")]={
    url:el.getAttribute("data-url")||"",tema:el.getAttribute("data-tema")||""};});
function abrir(id){
  var v=mapa[id];if(!v)return;
  if(v.url&&caixa){
    caixa.src=v.url;caixa.play().catch(function(){});
  }
  if(titulo)titulo.textContent=v.tema;
  tela.classList.add("on");
  tela.setAttribute("aria-hidden","false");
  if(history.replaceState)history.replaceState(null,"","#ver-"+id);
}
function fechar(){
  tela.classList.remove("on");tela.setAttribute("aria-hidden","true");
  if(caixa){caixa.pause();caixa.removeAttribute("src");caixa.load();}
  if(history.replaceState)history.replaceState(null,"",location.pathname);
}
document.addEventListener("click",function(ev){
  var alvo=ev.target.closest("[data-video]");
  if(alvo){ev.preventDefault();abrir(alvo.getAttribute("data-video"));return;}
  if(ev.target.closest("#tela .fecha")||ev.target===tela){fechar();}
});
document.addEventListener("keydown",function(ev){
  if(ev.key==="Escape")fechar();});
if(location.hash.indexOf("#ver-")===0)abrir(location.hash.slice(5));
})();
"""


def tela_player():
    """Camada do player: o vídeo abre aqui dentro, sem aba nova."""
    return (
        '<div id="tela" aria-hidden="true" role="dialog" aria-modal="true">'
        '<div class="caixa">'
        '<button class="fecha" type="button" aria-label="fechar">✕</button>'
        '<p class="titulo"></p>'
        '<video controls playsinline preload="none"></video>'
        "</div></div>")


def chuva_canvas():
    return ('<canvas id="chuva" aria-hidden="true"></canvas>'
            '<div id="vigia" aria-hidden="true"></div>'
            '<div id="scan" aria-hidden="true"></div>')


def nav(ativo="producao", itens=None):
    """Abas do app: uma página só, troca sem recarregar e sem aba nova.

    Página fora do painel (ex.: /redes) passa hrefs de verdade: a aba
    leva pra rota, não pra uma âncora que não existe ali.
    """
    links = []
    for item in (itens or NAV):
        chave, rotulo = item[0], item[1]
        href = item[2] if len(item) > 2 else f"#{chave}"
        classe = ' class="on"' if chave == ativo else ""
        links.append(f'<a href="{href}" data-aba="{chave}"{classe} '
                     f'role="tab" aria-selected="{"true" if chave == ativo else "false"}">'
                     f"{rotulo}</a>")
    return f'<nav role="tablist" aria-label="Seções">{"".join(links)}</nav>'


SCRIPT_ABAS = """
document.querySelectorAll("nav a[data-aba]").forEach(function(a){
  a.addEventListener("click",function(ev){
    ev.preventDefault();
    document.querySelectorAll(".aba").forEach(function(e){
      e.classList.toggle("on",e.id==="aba-"+a.dataset.aba);});
    document.querySelectorAll("nav a[data-aba]").forEach(function(e){
      var on=e===a;e.classList.toggle("on",on);
      e.setAttribute("aria-selected",on?"true":"false");});
    document.body.dataset.aba=a.dataset.aba;
    if(history.replaceState)history.replaceState(null,"","#"+a.dataset.aba);
  });});
(function(){
  var h=(location.hash||"").replace("#","");
  var alvo=document.querySelector('nav a[data-aba="'+h+'"]');
  if(alvo)alvo.click();
})();
"""


def casca(titulo, corpo, ativo="producao", extra_css="", extra_js="",
          itens_nav=None, mostra_nav=True, cabecalho="", rodape=""):
    """Documento completo: cabeça, fundo animado, casca e scripts.

    A página não rola: nav, main e rodapé fecham em 100dvh e cada
    card recorta o seu conteúdo.
    """
    nav_html = nav(ativo, itens_nav) if mostra_nav else ""
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#03080a">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black">
<title>{_esc(titulo)} — Pracinha</title>
<style>{CSS}{extra_css}</style></head>
<body data-aba="{_esc(ativo)}">
{chuva_canvas()}
{cabecalho}
{nav_html}
<main>{corpo}</main>
{rodape}
{tela_player()}
<script>{CHUVA}{PLAYER}{SCRIPT_ABAS}{extra_js}</script>
</body></html>"""
