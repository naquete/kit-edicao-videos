# -*- coding: utf-8 -*-
"""Corta os silencios longos de um video, mantendo ritmo natural.

Por que ffmpeg e nao Remotion: o Remotion e otimo para video GERADO por codigo
(overlay, animacao, dado virando tela). Para CORTAR material gravado ele so
atrapalha - renderiza tudo de novo em React, gastando minutos onde o ffmpeg leva
segundos. Aqui o corte e ffmpeg; o Remotion entra depois, so no que ele ganha
(ver SKILL.md).

Uso:
  python cortar_silencio.py "video.mp4"
  python cortar_silencio.py "video.mp4" --db -32 --min 0.4 --folga 0.15
  python cortar_silencio.py "video.mp4" --so-analise     (nao corta, so mostra)

Saida: "<nome> (cortado).mp4" ao lado do original. O original nunca e tocado.
"""
from __future__ import annotations
import argparse, os, re, subprocess, sys, shutil

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"


# o console do Windows e cp1252: sem isto, uma seta ou acento derruba o script
try:
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass


def say(m, lv="INFO"):
    print({"INFO": "  ", "OK": "  [OK]  ", "AVISO": "  [!]   ", "ERRO": "  [ERR] "}.get(lv, "  ") + m, flush=True)


def duracao(v):
    r = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", v], capture_output=True, text=True)
    return float(r.stdout.strip())


def silencios(v, db, minimo):
    """Roda o silencedetect e devolve [(inicio, fim), ...] em segundos."""
    r = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-i", v,
                        "-af", f"silencedetect=noise={db}dB:d={minimo}", "-f", "null", "-"],
                       capture_output=True, text=True)
    saida = r.stderr
    ini = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", saida)]
    fim = [float(x) for x in re.findall(r"silence_end: (-?[\d.]+)", saida)]
    # silencio que comeca e nao fecha = vai ate o fim do video
    if len(ini) > len(fim):
        fim.append(duracao(v))
    return list(zip(ini, fim))


def pausas_rms(v, minimo, janela=0.03, fator=0.35):
    """Pausas pela ENERGIA da fala (RMS em janelas de 30 ms), relativa ao proprio video.
    ⛔ O silencedetect olha amostra por amostra contra um limiar fixo: na rua, um carro ou
    uma buzina no meio da pausa quebra o silencio e a pausa inteira fica no video. Foi o que
    deixou 12 s de buracos no fim das tomadas do IMG_8496 (gravado na calcada, 03/12/2026).
    Aqui o limiar fica entre o chao de ruido (percentil 10) e a fala (percentil 70)."""
    import numpy as np
    sr = 16000
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", v, "-vn", "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"],
                         capture_output=True).stdout
    x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    w = int(janela * sr)
    n = len(x) // w
    if n == 0:
        return []
    db = 20 * np.log10(np.sqrt((x[:n * w].reshape(n, w) ** 2).mean(1)) + 1e-9)
    chao, fala = np.percentile(db, 10), np.percentile(db, 70)
    baixo = db < chao + fator * (fala - chao)
    # respiro e estalo no meio da pausa (ate 90 ms, abaixo do meio do caminho para a fala) nao quebram a pausa.
    # Sem isto, uma pausa de 1,1 s com tres respiros curtos virou quatro pedacos menores que o minimo (IMG_8498).
    teto = chao + 0.55 * (fala - chao)
    i = 0
    while i < n:
        if not baixo[i]:
            j = i
            while j < n and not baixo[j]:
                j += 1
            if 0 < i and j < n and j - i <= 3 and db[i:j].max() < teto:
                baixo[i:j] = True
            i = j
        else:
            i += 1
    out, i = [], 0
    while i < n:
        if baixo[i]:
            j = i
            while j < n and baixo[j]:
                j += 1
            if (j - i) * janela >= minimo:
                out.append((i * janela, j * janela))
            i = j
        else:
            i += 1
    return out


def une(intervalos):
    out = []
    for a, b in sorted(intervalos):
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def trechos_falados(total, sil, folga, tirar=()):
    """Inverte o que sai: o que sobra e fala.
    - SILENCIO leva `folga`: devolve um respiro nas pontas, senao o corte fica
      ofegante, com a palavra seguinte colada na anterior.
    - ⭐ REGRAVACAO (--tirar) NAO leva folga: e ponto de edicao exato, marcado
      no olho. Dar folga ali devolveria justamente o pedaco da tomada ruim."""
    fora = [(a, b, True) for a, b in sil] + [(a, b, False) for a, b in tirar]
    fora.sort(key=lambda x: x[0])
    manter, cursor = [], 0.0
    for a, b, respira in fora:
        if respira:
            a = a + folga
            b = b - folga
        a = max(cursor, a)
        b = max(a, b)
        if a > cursor:
            manter.append((cursor, a))
        cursor = max(cursor, b)
    if cursor < total:
        manter.append((cursor, total))
    # ⛔ lasca de 1-2 quadros nao e fala: e sobra entre a folga do silencio e um
    # ponto de edicao exato. Deixar passar produz um flash na emenda.
    return [(a, b) for a, b in manter if b - a >= 0.25]


