# -*- coding: utf-8 -*-
"""Gera os cards de palavra-chave (fluxo talking-head-recut do HyperFrames).

Entrada : cards.json do projeto + transcript.json (tempo por palavra)
Saida   : <pub>/cards/card-XX.html, <pub>/index.html e storyboard.json ao lado de <pub>

O video toca inteiro por baixo; cada card e um fragmento HTML com animacao declarada
(data-anim-*), compilada aqui para uma unica timeline GSAP pausada.

Uso direto (a esteira chama isto sozinha):
  python gera_cards.py --cards cards.json --transcript transcript.json --pub cards/public --dur 157.4

Formato do cards.json:
  {
    "topo": 170,                      altura (px) onde os cards comecam; padrao 170 (organico)
    "cards": [
      {"tipo": "pilula",  "de": T, "ate": T, "texto": "...", "kicker": "...", "cor": 0},
      {"tipo": "carimbo", "de": T, "ate": T, "texto": "NEGATIVO"},
      {"tipo": "titulo",  "de": T, "ate": T, "kicker": "...", "linhas": ["..", ".."], "detalhe": "..."},
                                      ("painel": true em titulo e pilula poe fundo escuro atras do texto)
      {"tipo": "lista",   "de": T, "ate": T, "kicker": "...", "itens": [{"texto": "..", "em": T}]},
      {"tipo": "dado",    "de": T, "ate": T, "numero": "100%", "rotulo": "...",
                          "extra": {"texto": "..", "em": T}}
      {"tipo": "grade",   "de": T, "ate": T, "kicker": "...", "topo": 190, "itens": [{"texto": "..", "em": T}]}
                                      (nomes em 3 colunas que acendem na fala; ex.: lista de remedios)
    ]
  }
Um tempo T e um numero (segundos) ou uma ancora na fala:
  {"palavra": "lei", "depois": 40.0, "delta": -0.1}
  = inicio da 1a palavra "lei" falada a partir de 40.0 s, menos 0,1 s.
Ancorar na palavra e o padrao: se o corte mudar, o card acompanha a fala.
"""
from __future__ import annotations
import argparse, io, json, os, re, sys

W, H, FPS = 1080, 1920, 30
CORES = ["#e11d28", "#FFD23F"]          # vermelho de destaque, amarelo de destaque
FUNDO = "rgba(10,10,12,.82)"            # off-black HB translucido


def q(t: float) -> float:
    """Tempo no limite de quadro, com 6 casas (4 casas deixam um quadro vazio entre clipes)."""
    return round(round(t * FPS) / FPS, 6)


def _norm(s: str) -> str:
    return s.lower().strip(".,!?;:\"'()")


def resolve(t, words) -> float:
    if isinstance(t, (int, float)):
        return float(t)
    alvo, depois, delta = _norm(t["palavra"]), float(t.get("depois", 0.0)), float(t.get("delta", 0.0))
    for w in words:
        if w["start"] >= depois and _norm(w["text"]) == alvo:
            return w["start"] + delta
    raise SystemExit('[cards] palavra "%s" nao encontrada na fala depois de %.1f s' % (t["palavra"], depois))


def chars(s: str) -> str:
    return "".join('<span class="char">%s</span>' % ("&nbsp;" if c == " " else c) for c in s)


def sc(cid: str) -> str:
    return '.card[data-card-id="%s"]' % cid


def wrap(cid: str, css: str, body: str) -> str:
    return '<div class="card" data-card-id="%s">\n<style>\n%s</style>\n%s</div>' % (cid, css, body)


# ---------------------------------------------------------------- os cinco tipos de card
def html_pilula(c, topo):
    cid, s, acc = c["id"], sc(c["id"]), CORES[int(c.get("cor", 0)) % len(CORES)]
    kick = '<div class="kick">%s</div>' % c["kicker"] if c.get("kicker") else ""
    css = (
        "%s .root { position:absolute; left:0; top:%dpx; width:1080px; display:flex; flex-direction:column; align-items:center; gap:10px; font-family:'Inter',sans-serif; }\n"
        "%s .kick { font-size:22px; font-weight:700; letter-spacing:.22em; color:%s; text-shadow:0 2px 8px rgba(0,0,0,.7); }\n"
        "%s .pill { display:inline-block; padding:16px 36px; border-radius:999px; background:%s; color:#fff; font-size:38px; font-weight:700; letter-spacing:.02em; border:3px solid %s; box-shadow:0 18px 50px -12px rgba(0,0,0,.6); white-space:nowrap; }\n"
    ) % (s, topo, s, acc, s, FUNDO, acc)
    if c.get("painel"):   # chamada (kicker) com fundo escuro: le sobre roupa ou fundo claro (17/11/2026)
        css += "%s .kick { background:%s; padding:6px 16px; border-radius:8px; }\n" % (s, FUNDO)
    body = '<div class="root">%s<div id="%s-pill" class="pill" data-anim="scale-pop" data-anim-at="0" data-anim-duration="0.45">%s</div></div>' % (kick, cid, c["texto"])
    return wrap(cid, css, body)


