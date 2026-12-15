# -*- coding: utf-8 -*-
"""Esteira de edicao de Reels verticais (1080x1920).

  python esteira/esteira.py <comando> <projeto> [opcoes]

Ordem dos comandos (cada um grava arquivo novo; o bruto nunca e alterado):

  novo        cria projetos/<projeto>/ e guarda o video bruto
  analisar    mapa de tomadas: onde ela parou (silencio) + o que disse (transcricao local)
  cortar      aplica cortes.txt + aperta silencios + 30 fps + nivela o audio  -> corte/base.mp4
  transcrever tempo de cada palavra do video ja cortado                       -> transcript.json
  zoom        punch-in nos intervalos de zoom.txt                             -> corte/source.mp4
  linhas      rascunho dos blocos de legenda                                  -> legenda.json
  matte       recorte da pessoa quadro a quadro (o passo lento)
  legenda     grava a legenda (use --previa antes de renderizar)              -> legenda/final_fx.mp4
  cards       cards de palavra-chave de cards.json (use --previa antes)       -> cards/output.mp4
  exportar    copia final e versao leve                                       -> entrega/
  final       mixagem (voz + efeitos de studio.json), -16 LUFS, velocidade e entrega -> Videos/Edicoes/<nome>/ (bruto + editado)
  studio      abre o projeto no HyperFrames Studio: timeline + previa ao vivo, sem render
              (--trazer grava no cards.json o tempo dos cards mexidos no Studio; --parar desliga)
  estado      mostra o que ja foi feito no projeto

O que e decisao (quais tomadas ficam, onde vai zoom, texto dos cards) fica em arquivo de
texto na raiz do projeto: cortes.txt, zoom.txt, legenda.json, cards.json. So eles e o
transcript.json entram no git; video e quadros ficam fora.
"""
from __future__ import annotations
import argparse, datetime, glob, io, json, os, re, shutil, subprocess, sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PROJETOS = RAIZ / "projetos"
MOTOR = RAIZ / "motor-legenda" / "scripts"
CORTE = RAIZ / "esteira" / "corte"
CARDS = RAIZ / "esteira" / "cards"
sys.path.insert(0, str(CARDS))

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"
NODE = shutil.which("node") or "node"
NPM = shutil.which("npm") or "npm"
W, H, FPS = 1080, 1920, 30
FRACAS = set("o a os as de do da dos das e que em no na nos nas um uma para pra com por se te me "
             "ao aos à às é ou mas já tá né".split())


def say(m: str, lv: str = "") -> None:
    print({"ok": "  [OK]  ", "!": "  [!]   ", "x": "  [ERR] "}.get(lv, "  ") + m, flush=True)


def die(m: str) -> None:
    say(m, "x")
    sys.exit(1)


def P(p) -> str:
    """Caminho com barra normal: serve para ffmpeg, node e Git Bash."""
    return str(p).replace("\\", "/")


def run(cmd, cwd=None, env=None, log=None, quieto=False):
    cmd = [str(c) for c in cmd]
    if log:
        with open(log, "w", encoding="utf-8", errors="replace") as f:
            r = subprocess.run(cmd, cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT)
    else:
        r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=quieto, text=quieto or None,
                           encoding="utf-8" if quieto else None, errors="replace" if quieto else None)
    if r.returncode != 0:
        cauda = ""
        if log and os.path.exists(log):
            cauda = "\n" + "".join(open(log, encoding="utf-8", errors="replace").readlines()[-15:])
        elif quieto:
            cauda = "\n" + (r.stderr or "")[-1500:]
        die("comando falhou (codigo %d): %s%s%s" % (r.returncode, " ".join(cmd[:4]), " ...", cauda))
    return r


def dur(p) -> float:
    r = run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", P(p)], quieto=True)
    return float(r.stdout.strip())


def plugin_cli() -> str:
    fixo = RAIZ / "vendor/hyperframes-plugin/skills/hyperframes/scripts/plugin-cli.mjs"
    if fixo.exists():
        return P(fixo)
    base = Path.home() / ".claude/plugins/cache/hyperframes/hyperframes"
    rel = "skills/hyperframes/scripts/plugin-cli.mjs"
    vs = sorted((v for v in base.glob("*") if (v / rel).exists()),
                key=lambda v: [int(x) if x.isdigit() else x for x in re.split(r"[.\-]", v.name)])
    if not vs:
        die("plugin HyperFrames nao encontrado no Claude Code (claude plugin install hyperframes@hyperframes)")
    return P(vs[-1] / rel)


def amb(**extra) -> dict:
    e = dict(os.environ)
    e["HF_PLUGIN_CLI"] = plugin_cli()
    e["HYPERFRAMES_SKIP_SKILLS"] = "1"
    git = shutil.which("git")
    if git:  # garante coreutils do Git Bash no PATH quando a esteira e chamada do PowerShell
        g = Path(git).resolve().parent
        for cand in (g.parent / "usr/bin", g.parent.parent / "usr/bin"):
            if cand.exists():
                e["PATH"] = str(cand) + os.pathsep + e["PATH"]
                break
    e.update(extra)
    return e