def corta(v, manter, saida):
    """trim+concat num filtro so: corte quadro a quadro, uma reencodada apenas."""
    partes = []
    for i, (a, b) in enumerate(manter):
        partes.append(f"[0:v]trim=start={a:.3f}:end={b:.3f},setpts=PTS-STARTPTS[v{i}];")
        partes.append(f"[0:a]atrim=start={a:.3f}:end={b:.3f},asetpts=PTS-STARTPTS[a{i}];")
    juncao = "".join(f"[v{i}][a{i}]" for i in range(len(manter)))
    filtro = "".join(partes) + f"{juncao}concat=n={len(manter)}:v=1:a=1[v][a]"

    script = saida + ".filtro.txt"
    with open(script, "w", encoding="utf-8") as f:
        f.write(filtro)          # filtro longo estoura a linha de comando do Windows
    cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", v,
           "-filter_complex_script", script, "-map", "[v]", "-map", "[a]",
           *(["-c:v", "h264_nvenc", "-preset", "p5", "-tune", "hq", "-rc", "vbr", "-cq", "21", "-b:v", "0"]
             if "h264_nvenc" in subprocess.run([FFMPEG, "-hide_banner", "-encoders"], capture_output=True, text=True,
                                               encoding="utf-8", errors="replace").stdout
             else ["-c:v", "libx264", "-crf", "20", "-preset", "medium"]),   # GPU quando existe (17/11/2026)
           "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", saida]
    r = subprocess.run(cmd, capture_output=True, text=True)
    try:
        os.remove(script)
    except OSError:
        pass
    if r.returncode != 0:
        say(r.stderr.strip()[:600], "ERRO")
        return False
    return True


def main():
    p = argparse.ArgumentParser()
    p.add_argument("video")
    p.add_argument("--saida")
    p.add_argument("--db", type=float, default=-30, help="limiar de silencio em dB (padrao -30)")
    p.add_argument("--min", type=float, default=0.35, help="silencio minimo para cortar, em segundos")
    p.add_argument("--folga", type=float, default=0.12, help="respiro mantido nas pontas")
    p.add_argument("--tirar", nargs="*", default=[], metavar="INI-FIM",
                   help="trechos a remover alem do silencio, em segundos (regravacao, "
                        "tomada falsa, rabo). Ex: --tirar 0-7.66 36.73-42.71")
    p.add_argument("--manter", nargs="*", default=[], metavar="INI-FIM",
                   help="trechos do bruto que o corte de pausa nao pode comer (fim de frase falado baixo)")
    p.add_argument("--so-analise", action="store_true")
    p.add_argument("--sem-rms", action="store_true", help="so o silencedetect (comportamento antigo)")
    p.add_argument("--rms-min", type=float, default=0.30, help="pausa minima pela energia, em segundos")
    p.add_argument("--trechos-json", help="grava aqui os trechos mantidos (tempo do bruto)")
    a = p.parse_args()

    if not os.path.exists(a.video):
        say("nao achei o arquivo: " + a.video, "ERRO"); sys.exit(1)

    total = duracao(a.video)
    sil = silencios(a.video, a.db, a.min)
    if not a.sem_rms:
        rms = pausas_rms(a.video, a.rms_min)
        antes = sum(b - x for x, b in sil)
        sil = une(sil + rms)
        say(f"pausas pela energia: {len(rms)}; silencio total {antes:.1f}s -> {sum(b - x for x, b in sil):.1f}s")
    # final de frase falado baixinho ("e folga o outro") cai abaixo do limiar e some (IMG_8597, 05/12/2026).
    # --manter protege o trecho: nenhuma pausa corta dentro dele.
    for x in a.manter:
        i, f = (float(v) for v in x.split("-", 1))
        novo_sil = []
        for s, e in sil:
            if e <= i or s >= f:
                novo_sil.append((s, e))
            else:
                if s < i: novo_sil.append((s, i))
                if e > f: novo_sil.append((f, e))
        sil = [(s, e) for s, e in novo_sil if e - s >= a.min]
    tirar = []
    for x in a.tirar:
        i, f = x.split("-", 1)
        tirar.append((float(i), float(f)))
    manter = trechos_falados(total, sil, a.folga, tirar)
    novo = sum(b - a_ for a_, b in manter)
    if a.trechos_json:
        import json
        with open(a.trechos_json, "w", encoding="utf-8") as f:
            json.dump([[round(x, 3), round(y, 3)] for x, y in manter], f)

    say(f"original : {total:.1f}s")
    say(f"silencios: {len(sil)} trechos" + (f" + {len(tirar)} trecho(s) de regravacao" if tirar else ""))
    for i, f in tirar:
        say(f"   regravacao: {i:.2f}s -> {f:.2f}s  ({f - i:.1f}s)")
    say(f"sai ao todo: {total - novo:.1f}s")
    say(f"resultado: {novo:.1f}s  ({(1 - novo / total) * 100:.0f}% mais curto, {len(manter)} cortes)")

    if not manter:
        say("nenhum trecho falado sobrou - limiar apertado demais?", "AVISO"); sys.exit(1)
    if total - novo < 0.4:
        say("quase nao ha silencio para cortar; o video ja esta no ritmo", "AVISO")
    if a.so_analise:
        for i, (x, y) in enumerate(manter, 1):
            say(f"   trecho {i:2d}: {x:6.2f}s -> {y:6.2f}s", "INFO")
        return

    base, ext = os.path.splitext(a.video)
    saida = a.saida or f"{base} (cortado){ext or '.mp4'}"
    if corta(a.video, manter, saida):
        say("gravado: " + os.path.basename(saida), "OK")


if __name__ == "__main__":
    main()