def html_carimbo(c, topo):
    cid, s = c["id"], sc(c["id"])
    css = (
        "%s .root { position:absolute; left:0; top:%dpx; width:1080px; display:flex; justify-content:center; font-family:'Inter',sans-serif; }\n"
        "%s .stamp { transform:rotate(-7deg); padding:14px 44px; border:10px solid #e11d28; border-radius:22px; color:#e11d28; font-size:104px; font-weight:700; letter-spacing:.04em; background:rgba(10,10,12,.55); text-shadow:0 4px 18px rgba(0,0,0,.7); box-shadow:0 20px 60px -10px rgba(0,0,0,.7); }\n"
    ) % (s, topo + 20, s)
    body = '<div class="root"><div id="%s-stamp" class="stamp" data-anim="scale-pop" data-anim-at="0" data-anim-duration="0.35">%s</div></div>' % (cid, c["texto"])
    return wrap(cid, css, body)


def html_titulo(c, topo):
    cid, s = c["id"], sc(c["id"])
    linhas = c["linhas"]
    lines = "".join(
        '<div class="ln" id="%s-l%d" data-anim="kinetic-chars" data-anim-at="%.2f" data-anim-duration="0.4" data-anim-stagger="0.03">%s</div>'
        % (cid, i, 0.1 + i * 0.25, chars(l)) for i, l in enumerate(linhas))
    det = ""
    if c.get("detalhe"):
        det = '<div class="det" id="%s-det" data-anim="fade-in" data-anim-at="%.2f" data-anim-duration="0.4">%s</div>' % (cid, 0.3 + len(linhas) * 0.25, c["detalhe"])
    kick = '<div class="kick">%s</div>' % c["kicker"] if c.get("kicker") else ""
    css = (
        "%s .root { position:absolute; left:40px; top:%dpx; width:1000px; display:flex; flex-direction:column; align-items:center; gap:4px; font-family:'Inter',sans-serif; text-align:center; }\n"
        "%s .kick { font-size:22px; font-weight:700; letter-spacing:.24em; color:#FFD23F; text-shadow:0 2px 8px rgba(0,0,0,.7); margin-bottom:6px; }\n"
        "%s .ln { font-size:62px; line-height:1.0; font-weight:700; color:#fff; letter-spacing:-.01em; text-shadow:0 4px 0 #0a0a0c, 0 10px 30px rgba(0,0,0,.75); }\n"
        "%s .ln:last-of-type { color:#e11d28; -webkit-text-stroke:1px rgba(255,255,255,.25); }\n"
        "%s .det { margin-top:10px; font-size:26px; font-weight:400; color:#fff; background:%s; padding:8px 20px; border-radius:12px; }\n"
    ) % (s, topo, s, s, s, s, FUNDO)
    if c.get("painel"):   # painel escuro atras do titulo: le sobre roupa ou fundo claro (17/11/2026)
        css += "%s .pan { display:flex; flex-direction:column; align-items:center; gap:4px; background:%s; padding:20px 44px 26px; border-radius:28px; border-bottom:6px solid #e11d28; box-shadow:0 22px 60px -14px rgba(0,0,0,.7); }\n" % (s, FUNDO)
        return wrap(cid, css, '<div class="root"><div class="pan">%s%s%s</div></div>' % (kick, lines, det))
    return wrap(cid, css, '<div class="root">%s%s%s</div>' % (kick, lines, det))


def html_lista(c, topo):
    cid, s = c["id"], sc(c["id"])
    items = "".join(
        '<div class="it" id="%s-i%d" data-anim="slide-in" data-anim-at="%.6f" data-anim-duration="0.35" data-anim-from="left" data-anim-distance="60"><span class="dot"></span>%s</div>'
        % (cid, i, it["_at"], it["texto"]) for i, it in enumerate(c["itens"]))
    kick = '<div class="kick">%s</div>' % c["kicker"] if c.get("kicker") else ""
    css = (
        "%s .root { position:absolute; left:48px; top:%dpx; display:flex; flex-direction:column; gap:8px; font-family:'Inter',sans-serif; }\n"
        "%s .kick { font-size:22px; font-weight:700; letter-spacing:.22em; color:#FFD23F; text-shadow:0 2px 8px rgba(0,0,0,.7); margin-bottom:4px; }\n"
        "%s .it { display:flex; align-items:center; gap:16px; padding:8px 24px 8px 16px; border-radius:12px; background:%s; color:#fff; font-size:32px; font-weight:700; border-left:8px solid #e11d28; box-shadow:0 14px 40px -12px rgba(0,0,0,.6); opacity:0; }\n"
        "%s .dot { width:14px; height:14px; border-radius:50%%; background:#FFD23F; }\n"
    ) % (s, topo, s, s, FUNDO, s)
    return wrap(cid, css, '<div class="root">%s%s</div>' % (kick, items))


