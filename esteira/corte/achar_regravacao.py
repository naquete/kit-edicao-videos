# -*- coding: utf-8 -*-
"""Acha as REGRAVACOES do video: onde a pessoa comecou, errou, parou e repetiu.

⛔ Por que nao dava para achar pela transcricao por FRASE: o Whisper corta por
prosodia, nao por tomada. No IMG_5133 a frase [0] engoliu a tentativa falsa E o
comeco da tomada boa na mesma linha — a repeticao ficou invisivel. E se o corte
de silencio rodar antes, pior ainda: ele apaga a pausa que separava as duas.

⭐ O que separa tomada e a PAUSA, e a pausa vem do AUDIO, nao das palavras.
⛔⛔ Nao confie no intervalo entre palavras do Whisper: no IMG_5133 ele esticou
a palavra "a" de 39,7s a 46,0s, engolindo uma pausa REAL de 2,9s — e a
regravacao das 00:37 ficou invisivel. O ffmpeg silencedetect e a verdade.
Este script:
  1. acha as pausas com `silencedetect` (audio, nao texto);
  2. pega o tempo palavra a palavra (whisper-1) e distribui nas tomadas;
  3. compara cada tomada com a seguinte: quando a primeira e um pedaco da
     segunda (ou quase igual a ela), a primeira e tomada falsa;
  4. imprime a proposta com tempo e texto. ⛔ NAO corta nada.

Uso:
  python achar_regravacao.py "video.mp4"
  python achar_regravacao.py "video.mp4" --pausa 0.7 --parecido 0.55
Depois:  python aplicar_cortes.py "video.mp4" --tempos 1.0-4.9 75.8-84.7
"""
from __future__ import annotations
import argparse, difflib, json, os, re, shutil, subprocess, sys, tempfile, unicodedata

AQUI = os.path.dirname(os.path.abspath(__file__))
COMPARTILHADO = os.path.join(os.path.dirname(AQUI), "_organizar_shared")
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
API = "https://api.openai.com/v1/audio/transcriptions"

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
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


def palavras(v, k):
    import urllib.request, uuid
    mp3 = os.path.join(tempfile.gettempdir(), "reg_%d.mp3" % os.getpid())
    subprocess.run([FFMPEG, "-y", "-v", "error", "-i", v, "-vn",
                    "-c:a", "libmp3lame", "-b:a", "96k", mp3], check=True)
    try:
        limite = uuid.uuid4().hex
        B = bytearray()

        def campo(n, val):
            B.extend(("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n"
                      % (limite, n, val)).encode("utf-8"))
        campo("model", "whisper-1")
        campo("response_format", "verbose_json")
        campo("timestamp_granularities[]", "word")
        campo("language", "pt")
        B.extend(("--%s\r\nContent-Disposition: form-data; name=\"file\"; filename=\"a.mp3\"\r\n"
                  "Content-Type: audio/mpeg\r\n\r\n" % limite).encode("utf-8"))
        B.extend(open(mp3, "rb").read())
        B.extend(("\r\n--%s--\r\n" % limite).encode("utf-8"))
        req = urllib.request.Request(API, data=bytes(B), method="POST", headers={
            "Authorization": "Bearer " + k,
            "Content-Type": "multipart/form-data; boundary=" + limite})
        with urllib.request.urlopen(req, timeout=900) as r:
            return json.loads(r.read().decode("utf-8")).get("words") or []
    finally:
        try: os.remove(mp3)
        except OSError: pass


def norm(s):
    s = unicodedata.normalize("NFKD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9 ]", "", s).strip()


def pausas_do_audio(v, pausa, db=-33):
    """⭐ a verdade sobre onde ela parou vem do AUDIO, nao do texto"""
    r = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-i", v,
                        "-af", f"silencedetect=noise={db}dB:d={pausa}", "-f", "null", "-"],
                       capture_output=True, text=True)
    ini = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", r.stderr)]
    fim = [float(x) for x in re.findall(r"silence_end: (-?[\d.]+)", r.stderr)]
    return list(zip(ini, fim))[:len(fim)]


