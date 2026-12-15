# Parte comum do montar.py (executada no fim dele, com ws, T, B, minors, CARDS e DING ja definidos).
# Enquadramento muito fechado (boca ate y~1100): cards de chamada + UMA linha, topo 1165, entre a boca e a legenda (y~1325).
# Card em cima da boca? Definir TOPO=205 no montar.py: sobe os cards para cima da cabeca.
# DING = tempo (s) e DING_PALAVRA = palavra do fecho onde toca o "ding" (ou DING=None para nao tocar).
lines=[b.split(' ') for b in B]
flat=[x for l in lines for x in l]
assert flat==T, [(k,a,b) for k,(a,b) in enumerate(zip(flat,T)) if a!=b][:3]
assert max(map(len,B))<=19, max(B,key=len)
for m in minors: assert m in T,m
json.dump({"dna":"anchor-destaque","width":1080,"height":1920,"fps":30,"lines":lines,"minors":minors},open('legenda.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
norm=lambda s: re.sub(r'[^\wáéíóúâêôãõçà%º-]','',s.lower())
def at(p,dep=0):
    return [w['start'] for w in ws if norm(w['text'])==norm(p) and w['start']>=dep][0]
def P(p,dep=None,delta=None):
    d={"palavra":p}
    if dep is not None: d["depois"]=dep
    if delta is not None: d["delta"]=delta
    return d
end=round(ws[-1]['end']-0.08,2)
t=lambda de,ate,k,l: dict(tipo="titulo",painel=True,de=de,ate=ate,kicker=k,linhas=[l])
def pi(de,ate,k,tx,c):
    d=dict(tipo="pilula",de=de,ate=ate,texto=tx,cor=c)
    if k: d["kicker"]='<span style="display:inline-block;background:rgba(10,10,12,.82);padding:6px 16px;border-radius:8px">%s</span>'%k
    else: d["painel"]=True
    return d
M=globals().get('MAPA',lambda x:x)   # corte refeito: tempos do montar.py sao do base antigo
S=lambda p,d: P(p,round(M(d)-0.15,2),-0.05)
E=lambda p,d: P(p,round(M(d)-0.15,2),-0.1)
C=CARDS(t,pi,S,E,end)
for c in C:
    for l in c.get('linhas',[]): assert len(l)<=22,l
json.dump({"topo":globals().get("TOPO",1165),"cards":[{"id":"card-%02d"%k,**c} for k,c in enumerate(C)]},open('cards.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
cues=[("impact",0.0,-1),("sparkle",0.06,-6),("whoosh_in",0.14,-4)]
for c in C[1:]:
    t0=at(c['de']['palavra'],c['de'].get('depois',0))+c['de'].get('delta',0)
    cues.append(("whoosh_in",round(t0-0.06,3),-4))
if DING is not None: cues.append(("ding",round(at(globals().get("DING_PALAVRA",""),M(DING)-0.15)-0.18,3),0))
os.makedirs('som/videos/sfx',exist_ok=True)
json.dump({"dur":round(ws[-1]['end']+0.5,1),"bpm":100,"fps":30,"music":{},"cues":[{"type":a,"t":t_,"gain":g} for a,t_,g in cues]},open('som/videos/sfx/cues.json','w'),indent=0)
print(len(lines),'blocos;',len(C),'cards;',len(cues),'efeitos; fim',end)