def html_dado(c, topo):
    cid, s = c["id"], sc(c["id"])
    extra = ""
    if c.get("extra"):
        extra = '<div class="extra" id="%s-extra" data-anim="scale-pop" data-anim-at="%.6f" data-anim-duration="0.4">%s</div>' % (cid, c["extra"]["_at"], c["extra"]["texto"])
    css = (
        "%s .root { position:absolute; left:0; top:%dpx; width:1080px; display:flex; flex-direction:column; align-items:center; gap:8px; font-family:'Inter',sans-serif; text-align:center; }\n"
        "%s .num { font-size:150px; line-height:1; font-weight:700; color:#FFD23F; text-shadow:0 6px 0 #0a0a0c, 0 14px 40px rgba(0,0,0,.8); letter-spacing:-.03em; }\n"
        "%s .lab { font-size:28px; font-weight:700; color:#fff; background:%s; padding:8px 22px; border-radius:12px; }\n"
        "%s .extra { margin-top:8px; font-size:34px; font-weight:700; color:#fff; padding:12px 32px; border-radius:999px; border:3px solid #e11d28; background:%s; opacity:0; }\n"
    ) % (s, topo, s, s, FUNDO, s, FUNDO)
    body = ('<div class="root"><div class="num" id="%s-num" data-anim="scale-pop" data-anim-at="0" data-anim-duration="0.45">%s</div>'
            '<div class="lab" id="%s-lab" data-anim="fade-in" data-anim-at="0.3" data-anim-duration="0.35">%s</div>%s</div>') % (cid, c["numero"], cid, c["rotulo"], extra)
    return wrap(cid, css, body)


def html_grade(c, topo):
    """Grade de nomes (ex.: remedios) que entram um a um na hora da fala: o nome acende em amarelo e assenta no
    escuro com borda vermelha. 3 colunas. Aceita "topo" proprio no card (26/11/2026, video dos remedios)."""
    cid, s = c["id"], sc(c["id"])
    topo = int(c.get("topo", topo))
    cols = int(c.get("colunas", 3))
    items = "".join(
        '<div class="ch" id="%s-i%d" data-anim="chip-pop" data-anim-at="%.6f" data-anim-duration="0.35">%s</div>'
        % (cid, i, it["_at"], it["texto"]) for i, it in enumerate(c["itens"]))
    kick = '<div class="kick">%s</div>' % c["kicker"] if c.get("kicker") else ""
    css = (
        "%s .root { position:absolute; left:0; top:%dpx; width:1080px; display:flex; flex-direction:column; align-items:center; gap:14px; font-family:'Inter',sans-serif; }\n"
        "%s .kick { font-size:30px; font-weight:700; letter-spacing:.16em; color:#FFD23F; background:%s; padding:8px 22px; border-radius:10px; }\n"
        "%s .grid { display:grid; grid-template-columns:repeat(%d, 344px); gap:9px 8px; justify-content:center; }\n"
        "%s .ch { text-align:center; white-space:nowrap; padding:8px 6px; border-radius:14px; font-size:39px; font-weight:700; letter-spacing:-.02em;"
        " background:#FFD23F; color:#0a0a0c; border:3px solid #FFD23F; box-shadow:0 14px 40px -12px rgba(0,0,0,.7); opacity:0; }\n"
        "%s .ch:last-child:nth-child(3n+1) { grid-column:2; }\n"   # sobra 1 na ultima linha: centraliza
    ) % (s, topo, s, FUNDO, s, cols, s, s)
    return wrap(cid, css, '<div class="root">%s<div class="grid">%s</div></div>' % (kick, items))


TIPOS = {"pilula": html_pilula, "carimbo": html_carimbo, "titulo": html_titulo, "lista": html_lista, "dado": html_dado,
         "grade": html_grade}


