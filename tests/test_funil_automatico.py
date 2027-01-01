import pathlib, sys, tempfile, types
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
from novo import webhook

class Cfg:
    ig_id="999"; ig_token="x"; graph_url="https://graph.example/v1"; dry_run=False
    data_dir=pathlib.Path(tempfile.mkdtemp())
class Fila:
    def __init__(self): self.objetos={}; self.vistos=[]
    def _ler_objeto(self,nome,arq,opcional=False): return list(self.objetos.get(nome,[]))
    def _gravar_objeto(self,nome,arq,dados):
        self.objetos[nome]=list(dados)
        if nome==webhook.OBJETO_VISTOS: self.vistos=self.objetos[nome]
    def publicados(self): return [{"legenda":"Comenta a palavra MEME que eu te mando o resto no direct.","recibos":{"instagram":"111"}}]
class Reg:
    def __init__(self): self.linhas=[]
    def gravar(self,*a): self.linhas.append(a)

def novo():
    fila,reg=Fila(),Reg()
    at=webhook.Atendente(Cfg(),fila,reg)
    enviados=[]
    at._responder_privado=lambda cid,txt:(enviados.append(("direct",cid)) or (200,{}))
    at._responder_publico=lambda cid,txt:(enviados.append(("publico",cid)) or (200,{}))
    return at,fila,reg,enviados

COM={"id":"c1","texto":"MEME","autor":"fulano","autor_id":"42","media_id":"111"}

# 1 varredura atende sem webhook, só publico (direct só quando chamar)
at,fila,reg,env=novo()
at._comentarios_da_media=lambda mid:[dict(COM)]
r=at.varrer(); assert r=={"medias":1,"comentarios":1,"atendidos":1,"erro":""},r
assert env==[("publico","c1")],env
# 2 varredura de novo nao duplica
r=at.varrer(); assert len(env)==1,env
# 3 erro nao queima etapa: falha 1x, proxima varredura entrega
at,fila,reg,env=novo()
falhas=[1]
def publico(cid,txt):
    if falhas[0]: falhas[0]-=1; raise RuntimeError("Meta 400")
    env.append(("publico",cid)); return 200,{}
at._responder_publico=publico
at._comentarios_da_media=lambda mid:[dict(COM)]
at.varrer(); assert env==[],env
assert fila.vistos[0]["etapas"]==[] and fila.vistos[0]["tentativas"]["publico"]==1,fila.vistos
at.varrer(); assert env==[("publico","c1")],env
# 4 propria resposta nao dispara; palavra errada nao dispara
at,fila,reg,env=novo()
at.atender_comentarios([{"id":"c2","texto":"@x gancho. Te chamei no direct","autor":"el","autor_id":"999","media_id":"111"},
                        {"id":"c3","texto":"oi","autor":"fulano","autor_id":"42","media_id":"111"}])
assert env==[]
print("4/4 ok")

# 5 midia apagada (400) nao aborta varredura das outras
at,fila,reg,env=novo()
fila.publicados=lambda:[{"legenda":"Comenta a palavra MEME x","recibos":{"instagram":"111"}},
                        {"legenda":"Comenta a palavra MEME x","recibos":{"instagram":"apagada"}}]
def comentarios(mid):
    if mid=="apagada": raise RuntimeError("HTTP Error 400")
    return [dict(COM)]
at._comentarios_da_media=comentarios
r=at.varrer(); assert r["atendidos"]==1, r
# a mídia morta fica gravada e fora do erro: não vira ERRO_ALTO a cada volta
assert "apagada" in fila.objetos.get(webhook.OBJETO_MORTAS,[]), fila.objetos
print("5/5 ok")

# 6 midia apagada devolvendo 410 Gone: morta igual, sem ERRO_ALTO
at,fila,reg,env=novo()
fila.publicados=lambda:[{"legenda":"Comenta a palavra MEME x","recibos":{"instagram":"111"}},
                        {"legenda":"Comenta a palavra MEME x","recibos":{"instagram":"sumida"}}]
def comentarios410(mid):
    if mid=="sumida": raise RuntimeError("HTTP Error 410: Gone")
    return [dict(COM)]
at._comentarios_da_media=comentarios410
r=at.varrer(); assert r["atendidos"]==1 and r["erro"]=="", r
assert "sumida" in fila.objetos.get(webhook.OBJETO_MORTAS,[]), fila.objetos
print("6/6 ok")
