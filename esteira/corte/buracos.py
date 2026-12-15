"""Mede o chao de ruido e lista os trechos sem fala que sobraram no video cortado.
uso: python buracos.py <video> [<video> ...]"""
import subprocess, sys, numpy as np
SR = 16000; WIN = int(0.03 * SR)
for v in sys.argv[1:]:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", v, "-vn", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                         capture_output=True).stdout
    x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    n = len(x) // WIN
    db = 20 * np.log10(np.sqrt((x[:n * WIN].reshape(n, WIN) ** 2).mean(1)) + 1e-9)
    chao = np.percentile(db, 10); fala = np.percentile(db, 70)
    lim = chao + 0.35 * (fala - chao)
    baixo = db < lim
    teto = chao + 0.55 * (fala - chao)
    i = 0
    while i < n:   # respiro curto no meio da pausa nao quebra a pausa (mesma regra do cortador)
        if not baixo[i]:
            j = i
            while j < n and not baixo[j]: j += 1
            if 0 < i and j < n and j - i <= 3 and db[i:j].max() < teto: baixo[i:j] = True
            i = j
        else: i += 1
    buracos = []; i = 0
    while i < n:
        if baixo[i]:
            j = i
            while j < n and baixo[j]: j += 1
            d = (j - i) * 0.03
            if d >= 0.40: buracos.append((round(i * 0.03, 2), round(d, 2)))
            i = j
        else: i += 1
    tot = sum(d for _, d in buracos)
    print("%s\n  chao %.1f dB  fala %.1f dB  limiar %.1f dB  duracao %.1f s  buracos>=0.4s: %d somando %.1f s"
          % (v.split('/')[-1], chao, fala, lim, n * 0.03, len(buracos), tot))
    print("  " + " ".join("%.1f(%.1f)" % b for b in buracos if b[1] >= 0.6))