# ---------------------------------------------------------------- data-anim -> GSAP
def compila_anims(frag: str, cid: str, inicio: float) -> list[str]:
    out = []
    for m in re.finditer(r'<(\w+)[^>]*\bid="([^"]+)"[^>]*\bdata-anim="([^"]+)"[^>]*>', frag):
        _, eid, kind = m.groups()
        attrs = m.group(0)

        def a(n, d=None):
            mm = re.search(r'data-anim-%s="([^"]*)"' % n, attrs)
            return mm.group(1) if mm else d
        T = q(inicio + float(a("at", "0")))
        D = float(a("duration", "0.4"))
        sel = "'.card[data-card-id=\"%s\"] #%s'" % (cid, eid)
        if kind == "fade-in":
            out.append("tl.fromTo(%s,{opacity:0},{opacity:1,duration:%s,ease:'power2.out'},%s);" % (sel, D, T))
        elif kind == "scale-pop":
            out.append("tl.fromTo(%s,{opacity:0,scale:0.6},{opacity:1,scale:1,duration:%s,ease:'back.out(1.6)'},%s);" % (sel, D, T))
        elif kind == "slide-in":
            dist, fr = float(a("distance", "80")), a("from", "left")
            ax = "x" if fr in ("left", "right") else "y"
            sg = -1 if fr in ("left", "top") else 1
            out.append("tl.fromTo(%s,{opacity:0,%s:%s},{opacity:1,%s:0,duration:%s,ease:'power2.out'},%s);" % (sel, ax, sg * dist, ax, D, T))
        elif kind == "chip-pop":   # acende em amarelo e assenta no escuro com borda vermelha (tipo grade)
            out.append("tl.fromTo(%s,{opacity:0,scale:0.6},{opacity:1,scale:1,duration:%s,ease:'back.out(1.8)'},%s);" % (sel, D, T))
            out.append("tl.to(%s,{backgroundColor:'%s',color:'#fff',borderColor:'#e11d28',duration:0.3,ease:'power1.out'},%s);" % (sel, FUNDO, q(T + 0.75)))
        elif kind == "kinetic-chars":
            st = float(a("stagger", "0.04"))
            out.append("tl.from(%s+' .char',{opacity:0,y:8,scale:0.8,duration:%s,ease:'power2.out',stagger:%s},%s);" % (sel, D, st, T))
    return out


INDEX = '''<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8" />
<style>
@font-face { font-family:"Inter"; src:url("fonts/Inter-400-latin.woff2") format("woff2"); font-weight:400; font-display:block; }
@font-face { font-family:"Inter"; src:url("fonts/Inter-700-latin.woff2") format("woff2"); font-weight:700; font-display:block; }
:root { --bg:#0a0a0c; --text:#fff; --accent-0:#e11d28; --accent-1:#FFD23F; --accent-2:#fff; --accent-3:#0a0a0c; --accent-4:#e11d28; }
* { box-sizing:border-box; }
html,body { margin:0; padding:0; width:100%%; height:100%%; overflow:hidden; background:#000; font-family:"Inter",ui-sans-serif,system-ui,sans-serif; }
#stage { position:relative; width:100%%; height:100%%; overflow:hidden; }
.video-wrapper { position:absolute; left:0; top:0; width:%(W)dpx; height:%(H)dpx; overflow:hidden; }
.video-wrapper video { width:100%%; height:100%%; object-fit:cover; }
.card-host { position:absolute; pointer-events:none; overflow:hidden; }
.card-host .card { position:relative; width:100%%; height:100%%; overflow:hidden; }
.card-host .char { display:inline-block; visibility:visible; }
</style></head>
<body>
<div id="stage" data-composition-id="talking-head-recut" data-start="0" data-duration="%(DUR)s" data-fps="%(FPS)d" data-width="%(W)d" data-height="%(H)d">
<div class="video-wrapper" id="video-wrap"><video id="bg-video" src="input-video.mp4" playsinline data-has-audio="true" data-start="0" data-duration="%(DUR)s" data-track-index="1"></video></div>
%(HOSTS)s
<script src="vendor/gsap.min.js"></script>
<script>
(function(){
const tl = window.gsap.timeline({ paused:true });
%(JS)s
window.__timelines = window.__timelines || {};
window.__timelines["talking-head-recut"] = tl;
})();
</script>
</div></body></html>'''


