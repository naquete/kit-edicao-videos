# -*- coding: utf-8 -*-
"""Gera as variacoes de formato de um video, a partir de um master so.

  reels / tiktok / shorts  1080x1920 (9:16)
  feed                     1080x1350 (4:5) - o que ocupa mais tela no feed
  quadrado                 1080x1080
  tv                       1920x1080 (16:9)

Quando o material ja esta na proporcao pedida, NAO reenquadra: so ajusta a
escala. Quando precisa mudar a proporcao, o padrao e CORTAR pelo centro
(mantem a pessoa grande na tela); --modo caixa poe barra no lugar de cortar.

Uso:
  python formatar.py "video.mp4" --formato reels
  python formatar.py "video.mp4" --formato feed --modo caixa
  python formatar.py "video.mp4" --formato reels feed quadrado
"""
from __future__ import annotations
import argparse, os, shutil, subprocess, sys

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"

TAMANHOS = {
    "reels": (1080, 1920), "tiktok": (1080, 1920), "shorts": (1080, 1920),
    "feed": (1080, 1350), "quadrado": (1080, 1080), "tv": (1920, 1080),
}


# o console do Windows e cp1252: sem isto, uma seta ou acento derruba o script
try:
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass


def say(m, lv="INFO"):
    print({"INFO": "  ", "OK": "  [OK]  ", "AVISO": "  [!]   ", "ERRO": "  [ERR] "}.get(lv, "  ") + m, flush=True)


def dimensoes(v):
    r = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v:0",
                        "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", v],
                       capture_output=True, text=True)
    w, h = r.stdout.strip().split("x")[:2]
    return int(w), int(h)


def filtro(lo, ao, ld, ad, modo):
    """cortar: escala pelo lado que falta e corta o excesso pelo centro.
       caixa : escala inteiro dentro do quadro e preenche com preto suave."""
    if modo == "caixa":
        return (f"scale={ld}:{ad}:force_original_aspect_ratio=decrease,"
                f"pad={ld}:{ad}:(ow-iw)/2:(oh-ih)/2:color=#0a0a0c,setsar=1")
    return (f"scale={ld}:{ad}:force_original_aspect_ratio=increase,"
            f"crop={ld}:{ad},setsar=1")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("video")
    p.add_argument("--formato", nargs="+", default=["reels"], choices=sorted(TAMANHOS))
    p.add_argument("--modo", choices=["cortar", "caixa"], default="cortar")
    p.add_argument("--pasta")
    a = p.parse_args()

    if not os.path.exists(a.video):
        say("nao achei: " + a.video, "ERRO"); sys.exit(1)

    lo, ao = dimensoes(a.video)
    base, ext = os.path.splitext(os.path.basename(a.video))
    pasta = a.pasta or os.path.dirname(os.path.abspath(a.video))
    say(f"origem: {lo}x{ao}")

    for f in a.formato:
        ld, ad = TAMANHOS[f]
        saida = os.path.join(pasta, f"{base} [{f} {ld}x{ad}]{ext or '.mp4'}")
        mesma = abs((lo / ao) - (ld / ad)) < 0.01
        if mesma and (lo, ao) == (ld, ad):
            say(f"{f}: ja esta em {ld}x{ad}, nada a fazer", "AVISO"); continue
        vf = filtro(lo, ao, ld, ad, a.modo)
        r = subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", a.video,
                            "-vf", vf, "-c:v", "libx264", "-crf", "20", "-preset", "medium",
                            "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", saida],
                           capture_output=True, text=True)
        if r.returncode != 0:
            say(f"{f}: FALHOU - " + r.stderr.strip()[:200], "ERRO"); continue
        aviso = "" if mesma else f"  ({'cortado' if a.modo == 'cortar' else 'com barra'})"
        say(f"{f}: {os.path.basename(saida)}{aviso}", "OK")


if __name__ == "__main__":
    main()