def git_bash() -> str:
    git = shutil.which("git")
    cands = []
    if git:
        g = Path(git).resolve().parent
        cands += [g.parent / "bin/bash.exe", g.parent.parent / "bin/bash.exe"]
    cands += [Path(r"C:\Program Files\Git\bin\bash.exe")]
    for c in cands:
        if c.exists():
            return str(c)
    die("Git Bash nao encontrado (os scripts do motor de legenda sao .sh)")


def hf(args, cwd, log=None, **env):
    return run([NODE, plugin_cli(), *args], cwd=cwd, env=amb(**env), log=log)


_NVENC = None


def venc(q: int) -> list:
    """Codificador de video: NVENC da placa (RTX 5070) quando existe, senao libx264 na CPU.
    q segue a escala do crf do libx264 (18 = alta qualidade). Usa a GPU quando tem."""
    global _NVENC
    if _NVENC is None:
        try:
            _NVENC = "h264_nvenc" in subprocess.run([FFMPEG, "-hide_banner", "-encoders"], capture_output=True,
                                                     text=True, encoding="utf-8", errors="replace").stdout
        except Exception:
            _NVENC = False
    if _NVENC:
        return ["-c:v", "h264_nvenc", "-preset", "p5", "-tune", "hq", "-rc", "vbr", "-cq", str(q + 1), "-b:v", "0"]
    return ["-c:v", "libx264", "-crf", str(q), "-preset", "medium"]


def proj(nome: str, existe: bool = True) -> Path:
    d = PROJETOS / nome
    if existe and not d.is_dir():
        die('projeto "%s" nao existe em projetos/ (crie com: esteira.py novo %s <video>)' % (nome, nome))
    return d


def bruto(d: Path) -> Path:
    vs = [p for p in (d / "bruto").glob("*") if p.suffix.lower() in (".mp4", ".mov", ".m4v", ".mkv", ".webm")]
    if len(vs) != 1:
        die("esperava exatamente 1 video em %s (achei %d)" % (d / "bruto", len(vs)))
    return vs[0]


def intervalos(arq: Path) -> list[tuple[float, float]]:
    """Le linhas 'inicio-fim  # comentario'."""
    out = []
    if not arq.exists():
        return out
    for n, linha in enumerate(arq.read_text(encoding="utf-8").splitlines(), 1):
        linha = linha.split("#", 1)[0].strip()
        if not linha:
            continue
        m = re.fullmatch(r"([0-9.]+)\s*-\s*([0-9.]+)", linha)
        if not m:
            die("%s linha %d: esperava 'inicio-fim' em segundos, veio '%s'" % (arq.name, n, linha))
        a, b = float(m.group(1)), float(m.group(2))
        if b <= a:
            die("%s linha %d: fim (%.2f) nao e maior que o inicio (%.2f)" % (arq.name, n, b, a))
        out.append((a, b))
    return out


def parakeet(video: Path, trabalho: Path) -> list[dict]:
    """Transcricao local com tempo por palavra (Parakeet, via HyperFrames). Custo zero."""
    trabalho.mkdir(parents=True, exist_ok=True)
    wav, out = trabalho / "audio.wav", trabalho / "transcript.json"
    out.unlink(missing_ok=True)
    run([FFMPEG, "-v", "error", "-y", "-i", P(video), "-vn", "-ac", "1", "-ar", "16000", P(wav)])
    r = subprocess.run([NODE, plugin_cli(), "transcribe", "--engine", "parakeet", "--language", "pt", "--json", "audio.wav"],
                       cwd=trabalho, env=amb(), capture_output=True, text=True, encoding="utf-8", errors="replace")
    wav.unlink(missing_ok=True)
    if r.returncode != 0 or not out.exists():
        die("transcricao falhou. Se o modelo nao estiver instalado: npx -y hyperframes models install parakeet\n"
            + (r.stderr or r.stdout or "")[-800:])
    d = json.loads(out.read_text(encoding="utf-8"))
    words = d["words"] if isinstance(d, dict) else d
    out.unlink(missing_ok=True)
    return [{"text": w.get("text", w.get("word")), "start": round(w["start"], 3), "end": round(w["end"], 3), "type": "word"}
            for w in words]


def texto_de(words) -> str:
    return re.sub(r"\s+([,.!?;:])", r"\1", " ".join(w["text"] for w in words)).strip()


