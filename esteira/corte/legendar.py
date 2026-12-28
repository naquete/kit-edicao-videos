# -*- coding: utf-8 -*-
"""Legenda automatica no ritmo da fala, gravada no video (estilo Reels).

Transcreve pela OpenAI e tira do audio o tempo de cada palavra (ouvir_com_tempo.py,
ao lado deste; o whisper-1 sai do ar em 26/02/2027) e monta um .ass que o ffmpeg
grava no video. Chave: variavel de ambiente OPENAI_API_KEY (opcional; a esteira usa o Parakeet local).
Regra: audio ate 15 min vai para a API; acima disso, TurboScribe.

Uso:
  python legendar.py "video.mp4"
  python legendar.py "video.mp4" --palavras 3 --tamanho 92 --so-srt
  python legendar.py "video.mp4" --fonte "Arial Black"

Saida: "<nome> (legendado).mp4" + o .ass ao lado, para ajuste fino a mao.
"""
from __future__ import annotations
import argparse, os, re, shutil, subprocess, sys

from ouvir_com_tempo import Recusa, ouvir

AQUI = os.path.dirname(os.path.abspath(__file__))
COMPARTILHADO = os.path.join(os.path.dirname(AQUI), "_organizar_shared")
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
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


def ouvir_palavras(v, k):
    """palavras com tempo, sem a pontuacao: na legenda ela so atrapalha"""
    try:
        r = ouvir(v, k)
    except (Recusa, RuntimeError) as e:
        say(str(e), "ERRO"); sys.exit(1)
    return [dict(w, word=p) for w in r["words"] if (p := w["word"].strip(".,;:!?…\"'“”‘’()[]—–-"))]


def blocos(palavras, por_bloco, letras):
    """Junta as palavras em blocos curtos. Quebra tambem quando ha pausa > 0.6s,
    senao a legenda atravessa o corte e fica dessincronizada, e quando o bloco
    passaria de `letras`, senao ele sai cortado dos lados da tela."""
    out, atual = [], []
    for w in palavras:
        if atual and (len(atual) >= por_bloco or w["start"] - atual[-1]["end"] > 0.6
                      or len(" ".join(x["word"] for x in atual + [w])) > letras):
            out.append(atual); atual = []
        atual.append(w)
    if atual:
        out.append(atual)
    return out


def t(s):
    h = int(s // 3600); m = int(s % 3600 // 60); seg = s % 60
    return "%d:%02d:%05.2f" % (h, m, seg)


def escreve_ass(bl, caminho, fonte, tamanho, largura, altura):
    cab = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {largura}
PlayResY: {altura}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: HB,{fonte},{tamanho},&H00FFFFFF,&H00101010,&H00101010,1,1,{max(3, tamanho // 18)},2,2,80,80,{int(altura * 0.17)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    linhas = []
    for grupo, seguinte in zip(bl, bl[1:] + [None]):
        ini, fim = grupo[0]["start"], grupo[-1]["end"] + 0.08
        if seguinte:                    # duas na tela ao mesmo tempo: a segunda pula para cima
            fim = min(fim, seguinte[0]["start"])
        texto = " ".join(w["word"].strip() for w in grupo).upper()
        texto = re.sub(r"\s+", " ", texto).replace("{", "(").replace("}", ")")
        linhas.append(f"Dialogue: 0,{t(ini)},{t(fim)},HB,,0,0,0,,{texto}")
    open(caminho, "w", encoding="utf-8").write(cab + "\n".join(linhas) + "\n")


def dimensoes(v):
    r = subprocess.run([shutil.which("ffprobe") or "ffprobe", "-v", "error", "-select_streams", "v:0",
                        "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", v],
                       capture_output=True, text=True)
    w, h = r.stdout.strip().split("x")[:2]
    return int(w), int(h)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("video")
    p.add_argument("--saida")
    p.add_argument("--palavras", type=int, default=3, help="palavras por bloco de legenda")
    p.add_argument("--tamanho", type=int, default=0, help="corpo da fonte (0 = calcula pela altura)")
    p.add_argument("--fonte", default="Arial Black")
    p.add_argument("--so-srt", action="store_true", help="so gera o .ass, nao grava no video")
    a = p.parse_args()

    if not os.path.exists(a.video):
        say("nao achei: " + a.video, "ERRO"); sys.exit(1)
    dur = duracao(a.video)
    if dur / 60 > LIMITE_MIN:
        say(f"{dur/60:.0f} min passa do limite de {LIMITE_MIN:.0f} - usar o turboscribe.ai a mao", "AVISO")
        sys.exit(1)
    k = chave()
    if not k:
        say("sem OPENAI_API_KEY (variavel de ambiente)", "ERRO"); sys.exit(1)

    larg, alt = dimensoes(a.video)
    tam = a.tamanho or max(38, int(alt * 0.048))
    say(f"video {larg}x{alt}, {dur:.1f}s - fonte {a.fonte} {tam}")

    palavras = ouvir_palavras(a.video, k)
    if not palavras:
        say("nao ouvi nenhuma fala nesse video", "ERRO"); sys.exit(1)
    say(f"{len(palavras)} palavras transcritas", "OK")

    # Arial Black em caixa alta ocupa 0,52 do corpo por letra; 40 px de respiro de cada lado
    bl = blocos(palavras, a.palavras, max(8, int((larg - 80) / (tam * 0.52))))
    base, ext = os.path.splitext(a.video)
    ass = base + ".ass"
    escreve_ass(bl, ass, a.fonte, tam, larg, alt)
    say(f"{len(bl)} blocos de legenda -> {os.path.basename(ass)}", "OK")
    if a.so_srt:
        return

    saida = a.saida or f"{base} (legendado){ext or '.mp4'}"
    # o filtro subtitles precisa do caminho escapado; mais simples e rodar da pasta do .ass
    pasta, nome_ass = os.path.split(ass)
    r = subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", os.path.abspath(a.video),
                        "-vf", "subtitles=" + nome_ass.replace("'", r"\'"),
                        "-c:v", "libx264", "-crf", "20", "-preset", "medium",
                        "-c:a", "copy", "-movflags", "+faststart", os.path.abspath(saida)],
                       cwd=pasta or ".", capture_output=True, text=True)
    if r.returncode != 0:
        say(r.stderr.strip()[:600], "ERRO"); sys.exit(1)
    say("gravado: " + os.path.basename(saida), "OK")


if __name__ == "__main__":
    main()