def gerar(cards_json: str, transcript_json: str, pub: str, dur: float, topo: int | None = None) -> list[dict]:
    spec = json.load(open(cards_json, encoding="utf-8"))
    tr = json.load(open(transcript_json, encoding="utf-8"))
    words = tr["words"] if isinstance(tr, dict) else tr
    topo = int(topo if topo is not None else spec.get("topo", 170))
    cards = []
    for n, c in enumerate(spec["cards"]):
        c = dict(c)
        c.setdefault("id", "card-%02d" % n)
        if c["tipo"] not in TIPOS:
            raise SystemExit('[cards] tipo desconhecido "%s" em %s (use: %s)' % (c["tipo"], c["id"], ", ".join(TIPOS)))
        c["startSec"], c["endSec"] = q(resolve(c["de"], words)), q(min(resolve(c["ate"], words), dur))
        if c["endSec"] - c["startSec"] < 0.8:
            raise SystemExit("[cards] %s dura menos de 0,8 s (%.2f a %.2f): nao da tempo de ler" % (c["id"], c["startSec"], c["endSec"]))
        for it in c.get("itens", []):
            it["_at"] = max(0.0, q(resolve(it["em"], words) - c["startSec"]))
        if c.get("extra"):
            c["extra"]["_at"] = max(0.0, q(resolve(c["extra"]["em"], words) - c["startSec"]))
        cards.append(c)
    cards.sort(key=lambda c: c["startSec"])
    for a, b in zip(cards, cards[1:]):
        if b["startSec"] < a["endSec"]:
            raise SystemExit("[cards] %s e %s se sobrepoem (%.2f < %.2f): dois cards no mesmo lugar ao mesmo tempo" % (a["id"], b["id"], b["startSec"], a["endSec"]))

    os.makedirs(os.path.join(pub, "cards"), exist_ok=True)
    for f in os.listdir(os.path.join(pub, "cards")):
        if f.endswith(".html"):
            os.remove(os.path.join(pub, "cards", f))
    frags, js = {}, []
    for c in cards:
        frag = TIPOS[c["tipo"]](c, topo)
        frags[c["id"]] = frag
        open(os.path.join(pub, "cards", c["id"] + ".html"), "w", encoding="utf-8", newline="\n").write(frag)
        host = "'.card-host[data-card-id=\"%s\"]'" % c["id"]
        s, e = c["startSec"], c["endSec"]
        js.append("tl.set(%s,{visibility:'visible'},%s);" % (host, s))
        js.append("tl.fromTo(%s,{opacity:0},{opacity:1,duration:0.3,ease:'power2.out'},%s);" % (host, s))
        js += compila_anims(frag, c["id"], s)
        js.append("tl.to(%s,{opacity:0,duration:0.3,ease:'power2.in'},%s);" % (host, q(e - 0.3)))
        js.append("tl.set(%s,{visibility:'hidden'},%s);" % (host, e))
    hosts = "".join(
        '<div class="card-host clip" id="host-%s" data-card-id="%s" data-start="%.6f" data-duration="%.6f" data-track-index="2" style="left:0;top:0;width:%dpx;height:%dpx;visibility:hidden;opacity:0;">%s</div>\n'
        % (c["id"], c["id"], c["startSec"], c["endSec"] - c["startSec"], W, H, frags[c["id"]]) for c in cards)
    html = INDEX % dict(W=W, H=H, FPS=FPS, DUR=dur, HOSTS=hosts, JS="\n".join(js))
    open(os.path.join(pub, "index.html"), "w", encoding="utf-8", newline="\n").write(html)
    sb = dict(schemaVersion=3,
              composition=dict(fps=FPS, width=W, height=H, durationSeconds=dur, layout="portrait", themeId="hb", seed=7),
              videoTrack=dict(sourcePath="input-video.mp4", startSec=0, endSec=dur, bounds=dict(x=0, y=0, width=W, height=H)),
              subtitles=dict(enabled=False),
              cards=[dict(id=c["id"], tipo=c["tipo"], startSec=c["startSec"], endSec=c["endSec"]) for c in cards])
    json.dump(sb, open(os.path.join(os.path.dirname(os.path.abspath(pub)), "storyboard.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return cards


def main():
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    except Exception:
        pass
    p = argparse.ArgumentParser(description="Gera os cards de palavra-chave de um projeto")
    p.add_argument("--cards", required=True)
    p.add_argument("--transcript", required=True)
    p.add_argument("--pub", required=True, help="pasta public/ da composicao")
    p.add_argument("--dur", required=True, type=float, help="duracao do video em segundos")
    p.add_argument("--topo", type=int, help="sobrepoe o 'topo' do cards.json")
    a = p.parse_args()
    cs = gerar(a.cards, a.transcript, a.pub, a.dur, a.topo)
    print("%d cards gerados" % len(cs))
    for c in cs:
        print("  %s %-8s %7.2f -> %7.2f" % (c["id"], c["tipo"], c["startSec"], c["endSec"]))


if __name__ == "__main__":
    main()