def silencios(video: Path, db: float, minimo: float) -> list[tuple[float, float]]:
    r = subprocess.run([FFMPEG, "-hide_banner", "-i", P(video), "-vn", "-af", "silencedetect=n=%sdB:d=%s" % (db, minimo), "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    ini = [float(x) for x in re.findall(r"silence_start: ([0-9.\-]+)", r.stderr)]
    fim = [float(x) for x in re.findall(r"silence_end: ([0-9.\-]+)", r.stderr)]
    return list(zip(ini, fim))


# ------------------------------------------------------------------------------ comandos
def cmd_novo(a):
    d = proj(a.projeto, existe=False)
    if d.exists():
        die("projeto %s ja existe" % a.projeto)
    v = Path(a.video)
    if not v.is_file():
        die("video nao encontrado: %s" % v)
    for s in ("bruto", "corte", "entrega"):
        (d / s).mkdir(parents=True)
    (shutil.move if a.mover else shutil.copy2)(str(v), str(d / "bruto" / v.name))
    (d / "projeto.json").write_text(json.dumps(
        {"nome": a.projeto, "bruto": v.name, "criado": datetime.date.today().isoformat(),
         "origem": P(v.resolve() if not a.mover else v)}, ensure_ascii=False, indent=1), encoding="utf-8")
    (d / "cortes.txt").write_text(
        "# Trechos do BRUTO que saem (regravacao, tomada falsa, rabo). Um por linha: inicio-fim  # motivo\n"
        "# Tempos em segundos, tirados de corte/tomadas.txt (comando analisar). Corte exato, sem folga.\n"
        "# Regra: de cada frase regravada fica a ULTIMA tomada completa.\n", encoding="utf-8")
    (d / "zoom.txt").write_text(
        "# Intervalos do video JA CORTADO que recebem punch-in (zoom 1.12). Um por linha: inicio-fim\n"
        "# Alternar frase sim, frase nao: esconde o pulo do corte dentro da mesma tomada.\n", encoding="utf-8")
    say("projeto criado em %s (video %s)" % (d, "movido" if a.mover else "copiado"), "ok")
    say("proximo: python esteira/esteira.py analisar %s" % a.projeto)


def cmd_modelo(a):
    """Padrao: copia de esteira/modelo/ o que todo projeto novo usa. Nao sobrescreve o que ja existe."""
    d = proj(a.projeto)
    m = Path(__file__).resolve().parent / "modelo"
    for de, para in (("comum.py", "_q/comum.py"), ("synth.py", "som/audio/synth.py"), ("studio.json", "studio.json")):
        alvo = d / para
        if alvo.exists():
            say("%s ja existe, deixei como esta" % para, "!")
            continue
        alvo.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(m / de, alvo)
    pagina = d / "som" / "videos" / "sfx" / "index.html"   # o synth.py le a pagina para saber se tem trilha: aqui nao tem
    if not pagina.exists():
        pagina.parent.mkdir(parents=True, exist_ok=True)
        pagina.write_text("<!-- so efeitos -->\n", encoding="utf-8")
    say("modelo copiado para %s" % d, "ok")
    say("proximo: escrever _q/montar.py (exemplo em esteira/modelo/montar.exemplo.py)")

def cmd_analisar(a):
    d = proj(a.projeto)
    v = bruto(d)
    total = dur(v)
    say("bruto: %s (%.1f s). Transcrevendo local..." % (v.name, total))
    words = parakeet(v, d / "corte" / "_tmp")
    shutil.rmtree(d / "corte" / "_tmp", ignore_errors=True)
    (d / "corte" / "transcricao-bruta.json").write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
    sil = silencios(v, a.db, a.min)
    trechos, pos = [], 0.0
    for s, e in sil:
        if s - pos > 0.05:
            trechos.append((pos, s))
        pos = e
    if total - pos > 0.05:
        trechos.append((pos, total))
    # Cada palavra vai para o trecho com que mais se sobrepoe (a transcricao estica a palavra para
    # dentro do silencio vizinho); sem sobreposicao, vai para o trecho mais proximo. Nenhuma some.
    dono = [[] for _ in trechos]
    for w in words:
        def peso(i):
            s, e = trechos[i]
            sobre = min(e, w["end"]) - max(s, w["start"])
            return (sobre, 0) if sobre > 0 else (0, -min(abs(w["start"] - e), abs(w["end"] - s)))
        if trechos:
            dono[max(range(len(trechos)), key=peso)].append(w["text"])
    linhas = ["%3d [%7.2f-%7.2f] (%4.1fs) %s" % (n, s, e, e - s, " ".join(dono[n - 1]))
              for n, (s, e) in enumerate(trechos, 1)]
    cab = ("# Mapa de tomadas de %s (%.1f s). Cada linha e um trecho de fala entre dois silencios.\n"
           "# ONDE ela parou vem do audio (silencedetect %s dB / %s s); O QUE disse vem da transcricao.\n"
           "# Frase repetida = regravacao: fica a ULTIMA tomada completa. Anote o que sai em cortes.txt.\n"
           % (v.name, total, a.db, a.min))
    (d / "corte" / "tomadas.txt").write_text(cab + "\n".join(linhas) + "\n", encoding="utf-8")
    say("%d trechos de fala, %d palavras -> %s" % (len(trechos), len(words), d / "corte" / "tomadas.txt"), "ok")
    say("proximo: ler tomadas.txt, preencher cortes.txt e rodar: cortar %s" % a.projeto)


def cmd_cortar(a):
    d = proj(a.projeto)
    v = bruto(d)
    tirar = intervalos(d / "cortes.txt")
    tmp = d / "corte" / "_cortado.mp4"
    cmd = [sys.executable, CORTE / "cortar_silencio.py", P(v), "--saida", P(tmp),
           "--db", a.db, "--min", a.min, "--folga", a.folga, "--trechos-json", P(d / "corte" / "trechos.json")]
    if tirar:
        cmd += ["--tirar"] + ["%s-%s" % (i, f) for i, f in tirar]
    if (d / "manter.txt").exists():   # mesmo formato do cortes.txt: trecho que o corte de pausa nao come
        cmd += ["--manter"] + ["%s-%s" % (i, f) for i, f in intervalos(d / "manter.txt")]
    say("cortando %d trecho(s) de cortes.txt + silencios (%s dB, min %s s, folga %s s)..." % (len(tirar), a.db, a.min, a.folga))
    run(cmd, log=d / "corte" / "_cortar.log")
    alvo = "I=-16:TP=-1.5:LRA=11"
    r = subprocess.run([FFMPEG, "-hide_banner", "-i", P(tmp), "-vn", "-af", "loudnorm=%s:print_format=json" % alvo, "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r'\{[^{}]*"input_i"[^{}]*\}', r.stderr)
    if not m:
        die("nao consegui medir o volume (loudnorm)")
    med = json.loads(m.group(0))
    say("volume medido: %s LUFS, pico %s dB. Nivelando para -16 LUFS e convertendo para 30 fps..." % (med["input_i"], med["input_tp"]))
    af = ("loudnorm=%s:measured_I=%s:measured_TP=%s:measured_LRA=%s:measured_thresh=%s:offset=%s:linear=true"
          % (alvo, med["input_i"], med["input_tp"], med["input_lra"], med["input_thresh"], med["target_offset"]))
    base = d / "corte" / "base.mp4"
    run([FFMPEG, "-v", "error", "-y", "-i", P(tmp), "-r", FPS,
         "-vf", "scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d" % (W, H, W, H),
         *venc(18), "-g", FPS, "-keyint_min", FPS, "-pix_fmt", "yuv420p",
         "-af", af, "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", P(base)])
    tmp.unlink(missing_ok=True)
    t0, t1 = dur(v), dur(base)
    say("corte/base.mp4: %.1f s (bruto %.1f s, saiu %.0f%%)" % (t1, t0, 100 * (1 - t1 / t0)), "ok")
    # Palavra comida pelo corte de pausa: fim de frase falado baixo ("o outro", IMG_8597) ou palavra curta depois de
    # uma pausa ("de", IMG_8600). Confere cada palavra da transcricao do bruto contra os trechos mantidos.
    tb = d / "corte" / "transcricao-bruta.json"
    if tb.exists() and (d / "corte" / "trechos.json").exists():
        ws = json.loads(tb.read_text(encoding="utf-8"))
        ws = ws["words"] if isinstance(ws, dict) else ws
        kept = json.loads((d / "corte" / "trechos.json").read_text())
        def dentro(a, b, iv): return sum(max(0.0, min(b, y) - max(a, x)) for x, y in iv)
        comidas = []
        for w in ws:
            ini, fim = w["start"], min(w["end"], w["start"] + 0.6)   # a transcricao estica a ultima palavra por cima do silencio
            if fim - ini < 0.05 or dentro(ini, fim, tirar) > 0.5 * (fim - ini):
                continue
            # o tempo por palavra do Parakeet erra uns 0,2 s: so acusa palavra quase toda fora (testado em 7 videos,
            # pega o "de" do IMG_8600 com 1 ou 2 alarmes falsos por video)
            if dentro(ini, fim, kept) < 0.1 * (fim - ini):
                comidas.append("%s@%.2f" % (w["text"], ini))
        if comidas:
            say("CONFERIR no audio: palavra(s) do bruto que ficaram fora do corte sem estar no cortes.txt: %s. "
                "Se sumiu do base.mp4, proteger o trecho em manter.txt" % ", ".join(comidas), "!")
    say("proximo: transcrever %s  (e LER o resultado: frase repetida que sobrou volta para cortes.txt)" % a.projeto)


def cmd_transcrever(a):
    d = proj(a.projeto)
    base = d / "corte" / "base.mp4"
    if not base.exists():
        die("falta corte/base.mp4 (rode cortar)")
    words = parakeet(base, d / "corte" / "_tmp")
    shutil.rmtree(d / "corte" / "_tmp", ignore_errors=True)
    (d / "transcript.json").write_text(json.dumps(
        {"text": texto_de(words), "language_code": "pt", "engine": "parakeet(parakeet-tdt-0.6b-v3)", "words": words},
        ensure_ascii=False, indent=1), encoding="utf-8")
    cur, out = -1, []
    for w in words:
        b = int(w["start"] // 10)
        if b != cur:
            cur = b
            out.append("\n  [%d:%02d]" % (b * 10 // 60, b * 10 % 60))
        out.append(w["text"])
    print(" ".join(out))
    nums = [(w["text"], w["start"]) for w in words if re.search(r"\d", w["text"])]
    say("%d palavras -> transcript.json" % len(words), "ok")
    if nums:
        say("CONFERIR os numeros (o Parakeet ja trocou '15 anos' por '1'): " +
            ", ".join("%s@%.1fs" % n for n in nums), "!")
    say("corrija palavra errada direto no transcript.json, mantendo start/end. Proximo: zoom, linhas")


def cmd_zoom(a):
    d = proj(a.projeto)
    base, src = d / "corte" / "base.mp4", d / "corte" / "source.mp4"
    if not base.exists():
        die("falta corte/base.mp4 (rode cortar)")
    iv = intervalos(d / "zoom.txt")
    if not iv:
        shutil.copy2(base, src)
        say("zoom.txt vazio: corte/source.mp4 e copia da base, sem punch-in", "ok")
        return
    soma = "+".join("between(it,%s,%s)" % (i, f) for i, f in iv)   # no zoompan o tempo e 'it', nao 't'
    vf = ("zoompan=z='if(gt(%s,0),%s,1)':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)*%s':d=1:s=%dx%d:fps=%d,format=yuv420p"
          % (soma, a.fator, a.ancora, W, H, FPS))
    run([FFMPEG, "-v", "error", "-y", "-i", P(base), "-vf", vf, *venc(18),
         "-g", FPS, "-keyint_min", FPS, "-c:a", "copy", "-movflags", "+faststart", P(src)])
    say("corte/source.mp4 com punch-in %sx em %d intervalo(s)" % (a.fator, len(iv)), "ok")
    if (d / "legenda" / "frames_fg").exists():
        say("o recorte (matte) em legenda/ foi feito com o video anterior: rode 'matte %s --refazer'" % a.projeto, "!")


def eh_fraca(t: str) -> bool:
    return re.sub(r"[^\wÀ-ÿ%]", "", t).lower() in FRACAS


def cmd_linhas(a):
    d = proj(a.projeto)
    alvo = d / "legenda.json"
    if alvo.exists() and not a.forcar:
        die("legenda.json ja existe (use --forcar para gerar de novo e perder os ajustes)")
    words = json.loads((d / "transcript.json").read_text(encoding="utf-8"))["words"]
    linhas, cur, fortes = [], [], 0
    for i, w in enumerate(words):
        cur.append(w["text"])
        fraca = eh_fraca(w["text"])
        fortes += 0 if fraca else 1
        prox = words[i + 1] if i + 1 < len(words) else None
        fim_frase = bool(re.search(r"[.!?]$", w["text"]))
        pausa = prox is not None and (prox["start"] - w["end"]) > 0.45
        virgula = w["text"].endswith(",") and fortes >= 2
        cheio = fortes >= a.fortes or len(cur) >= a.max
        if prox is None or fim_frase or pausa or virgula:
            linhas.append(cur); cur, fortes = [], 0
        elif cheio:
            k = len(cur)                        # bloco nao termina em palavra fraca: ela abre o proximo
            while k > 1 and eh_fraca(cur[k - 1]):
                k -= 1
            linhas.append(cur[:k]); cur = cur[k:]; fortes = 0
    alvo.write_text(json.dumps(
        {"dna": "anchor-vertical-anuncio" if a.anuncio else "anchor-vertical", "width": W, "height": H, "fps": FPS,
         "lines": linhas, "minors": []}, ensure_ascii=False, indent=1), encoding="utf-8")
    for l in linhas:
        print("   " + " ".join(l))
    say("%d blocos -> legenda.json (rascunho). Revise as quebras e ponha em 'minors' as palavras de destaque" % len(linhas), "ok")


def cmd_matte(a):
    d = proj(a.projeto)
    src, leg = d / "corte" / "source.mp4", d / "legenda"
    if not src.exists():
        die("falta corte/source.mp4 (rode zoom; sem zoom.txt ele so copia a base)")
    if not (d / "transcript.json").exists():
        die("falta transcript.json (rode transcrever)")
    if leg.exists() and a.refazer:
        for s in ("frames_fg", "frames_bg"):
            shutil.rmtree(leg / s, ignore_errors=True)
        for s in ("matte.fps", "safe-zones.json", "envelope.json"):
            (leg / s).unlink(missing_ok=True)
        shutil.copy2(src, leg / "source.mp4")
    if not leg.exists():
        say("criando o projeto HyperFrames em legenda/ ...")
        hf(["init", "legenda", "--non-interactive", "--video", P(src), "--skip-transcribe",
            "--resolution", "portrait", "--skill=embedded-captions"], cwd=d, log=d / "corte" / "_init.log")
        if not (leg / "source.mp4").exists():
            vs = list(leg.glob("*.mp4"))
            if len(vs) == 1:
                vs[0].rename(leg / "source.mp4")
            else:
                die("o init nao deixou o video em legenda/ (ver corte/_init.log)")
        say("instalando dependencias do projeto (sharp, puppeteer, gsap)...")
        run([NPM, "install", "--save-dev", "--save-exact", "sharp@0.35.3", "puppeteer@25.8.0", "gsap@3.15.0"],
            cwd=leg, log=leg / "_npm.log")
    shutil.copy2(d / "transcript.json", leg / "transcript.json")
    n = dur(leg / "source.mp4") * FPS
    if getattr(a, "sem_recorte", False):
        # Tema com todo o texto NA FRENTE da pessoa (ex.: anchor-destaque, sem hero): o recorte entra na composicao
        # sem mudar nenhum pixel. Quadros transparentes no lugar dele fazem o motor pular os 15-18 min de CPU.
        fg = leg / "frames_fg"
        shutil.rmtree(fg, ignore_errors=True)
        fg.mkdir()
        vazio = leg / "_vazio.png"
        run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black@0.0:s=%dx%d,format=rgba" % (W, H),
             "-frames:v", "1", P(vazio)])
        for i in range(1, int(n) + 3):
            shutil.copyfile(vazio, fg / ("f_%04d.png" % i))   # copia: o NTFS limita 1023 links por arquivo
        say("sem recorte da pessoa: %d quadros transparentes (texto atras dela fica indisponivel)" % (int(n) + 2))
    if not getattr(a, "sem_recorte", False):
        say("recortando a pessoa em %d quadros. Estimativa: %.0f min (uns 4,4 quadros por segundo neste PC)" % (n, n / 4.4 / 60))
    run([git_bash(), P(MOTOR / "prepare.sh"), P(leg)], env=amb(), log=leg / "_prepare.log")
    if not (leg / "safe-zones.json").exists():
        die("o prepare terminou sem safe-zones.json (ver legenda/_prepare.log)")
    sz = json.loads((leg / "safe-zones.json").read_text(encoding="utf-8"))
    ok = (sz.get("heroBands") or {}).get("feasible")
    if getattr(a, "sem_recorte", False):
        say("matte pronto (modo sem recorte, para tema com o texto na frente da pessoa)", "ok")
        return
    say("matte pronto. Texto ATRAS da pessoa nesta gravacao: %s" %
        ("viavel" if ok else "INVIAVEL (ela ocupa o quadro; palavra-chave vai em card, nao em 'hero')"), "ok")


def _sincroniza_legenda(d: Path) -> Path:
    leg = d / "legenda"
    if not (leg / "frames_fg").exists():
        die("falta o recorte em legenda/frames_fg (rode matte)")
    if not (d / "legenda.json").exists():
        die("falta legenda.json (rode linhas, ou escreva os blocos)")
    shutil.copy2(d / "legenda.json", leg / "theme.json")
    tj = json.loads((d / "legenda.json").read_text(encoding="utf-8"))
    if "destaque" in tj.get("dna", ""):   # caixa alta, Sora 76 com contorno: acima de ~19 letras corta nas bordas
        largas = [" ".join(l) for l in tj.get("lines", []) if len(" ".join(l)) > 19]
        if largas:
            die("bloco largo demais para o tema destaque (corta nas bordas, o verificador do motor nao pega): %s. "
                "Divida em dois no legenda.json" % "; ".join(largas))
    shutil.copy2(d / "transcript.json", leg / "transcript.json")
    return leg


def cmd_legenda(a):
    d = proj(a.projeto)
    leg = _sincroniza_legenda(d)
    if a.previa:
        run([NODE, P(MOTOR / "make-theme.cjs"), P(leg)], env=amb())
        shutil.rmtree(leg / "preview", ignore_errors=True)
        run([NODE, P(MOTOR / "preview-frames.cjs"), P(leg), *a.previa], env=amb(), log=leg / "_preview.log")
        say("previa em %s (olhe ANTES de renderizar)" % (leg / "preview" / "sheet.png"), "ok")
        return
    say("renderizando a legenda (uns 3 s de render por segundo de video neste PC)...")
    (leg / "final_fx.mp4").unlink(missing_ok=True)
    run([git_bash(), P(MOTOR / "render-theme.sh"), P(leg)], env=amb(), log=leg / "_render.log")
    log = (leg / "_render.log").read_text(encoding="utf-8", errors="replace")
    for l in log.splitlines():
        if re.search(r"\[render\]\s+(overflow|rail-climax|occlusion|timing)", l):
            say(l.strip())
    say("legenda/final_fx.mp4: %.1f s" % dur(leg / "final_fx.mp4"), "ok")


def cmd_cards(a):
    import gera_cards
    d = proj(a.projeto)
    if not (d / "cards.json").exists():
        die("falta cards.json na raiz do projeto (formato no cabecalho de esteira/cards/gera_cards.py)")
    entrada = d / "corte" / "source.mp4" if a.sem_legenda else d / "legenda" / "final_fx.mp4"
    if not entrada.exists():
        die("falta %s" % entrada)
    pub = d / "cards" / "public"
    for s in ("fonts", "vendor", "cards"):
        (pub / s).mkdir(parents=True, exist_ok=True)
    for f in (CARDS / "assets" / "fonts").glob("*"):
        shutil.copy2(f, pub / "fonts" / f.name)
    shutil.copy2(CARDS / "assets" / "vendor" / "gsap.min.js", pub / "vendor" / "gsap.min.js")
    vin = pub / "input-video.mp4"
    marca = pub / ".entrada"
    assin = "%s|%d|%d" % (entrada.name, entrada.stat().st_size, int(entrada.stat().st_mtime))
    if not vin.exists() or not marca.exists() or marca.read_text() != assin:
        say("preparando o video de entrada (um quadro-chave por segundo, senao a imagem trava no render)...")
        run([FFMPEG, "-v", "error", "-y", "-i", P(entrada), *venc(18), "-g", FPS, "-keyint_min", FPS,
             "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-c:a", "aac", "-b:a", "160k", P(vin)])
        marca.write_text(assin)
    total = dur(d / "corte" / "source.mp4" if a.sem_legenda else d / "legenda" / "final_fx.mp4")
    cs = gera_cards.gerar(P(d / "cards.json"), P(d / "transcript.json"), P(pub), round(total, 3), a.topo)
    for c in cs:
        say("%s %-8s %7.2f -> %7.2f" % (c["id"], c["tipo"], c["startSec"], c["endSec"]))
    if a.previa:
        shutil.rmtree(pub / "snapshots", ignore_errors=True)
        # --no-describe: sem ele o snapshot manda os quadros para o Gemini descrever
        hf(["snapshot", "public", "--at", a.previa, "--no-describe"], cwd=d / "cards", log=d / "cards" / "_snapshot.log")
        say("previa em %s" % (pub / "snapshots" / "contact-sheet.jpg"), "ok")
        return
    say("renderizando %d cards sobre o video..." % len(cs))
    (d / "cards" / "output.mp4").unlink(missing_ok=True)
    hf(["render", "public", "--skill=talking-head-recut", "-o", "output.mp4", "--fps", str(FPS), "--lint-verbose"],
       cwd=d / "cards", log=d / "cards" / "_render.log", PRODUCER_BROWSER_GPU_MODE="hardware")
    log = (d / "cards" / "_render.log").read_text(encoding="utf-8", errors="replace")
    for l in log.splitlines():
        if re.search(r"Lint:|\bwarn(ing)?\b.*:|✗|error", l, re.I) and "Render:trace" not in l:
            say(l.strip()[:200], "!")
    say("cards/output.mp4: %.1f s" % dur(d / "cards" / "output.mp4"), "ok")


def cmd_exportar(a):
    d = proj(a.projeto)
    for cand in (d / "narrado" / "output.mp4", d / "cards" / "output.mp4", d / "legenda" / "final_fx.mp4", d / "corte" / "source.mp4"):
        if cand.exists():
            fonte = cand
            break
    else:
        die("nada para exportar ainda")
    (d / "entrega").mkdir(exist_ok=True)
    nome = a.nome or a.projeto
    cheio, leve = d / "entrega" / ("%s (completo).mp4" % nome), d / "entrega" / ("%s (leve).mp4" % nome)
    for alvo in (cheio, leve):
        if alvo.exists() and not a.sobrescrever:
            die("%s ja existe (use --nome outro, ou --sobrescrever)" % alvo.name)
    shutil.copy2(fonte, cheio)
    run([FFMPEG, "-v", "error", "-y", "-i", P(fonte), *venc(23), "-pix_fmt", "yuv420p",
         "-movflags", "+faststart", "-c:a", "aac", "-b:a", "128k", P(leve)])
    say("de %s" % fonte.relative_to(d))
    for alvo in (cheio, leve):
        say("%s  (%.0f MB, %.1f s)" % (alvo, alvo.stat().st_size / 1e6, dur(alvo)), "ok")


def cmd_estado(a):
    d = proj(a.projeto)
    itens = [("bruto", lambda: bruto(d).name),
             ("cortes.txt", lambda: "%d trecho(s)" % len(intervalos(d / "cortes.txt")) if (d / "cortes.txt").exists() else None),
             ("corte/tomadas.txt", None), ("corte/base.mp4", None), ("transcript.json", None),
             ("zoom.txt", lambda: "%d intervalo(s)" % len(intervalos(d / "zoom.txt")) if (d / "zoom.txt").exists() else None),
             ("corte/source.mp4", None), ("legenda.json", None), ("legenda/frames_fg", None),
             ("legenda/final_fx.mp4", None), ("cards.json", None), ("cards/output.mp4", None)]
    for nome, f in itens:
        p = d / nome
        extra = ""
        if nome == "bruto":
            existe = (d / "bruto").exists() and any((d / "bruto").iterdir())
        else:
            existe = p.exists()
        if existe:
            try:
                extra = f() if f else ("%.1f s" % dur(p) if p.suffix == ".mp4" else "")
            except SystemExit:
                extra = "?"
        print("  [%s] %-22s %s" % ("x" if existe else " ", nome, extra or ""))
    ent = sorted((d / "entrega").glob("*.mp4")) if (d / "entrega").exists() else []
    for e in ent:
        print("      entrega: %s (%.0f MB)" % (e.name, e.stat().st_size / 1e6))


def cmd_final(a):
    """Composicao final + velocidade + entrega, a partir de cards/output.mp4 e do studio.json."""
    sys.path.insert(0, P(RAIZ / "esteira"))
    import finalizar
    d = proj(a.projeto)
    say("mixando (voz + extras do studio.json), nivelando em -16 LUFS, aplicando a velocidade e exportando...")
    for f in finalizar.finalizar(d, a.nome or a.projeto, a.velocidade):
        say("%s  (%.0f MB, %.1f s)" % (f, f.stat().st_size / 1e6, dur(f)), "ok")


def cmd_studio(a):
    """Timeline no HyperFrames Studio. Sobe so o servidor (--no-open): voce abre o link quando quiser,
    sem janela roubando a tela cheia (pedido de 17/11/2026)."""
    sys.path.insert(0, P(RAIZ / "esteira" / "studio"))
    import montar_studio
    d = proj(a.projeto)
    st = d / "studio"
    if a.parar:
        if st.exists():
            hf(["preview", "--stop"], cwd=st)
        say("Studio desligado", "ok")
        return
    if a.trazer:
        mud = montar_studio.trazer(d)
        for m in mud:
            say(m)
        say("cards.json atualizado (copia do anterior em cards.antes-studio.json). Proximo: cards e a composicao final"
            if mud else "nenhum card mudou no Studio", "ok")
        return
    montar_studio.montar(d)
    hf(["lint"], cwd=st, log=st / "_lint.log")
    hf(["preview", "--background", "--no-open", "--port", str(a.porta)], cwd=st, log=st / "_preview.log")
    say("Studio no ar: http://localhost:%d/#project/studio  (abre no navegador quando quiser)" % a.porta, "ok")
    say("faixas: video, legenda (camada pronta), cards, e os extras de studio.json. Mexeu nos cards? rode: studio %s --trazer" % a.projeto)


def main():
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace", line_buffering=True)
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Esteira de edicao de Reels verticais", formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split("\n\n", 1)[1])
    sub = ap.add_subparsers(dest="cmd", required=True)

    def novo(nome, fn, ajuda):
        s = sub.add_parser(nome, help=ajuda)
        s.add_argument("projeto")
        s.set_defaults(fn=fn)
        return s

    s = novo("novo", cmd_novo, "cria o projeto e guarda o bruto")
    s.add_argument("video")
    s.add_argument("--mover", action="store_true", help="move o video em vez de copiar")
    novo("modelo", cmd_modelo, "padrao: copia de esteira/modelo/ os scripts de legenda, cards e efeitos")
    s = novo("analisar", cmd_analisar, "mapa de tomadas")
    s.add_argument("--db", type=float, default=-30)
    s.add_argument("--min", type=float, default=0.35)
    s = novo("cortar", cmd_cortar, "corta, nivela e converte para 30 fps")
    s.add_argument("--db", default="-35")
    s.add_argument("--min", default="0.20")
    s.add_argument("--folga", default="0.08")
    novo("transcrever", cmd_transcrever, "tempo por palavra do video cortado")
    s = novo("zoom", cmd_zoom, "punch-in de zoom.txt")
    s.add_argument("--fator", default="1.12")
    s.add_argument("--ancora", default="0.38", help="0 = prende o topo, 1 = prende a base; 0.38 mantem o rosto")
    s = novo("linhas", cmd_linhas, "rascunho dos blocos de legenda")
    s.add_argument("--fortes", type=int, default=3, help="palavras fortes por bloco")
    s.add_argument("--max", type=int, default=4, help="maximo de palavras por bloco")
    s.add_argument("--anuncio", action="store_true", help="legenda na faixa 270-1250 px (anuncio)")
    s.add_argument("--forcar", action="store_true")
    s = novo("matte", cmd_matte, "recorte da pessoa (lento)")
    s.add_argument("--refazer", action="store_true", help="refaz depois de mudar corte/source.mp4")
    s.add_argument("--sem-recorte", action="store_true",
                   help="nao recorta a pessoa (segundos em vez de 15 min); so para legenda toda na frente dela, como o anchor-destaque")
    s = novo("legenda", cmd_legenda, "grava a legenda")
    s.add_argument("--previa", nargs="+", metavar="SEG", help="so gera quadros de previa nestes segundos")
    s = novo("cards", cmd_cards, "cards de palavra-chave")
    s.add_argument("--previa", metavar="SEG,SEG", help="so tira quadros nestes segundos (ex: 15,30,50)")
    s.add_argument("--topo", type=int, help="altura dos cards em px (padrao do cards.json, senao 170)")
    s.add_argument("--sem-legenda", action="store_true", help="usa corte/source.mp4 como base")
    s = novo("exportar", cmd_exportar, "copia final + versao leve")
    s.add_argument("--nome", help="nome do arquivo de entrega (padrao: nome do projeto)")
    s.add_argument("--sobrescrever", action="store_true")
    novo("estado", cmd_estado, "o que ja foi feito")
    s = novo("final", cmd_final, "mixagem + extras de studio.json + velocidade + entrega")
    s.add_argument("--nome", help="nome do arquivo de entrega (padrao: nome do projeto)")
    s.add_argument("--velocidade", type=float, help="padrao: a de studio.json (senao 1.0)")
    s = novo("studio", cmd_studio, "timeline e previa ao vivo no HyperFrames Studio")
    s.add_argument("--porta", type=int, default=3017)
    s.add_argument("--trazer", action="store_true", help="grava no cards.json o tempo dos cards mexidos no Studio")
    s.add_argument("--parar", action="store_true", help="desliga o servidor do Studio")
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
