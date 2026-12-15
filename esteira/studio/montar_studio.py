# -*- coding: utf-8 -*-
"""Monta a pasta studio/ de um projeto para abrir no HyperFrames Studio: timeline com uma faixa por
camada e play em tempo real (a "previa sem render").

Faixas (de cima para baixo na timeline do Studio):
  0 video     corte/source.mp4 (o corte com zoom, com a voz dela)
  1 legenda   legenda/rail.webm (a camada transparente que o motor-legenda ja renderiza)
  2 cards     um clipe por card de cards.json (sub-composicoes em compositions/)
  3+ extras   o que estiver em studio.json do projeto (video de recortes, efeitos de som...)

studio.json (opcional, na raiz do projeto):
  {"extras": [
     {"id": "recortes", "tipo": "video", "arquivo": "recortes/out/01-verbas.mp4", "inicio": 45.68, "faixa": 3},
     {"id": "efeitos",  "tipo": "audio", "arquivo": "som/audio/sfx.wav", "inicio": 0, "volume_db": -9, "faixa": 4}
  ],
   "velocidade": 1.2}

Os arquivos de midia entram por hard link (nao ocupam espaco de novo). O Studio edita studio/index.html;
`trazer` le de volta o tempo dos cards para o cards.json.
"""
from __future__ import annotations
import json, os, re, shutil, sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "cards"))
import gera_cards as gc  # noqa: E402

W, H, FPS = 1080, 1920, 30


def linka(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        if dst.stat().st_size == src.stat().st_size and dst.stat().st_mtime >= src.stat().st_mtime:
            return
        dst.unlink()
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def dur(p: Path) -> float:
    import subprocess
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                       capture_output=True, text=True)
    return float(r.stdout.strip())


SUB = '''<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8" /></head>
<body>
<template>
<style>
#root { position:absolute; inset:0; width:%(W)dpx; height:%(H)dpx; overflow:hidden; pointer-events:none; font-family:"Inter",sans-serif; }
#root .card { position:relative; width:100%%; height:100%%; }
#root .char { display:inline-block; }
</style>
<div id="root" data-composition-id="%(CID)s" data-width="%(W)d" data-height="%(H)d" data-duration="%(DUR).6f">
%(FRAG)s
</div>
<script>
(function(){
const tl = gsap.timeline({ paused:true });
tl.fromTo('[data-composition-id="%(CID)s"]',{opacity:0},{opacity:1,duration:0.3,ease:'power2.out'},0);
%(JS)s
tl.to('[data-composition-id="%(CID)s"]',{opacity:0,duration:0.3,ease:'power2.in'},%(FIM).6f);
window.__timelines = window.__timelines || {};
window.__timelines["%(CID)s"] = tl;
})();
</script>
</template>
</body></html>
'''

INDEX = '''<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8" />
<meta name="viewport" content="width=%(W)d, height=%(H)d" />
<title>%(NOME)s</title>
<script src="vendor/gsap.min.js"></script>
<style>
@font-face { font-family:"Inter"; src:url("fonts/Inter-400-latin.woff2") format("woff2"); font-weight:400; font-display:block; }
@font-face { font-family:"Inter"; src:url("fonts/Inter-700-latin.woff2") format("woff2"); font-weight:700; font-display:block; }
html,body { margin:0; padding:0; width:100%%; height:100%%; overflow:hidden; background:#000; }
#main { position:relative; width:%(W)dpx; height:%(H)dpx; overflow:hidden; }
#main > video { position:absolute; left:0; top:0; width:%(W)dpx; height:%(H)dpx; object-fit:cover; }
#base { z-index:1; } #legenda { z-index:2; } .card-host { z-index:3; } .extra-video { z-index:4; }
</style></head>
<body>
<div id="main" data-composition-id="main" data-start="0" data-duration="%(DUR).6f" data-fps="%(FPS)d" data-width="%(W)d" data-height="%(H)d">
<video id="base" class="clip" src="media/source.mp4" playsinline data-has-audio="true" data-start="0" data-duration="%(DUR).6f" data-track-index="0"></video>
%(LEG)s
%(HOSTS)s
%(EXTRAS)s
</div>
<script>
window.__timelines = window.__timelines || {};
window.__timelines["main"] = gsap.timeline({ paused:true });
</script>
</body></html>
'''


