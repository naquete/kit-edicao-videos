# -*- coding: utf-8 -*-
"""Tira do video as frases indicadas (regravacao, tropeco, trecho errado).

Passo 3 do corte de erro: o `transcrever_com_tempo.py` faz o mapa, a IA propoe,
voce aprova, e aqui o corte acontece. Trabalha pelo INDICE da frase, nao por
tempo digitado a mao - errar um segundo corta a palavra do meio.

⭐ A fronteira do corte e do INICIO da primeira frase removida ate o INICIO da
proxima frase mantida. Cortar ate o `fim` deixaria a pausa da frase ruim no
video - o defeito classico desse tipo de corte.

Uso:
  python aplicar_cortes.py "video.mp4" --frases 9 16 17 23 24
  python aplicar_cortes.py "video.mp4" --frases 9 16-17 23-24 --so-analise
  python aplicar_cortes.py "video.mp4" --mapa outro.json --frases 3

Saida: "<nome> (limpo).mp4". O arquivo de entrada nunca e tocado.
"""
from __future__ import annotations
import argparse, json, os, shutil, subprocess, sys

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass


def say(m, lv="INFO"):
    print({"INFO": "  ", "OK": "  [OK]  ", "AVISO": "  [!]   ", "ERRO": "  [ERR] "}.get(lv, "  ") + m, flush=True)


def expande(lista):
    """aceita '9', '16-17' e devolve o conjunto de indices"""
    fora = set()
    for x in lista:
        if "-" in x:
            a, b = x.split("-", 1)
            fora.update(range(int(a), int(b) + 1))
        else:
            fora.add(int(x))
    return fora


def manter(frases, fora, total):
    """Inverte: o que nao foi removido vira trecho a manter, ja juntando os
    vizinhos para nao picotar o filtro."""
    cortes = []
    i = 0
    while i < len(frases):
        if i in fora:
            j = i
            while j + 1 < len(frases) and (j + 1) in fora:
                j += 1
            ini = frases[i]["inicio"]
            fim = frases[j + 1]["inicio"] if j + 1 < len(frases) else frases[j]["fim"]
            cortes.append((ini, fim))
            i = j + 1
        else:
            i += 1

    guardar, cursor = [], 0.0
    for a, b in cortes:
        if a > cursor:
            guardar.append((cursor, a))
        cursor = max(cursor, b)
    if cursor < total:
        guardar.append((cursor, total))
    return [(a, b) for a, b in guardar if b - a > 0.05], cortes


def corta(v, trechos, saida):
    partes = []
    for i, (a, b) in enumerate(trechos):
        partes.append(f"[0:v]trim=start={a:.3f}:end={b:.3f},setpts=PTS-STARTPTS[v{i}];")
        partes.append(f"[0:a]atrim=start={a:.3f}:end={b:.3f},asetpts=PTS-STARTPTS[a{i}];")
    juncao = "".join(f"[v{i}][a{i}]" for i in range(len(trechos)))
    filtro = "".join(partes) + f"{juncao}concat=n={len(trechos)}:v=1:a=1[v][a]"
    script = saida + ".filtro.txt"
    open(script, "w", encoding="utf-8").write(filtro)
    r = subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", v,
                        "-filter_complex_script", script, "-map", "[v]", "-map", "[a]",
                        "-c:v", "libx264", "-crf", "20", "-preset", "medium",
                        "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", saida],
                       capture_output=True, text=True)
    try: os.remove(script)
    except OSError: pass
    if r.returncode != 0:
        say(r.stderr.strip()[:600], "ERRO")
        return False
    return True


def mmss(s):
    return "%d:%05.2f" % (int(s // 60), s % 60)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("video")
    p.add_argument("--frases", nargs="+", required=True, help="indices a TIRAR (aceita 16-17)")
    p.add_argument("--mapa", help="json da transcricao (padrao: '<video> - transcricao.json')")
    p.add_argument("--saida")
    p.add_argument("--de", type=float, help="descarta o comeco ate este segundo "
                   "(a tomada falsa do inicio mora sempre ali)")
    p.add_argument("--ate", type=float, help="corta o rabo do video a partir deste segundo "
                   "(a mao indo desligar a gravacao mora sempre ali)")
    p.add_argument("--so-analise", action="store_true")
    a = p.parse_args()

    if not os.path.exists(a.video):
        say("nao achei: " + a.video, "ERRO"); sys.exit(1)
    base, ext = os.path.splitext(a.video)
    mapa = a.mapa or (base + " - transcricao.json")
    if not os.path.exists(mapa):
        say("sem o mapa: rode antes o transcrever_com_tempo.py", "ERRO"); sys.exit(1)

    d = json.load(open(mapa, encoding="utf-8"))
    frases, total = d["frases"], d["duracao"]
    fora = expande(a.frases)
    invalidos = [i for i in fora if i < 0 or i >= len(frases)]
    if invalidos:
        say(f"indice fora do mapa (0..{len(frases)-1}): {invalidos}", "ERRO"); sys.exit(1)

    inicio = a.de or 0.0
    if inicio:
        say(f"cabeca cortada: 0:00.00 -> {mmss(inicio)}  ({inicio:.1f}s)")
    if a.ate and a.ate < total:
        say(f"rabo cortado: {mmss(a.ate)} -> {mmss(total)}  ({total - a.ate:.1f}s)")
        total = a.ate
    trechos, cortes = manter(frases, fora, total)
    trechos = [(max(x, inicio), min(y, total)) for x, y in trechos if y > inicio and x < total]
    trechos = [(x, y) for x, y in trechos if y - x > 0.05]
    tirado = sum(b - a_ for a_, b in cortes)

    say(f"video  : {total:.1f}s, {len(frases)} frases")
    say(f"tirando: {len(fora)} frases em {len(cortes)} corte(s), {tirado:.1f}s")
    for a_, b in cortes:
        quais = [f["texto"][:58] for f in frases if a_ <= f["inicio"] < b]
        say(f"   {mmss(a_)} -> {mmss(b)}  ({b - a_:.1f}s)  \"{quais[0] if quais else ''}…\"")
    say(f"resta  : {sum(y - x for x, y in trechos):.1f}s  ({len(trechos)} trecho(s) colado(s))")

    if a.so_analise:
        say("(so analise - nada foi gravado)", "AVISO"); return
    saida = a.saida or f"{base} (limpo){ext or '.mp4'}"
    if corta(a.video, trechos, saida):
        say("gravado: " + os.path.basename(saida), "OK")


if __name__ == "__main__":
    main()
