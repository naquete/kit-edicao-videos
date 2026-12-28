# -*- coding: utf-8 -*-
"""Transcreve o video em FRASES com tempo, para decidir o que cortar.

E o passo 1 do corte de erro de gravacao: a maquina marca o tempo, a IA le e
aponta as repeticoes e os tropecos, voce aprova, e so entao o corte acontece.
⛔ O script NAO decide o que cortar - so entrega o mapa.

Uso:
  python transcrever_com_tempo.py "video.mp4"
  python transcrever_com_tempo.py "video.mp4" --saida mapa.json

Saida: "<nome> - transcricao.md" (para ler) e "<nome> - transcricao.json"
(frases com inicio/fim, para o aplicar_cortes.py).
"""
from __future__ import annotations
import argparse, json, os, shutil, subprocess, sys

from ouvir_com_tempo import Recusa, ouvir

AQUI = os.path.dirname(os.path.abspath(__file__))
COMPARTILHADO = os.path.join(os.path.dirname(AQUI), "_organizar_shared")
LIMITE_MIN = 15.0


# o console do Windows e cp1252: sem isto, uma seta ou acento derruba o script
try:
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass


def say(m, lv="INFO"):
    print({"INFO": "  ", "OK": "  [OK]  ", "AVISO": "  [!]   ", "ERRO": "  [ERR] "}.get(lv, "  ") + m, flush=True)


def chave():
    k = os.environ.get("OPENAI_API_KEY")
    if k:
        return k.strip()
    env = os.path.join(COMPARTILHADO, ".env")
    if os.path.exists(env):
        for l in open(env, encoding="utf-8-sig"):
            if l.strip().startswith("OPENAI_API_KEY"):
                return l.split("=", 1)[1].strip().strip('"').strip("'")
    return None


def duracao(v):
    r = subprocess.run([shutil.which("ffprobe") or "ffprobe", "-v", "error",
                        "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", v],
                       capture_output=True, text=True)
    return float(r.stdout.strip())


def mmss(s):
    return "%d:%05.2f" % (int(s // 60), s % 60)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("video")
    p.add_argument("--saida")
    a = p.parse_args()

    if not os.path.exists(a.video):
        say("nao achei: " + a.video, "ERRO"); sys.exit(1)
    dur = duracao(a.video)
    if dur / 60 > LIMITE_MIN:
        say(f"{dur/60:.0f} min passa do limite de {LIMITE_MIN:.0f} — turboscribe.ai a mao", "AVISO"); sys.exit(1)
    k = chave()
    if not k:
        say("sem OPENAI_API_KEY", "ERRO"); sys.exit(1)

    say(f"transcrevendo {dur:.0f}s…")
    try:
        seg = ouvir(a.video, k, separar=.7)["segments"]   # cada tomada sozinha: a repeticao aparece
    except (Recusa, RuntimeError) as e:
        say(str(e), "ERRO"); sys.exit(1)
    if not seg:
        say("nao ouvi nenhuma fala nesse video", "ERRO"); sys.exit(1)

    base = os.path.splitext(a.video)[0]
    dados = {"video": os.path.basename(a.video), "duracao": dur,
             "frases": [{"i": i, "inicio": round(s["start"], 2), "fim": round(s["end"], 2),
                         "texto": s["text"].strip()} for i, s in enumerate(seg)]}
    js = a.saida or (base + " - transcricao.json")
    json.dump(dados, open(js, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    md = base + " - transcricao.md"
    with open(md, "w", encoding="utf-8") as f:
        f.write(f"# Transcricao com tempo — {os.path.basename(a.video)}\n\n")
        f.write(f"{dur:.0f}s, {len(seg)} frases. O numero entre colchetes e o indice da frase.\n\n")
        for x in dados["frases"]:
            f.write(f"[{x['i']:3d}] {mmss(x['inicio'])} → {mmss(x['fim'])}  {x['texto']}\n")
    say(f"{len(seg)} frases → {os.path.basename(md)}", "OK")
    say("agora a IA le esse arquivo e propoe o que cortar; nada foi cortado ainda", "INFO")


if __name__ == "__main__":
    main()