def montar(proj: Path) -> Path:
    st = proj / "studio"
    (st / "compositions").mkdir(parents=True, exist_ok=True)
    src = proj / "corte" / "source.mp4"
    if not src.exists():
        raise SystemExit("[studio] falta corte/source.mp4 (rode cortar e zoom)")
    D = dur(src)
    linka(src, st / "media" / "source.mp4")
    pub = proj / "cards" / "public"
    for s in ("fonts", "vendor"):
        orig = pub / s if (pub / s).exists() else AQUI.parent / "cards" / "assets" / s
        if orig.exists():
            shutil.copytree(orig, st / s, dirs_exist_ok=True)
    if not (st / "vendor" / "gsap.min.js").exists():
        (st / "vendor").mkdir(exist_ok=True)
        shutil.copy2(AQUI.parent / "cards" / "assets" / "vendor" / "gsap.min.js", st / "vendor" / "gsap.min.js")
    json.dump({"$schema": "https://hyperframes.heygen.com/schema/hyperframes.json",
               "paths": {"blocks": "compositions", "components": "compositions/components", "assets": "assets"},
               "media": {"autoProxy": True}, "authoringSkill": "talking-head-recut"},
              open(st / "hyperframes.json", "w", encoding="utf-8"), indent=2)

    # legenda: a camada transparente ja renderizada
    leg = ""
    rail = proj / "legenda" / "rail.webm"
    if rail.exists():
        linka(rail, st / "media" / "legenda.webm")
        leg = ('<video id="legenda" class="clip" src="media/legenda.webm" muted playsinline data-start="0" '
               'data-duration="%.6f" data-track-index="1"></video>' % min(D, dur(rail)))

    # cards: uma sub-composicao por card, com a animacao do gera_cards
    hosts = []
    for f in (st / "compositions").glob("card-*.html"):
        f.unlink()
    if (proj / "cards.json").exists():
        spec = json.load(open(proj / "cards.json", encoding="utf-8"))
        tr = json.load(open(proj / "transcript.json", encoding="utf-8"))
        words = tr["words"] if isinstance(tr, dict) else tr
        topo = int(spec.get("topo", 170))
        for n, c in enumerate(spec["cards"]):
            c = dict(c)
            c.setdefault("id", "card-%02d" % n)
            s, e = gc.q(gc.resolve(c["de"], words)), gc.q(min(gc.resolve(c["ate"], words), D))
            for it in c.get("itens", []):
                it["_at"] = max(0.0, gc.q(gc.resolve(it["em"], words) - s))
            if c.get("extra"):
                c["extra"]["_at"] = max(0.0, gc.q(gc.resolve(c["extra"]["em"], words) - s))
            frag = gc.TIPOS[c["tipo"]](c, topo)
            js = [l.replace("'.card[data-card-id=\"%s\"] #" % c["id"], "'#") for l in gc.compila_anims(frag, c["id"], 0.0)]
            open(st / "compositions" / (c["id"] + ".html"), "w", encoding="utf-8", newline="\n").write(
                SUB % dict(W=W, H=H, CID=c["id"], DUR=e - s, FRAG=frag, JS="\n".join(js), FIM=max(0.0, e - s - 0.3)))
            rotulo = c.get("texto") or " ".join(c.get("linhas", [])) or c.get("numero") or c["id"]
            hosts.append('<div id="host-%s" class="card-host clip" title="%s" data-composition-id="%s" '
                         'data-composition-src="compositions/%s.html" data-start="%.6f" data-duration="%.6f" '
                         'data-track-index="2" data-track-kind="graphics" data-width="%d" data-height="%d" '
                         'style="position:absolute;left:0;top:0;width:%dpx;height:%dpx;"></div>'
                         % (c["id"], rotulo.replace('"', "'"), c["id"], c["id"], s, e - s, W, H, W, H))

    # extras do studio.json
    extras = []
    cfg = json.load(open(proj / "studio.json", encoding="utf-8")) if (proj / "studio.json").exists() else {}
    for k, x in enumerate(cfg.get("extras", [])):
        arq = proj / x["arquivo"]
        if not arq.exists():
            print("[studio] aviso: %s nao existe, ficou de fora" % x["arquivo"])
            continue
        nome = "media/%s%s" % (x.get("id", "extra%d" % k), arq.suffix)
        linka(arq, st / nome)
        d = min(dur(arq), D - float(x.get("inicio", 0)))
        faixa = x.get("faixa", 3 + k)
        if x["tipo"] == "video":
            extras.append('<video id="%s" class="clip extra-video" src="%s" muted playsinline data-start="%.6f" '
                          'data-duration="%.6f" data-track-index="%d"></video>' % (x.get("id", "extra%d" % k), nome, x.get("inicio", 0), d, faixa))
        else:
            vol = 10 ** (float(x.get("volume_db", 0)) / 20)
            extras.append('<audio id="%s" src="%s" data-start="%.6f" data-duration="%.6f" data-volume="%.3f" '
                          'data-track-index="%d"></audio>' % (x.get("id", "extra%d" % k), nome, x.get("inicio", 0), d, vol, faixa))

    html = INDEX % dict(W=W, H=H, FPS=FPS, DUR=D, NOME=proj.name, LEG=leg, HOSTS="\n".join(hosts), EXTRAS="\n".join(extras))
    open(st / "index.html", "w", encoding="utf-8", newline="\n").write(html)
    return st


