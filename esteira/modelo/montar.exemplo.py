# Exemplo de _q/montar.py (video ficticio de 15 s sobre treino). Copie para projetos/<p>/_q/montar.py,
# troque o texto pelo do SEU video e rode DENTRO da pasta do projeto: python _q/montar.py
# Ele gera legenda.json, cards.json e som/videos/sfx/cues.json (tempos dos efeitos).
import json, re, os, shutil
if not os.path.exists('transcript.orig.json'): shutil.copy('transcript.json','transcript.orig.json')
j=json.load(open('transcript.orig.json',encoding='utf-8')); ws=j['words']
def idx(t,s): return [k for k,w in enumerate(ws) if w['text']==t and abs(w['start']-s)<0.3][0]
def junta(k,n,tx):
    ws[k]['text']=tx; ws[k]['end']=ws[k+n-1]['end']; del ws[k+1:k+n]

# 1. Correcoes da transcricao, sempre conferidas no audio. Exemplos:
#    ws[idx('1',12.40)]['text']='15'                    troca uma palavra (texto, tempo aproximado)
#    junta(idx('passar',63.01),2,'passadas')            junta 2 palavras em uma
#    ws.insert(k+1,{'text':'ou','start':49.86,'end':50.10})   palavra que o Parakeet nao ouviu
for tx,s,n in [('resultado.',2.99,'resultado?')]:
    ws[idx(tx,s)]['text']=n
j['text']=' '.join(w['text'] for w in ws)
json.dump(j,open('transcript.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
T=[w['text'] for w in ws]

# 2. Blocos da legenda, separados por |. Tem de bater palavra por palavra com a transcricao. Maximo 19 letras por bloco.
B="""Você treina|todo dia|e não vê|resultado?|Presta atenção|nesses três|erros.|Primeiro:|pular o|aquecimento.|Segundo:|dormir|pouco.|Terceiro:|não comer|proteína.|Agora me conta|nos comentários|qual desses|você comete.|E segue|para mais dicas!""".split('|')

# 3. Palavras em amarelo (escritas como estao em T). Uma ou duas por frase forte.
minors=['resultado?','erros.','aquecimento.','pouco.','proteína.','dicas!']

# 4. Cards. t(de, ate, chamada, linha) = painel com titulo; pi(de, ate, chamada, texto, cor) = pilula.
#    S("palavra", tempo) = entra nessa palavra; E("palavra", tempo) = sai quando ela comeca. Linha com no maximo 22 letras.
#    Card repete o que foi dito: nada de numero, prazo ou promessa que nao esteja na fala.
CARDS=lambda t,pi,S,E,end: [
 t(0.1,E("Presta",3.4),"VOCÊ TREINA E NÃO VÊ","RESULTADO?"),
 t(S("Presta",3.4),E("Primeiro:",5.4),"PRESTA ATENÇÃO NESSES","TRÊS ERROS"),
 t(S("Primeiro:",5.4),E("Segundo:",7.0),"ERRO 1","PULAR O AQUECIMENTO"),
 t(S("Segundo:",7.0),E("Terceiro:",8.2),"ERRO 2","DORMIR POUCO"),
 t(S("Terceiro:",8.2),E("Agora",9.8),"ERRO 3","POUCA PROTEÍNA"),
 pi(S("Agora",9.8),E("E",13.4),"ME CONTA AQUI","QUAL DESSES VOCÊ COMETE?",1),
 t(S("E",13.4),end,"SEGUE PARA","MAIS DICAS"),
]

# 5. "Ding" no fecho: tempo e palavra (DING=None para nao tocar). TOPO=205 sobe os cards para cima da cabeca.
DING=13.8; DING_PALAVRA="segue"
# TOPO=205
exec(open("_q/comum.py",encoding="utf-8").read())