def tomadas(ws, sil):
    """quebra a fala nas pausas do audio; a palavra entra na tomada em que comeca"""
    cortes = [f for _, f in sil]           # cada fim de silencio abre uma tomada
    out, atual, k = [], [], 0
    for w in ws:
        while k < len(cortes) and w["start"] >= cortes[k]:
            if atual: out.append(atual); atual = []
            k += 1
        atual.append(w)
    if atual:
        out.append(atual)
    return [t for t in out if t]


def texto(t):
    return " ".join(norm(w["word"]) for w in t).strip()


def mmss(s):
    return "%d:%05.2f" % (int(s // 60), s % 60)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("video")
    p.add_argument("--pausa", type=float, default=0.8, help="pausa que separa tomada (s)")
    p.add_argument("--parecido", type=float, default=0.55, help="semelhanca minima para acusar regravacao")
    p.add_argument("--palavras-min", type=int, default=3, help="tomada menor que isso e so hesitacao")
    p.add_argument("--listar", action="store_true", help="mostra TODAS as tomadas e sai (para julgar no olho)")
    a = p.parse_args()

    if not os.path.exists(a.video):
        say("nao achei: " + a.video, "ERRO"); sys.exit(1)
    k = chave()
    if not k:
        say("sem OPENAI_API_KEY", "ERRO"); sys.exit(1)

    # cache: a chamada custa; repetir parametro nao deve repetir a API
    cache = os.path.splitext(a.video)[0] + " - palavras.json"
    if os.path.exists(cache):
        ws = json.load(open(cache, encoding="utf-8"))
        say(f"reusando {os.path.basename(cache)} (sem gastar API)")
    else:
        ws = palavras(a.video, k)
        if ws:
            json.dump(ws, open(cache, "w", encoding="utf-8"), ensure_ascii=False)
    if not ws:
        say("a API nao devolveu palavra com tempo", "ERRO"); sys.exit(1)
    sil = pausas_do_audio(a.video, a.pausa)
    tk = tomadas(ws, sil)
    say(f"{len(ws)} palavras, {len(sil)} pausas no audio, {len(tk)} tomadas (pausa >= {a.pausa}s)")

    if a.listar:
        for i, T in enumerate(tk):
            print(f"  [{i:2d}] {mmss(T[0]['start'])} -> {mmss(T[-1]['end'])}  ({T[-1]['end'] - T[0]['start']:5.1f}s, {len(T):3d} palavras)")
            print(f"       {' '.join(w['word'] for w in T)[:150]}")
        return

    suspeitas = []
    for i in range(len(tk) - 1):
        A, B = tk[i], tk[i + 1]
        ta, tb = texto(A), texto(B)
        if len(A) < a.palavras_min:
            continue
        # a tomada falsa costuma ser um PEDACO do comeco da seguinte
        recorte = " ".join(tb.split()[:max(len(ta.split()), 1)])
        s = difflib.SequenceMatcher(None, ta, recorte).ratio()
        if s >= a.parecido:
            suspeitas.append((i, s, A[0]["start"], B[0]["start"], ta, tb))

    print("")
    if not suspeitas:
        say("nenhuma regravacao encontrada com esses parametros", "AVISO")
        say("se voce SABE que ha uma, baixe --parecido ou --pausa", "INFO")
        return

    say(f"{len(suspeitas)} regravacao(oes) suspeita(s):", "OK")
    print("")
    tirar = []
    for i, s, ini, fim, ta, tb in suspeitas:
        print(f"  [{i}] {mmss(ini)} -> {mmss(fim)}   ({fim - ini:.1f}s)   semelhanca {s * 100:.0f}%")
        print(f"       tentativa : \"{ta[:78]}\"")
        print(f"       ficou com : \"{tb[:78]}\"")
        print("")
        tirar.append(f"{ini:.2f}-{fim:.2f}")
    total = sum(float(x.split('-')[1]) - float(x.split('-')[0]) for x in tirar)
    say(f"cortando as {len(tirar)}, saem {total:.1f}s", "INFO")
    print("")
    print("  aplicar_cortes.py \"" + os.path.basename(a.video) + "\" --tempos " + " ".join(tirar))


if __name__ == "__main__":
    main()