def trazer(proj: Path) -> list[str]:
    """Le de studio/index.html o inicio e a duracao de cada card e grava no cards.json (em segundos)."""
    html = open(proj / "studio" / "index.html", encoding="utf-8").read()
    spec = json.load(open(proj / "cards.json", encoding="utf-8"))
    tr = json.load(open(proj / "transcript.json", encoding="utf-8"))
    words = tr["words"] if isinstance(tr, dict) else tr
    D = dur(proj / "corte" / "source.mp4")
    tempos = {}
    for m in re.finditer(r'<div[^>]*\bid="host-([^"]+)"[^>]*>', html):
        tag = m.group(0)
        s = re.search(r'data-start="([\d.]+)"', tag)
        d = re.search(r'data-duration="([\d.]+)"', tag)
        if s and d:
            tempos[m.group(1)] = (float(s.group(1)), float(d.group(1)))
    mudou = []
    for n, c in enumerate(spec["cards"]):
        cid = c.get("id", "card-%02d" % n)
        if cid not in tempos:
            mudou.append("%s saiu no Studio (removido do cards.json)" % cid)
            c["_remover"] = True
            continue
        s, d = tempos[cid]
        novo_de, novo_ate = round(s, 3), round(s + d, 3)
        # so troca o que mudou no Studio; o que ficou igual mantem a ancora na palavra
        if abs(gc.q(gc.resolve(c["de"], words)) - novo_de) > 0.02:
            c["de"] = novo_de
            mudou.append("%s: inicio agora em %.2f s" % (cid, novo_de))
        if abs(gc.q(min(gc.resolve(c["ate"], words), D)) - novo_ate) > 0.02:
            c["ate"] = novo_ate
            mudou.append("%s: fim agora em %.2f s" % (cid, novo_ate))
    spec["cards"] = [c for c in spec["cards"] if not c.get("_remover")]
    shutil.copy2(proj / "cards.json", proj / "cards.antes-studio.json")
    json.dump(spec, open(proj / "cards.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return mudou


if __name__ == "__main__":
    p = Path(sys.argv[1]).resolve()
    if len(sys.argv) > 2 and sys.argv[2] == "--trazer":
        print("\n".join(trazer(p)) or "nada mudou")
    else:
        print(montar(p))
