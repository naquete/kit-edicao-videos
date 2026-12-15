# -*- coding: utf-8 -*-
"""Composicao final de um projeto: cards/output.mp4 (legenda + cards) + extras de studio.json + mixagem nivelada
+ velocidade + entrega. Generaliza o mix/compor.py do video do 13o (17/11/2026).
Entrega: so o bruto e o editado, em <Videos>\\Edicoes\\<nome>\\ (ver entregar()).

studio.json (o mesmo que o comando `studio` le):
  {"extras": [
     {"id": "recortes", "tipo": "video", "arquivo": "recortes/out/01-verbas.mp4", "inicio": 45.68},
     {"id": "efeitos",  "tipo": "audio", "arquivo": "som/audio/sfx.wav", "inicio": 0, "volume_db": -9}
   ],
   "velocidade": 1.2}

Video extra entra por cima entre `inicio` e `inicio + duracao` (o som dele nao entra: mande o som como extra de audio).
Audio extra entra no volume_db pedido.
Codifica na GPU (NVENC) quando existe.
"""
from __future__ import annotations
import json, os, shutil, subprocess, sys
from pathlib import Path


def run(a):
    r = subprocess.run(a, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        sys.exit("[final] ffmpeg falhou:\n" + r.stderr[-3000:])
    return r.stderr


def dur(p: Path) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                                capture_output=True, text=True).stdout.strip())


def venc(q: int) -> list:
    tem = "h264_nvenc" in subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True,
                                         encoding="utf-8", errors="replace").stdout
    if tem:
        return ["-c:v", "h264_nvenc", "-preset", "p6", "-tune", "hq", "-rc", "vbr", "-cq", str(q + 1), "-b:v", "0"]
    return ["-c:v", "libx264", "-crf", str(q), "-preset", "slow"]


def finalizar(d: Path, nome: str, vel: float | None = None) -> list[Path]:
    vid = d / "cards" / "output.mp4"
    if not vid.exists():
        vid = d / "legenda" / "final_fx.mp4"
    if not vid.exists():
        sys.exit("[final] falta cards/output.mp4 (rode legenda e cards)")
    cfg = json.load(open(d / "studio.json", encoding="utf-8")) if (d / "studio.json").exists() else {}
    vel = float(vel if vel is not None else cfg.get("velocidade", 1.0))
    extras = [x for x in cfg.get("extras", []) if (d / x["arquivo"]).exists()]
    (d / "mix").mkdir(exist_ok=True)

    # 1. mixagem: voz do video + audios extras no volume pedido
    ins, fc, rot = ["-i", str(vid)], ["[0:a]aresample=48000,aformat=channel_layouts=stereo[v]"], ["[v]"]
    aud = [x for x in extras if x["tipo"] == "audio"]
    for k, x in enumerate(aud, 1):
        ins += ["-i", str(d / x["arquivo"])]
        ms = int(float(x.get("inicio", 0)) * 1000)
        fc.append("[%d:a]aresample=48000,aformat=channel_layouts=stereo,volume=%sdB,adelay=%d|%d[x%d]"
                  % (k, x.get("volume_db", 0), ms, ms, k))
        rot.append("[x%d]" % k)
    fc.append("%samix=inputs=%d:normalize=0:duration=first[out]" % ("".join(rot), len(rot)))
    mixb = d / "mix" / "mix_bruto.wav"
    run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(fc), "-map", "[out]", "-c:a", "pcm_s24le", str(mixb)])

    # 2. loudnorm em duas passadas (-16 LUFS, -1,5 dBTP)
    err = run(["ffmpeg", "-hide_banner", "-i", str(mixb), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"])
    j = json.loads(err[err.rindex("{"):err.rindex("}") + 1])
    af = ("loudnorm=I=-16:TP=-1.5:LRA=11:measured_I=%s:measured_TP=%s:measured_LRA=%s:measured_thresh=%s:offset=%s:linear=true"
          % (j["input_i"], j["input_tp"], j["input_lra"], j["input_thresh"], j["target_offset"]))
    mixf = d / "mix" / "mix_final.wav"
    run(["ffmpeg", "-v", "error", "-y", "-i", str(mixb), "-af", af + ",aresample=48000", "-c:a", "pcm_s24le", str(mixf)])

    # 3. imagem: videos extras por cima + audio final + velocidade, numa passada so
    ins, fc, ult = ["-i", str(vid)], [], "[0:v]"
    vids = [x for x in extras if x["tipo"] == "video"]
    for k, x in enumerate(vids, 1):
        a0 = float(x.get("inicio", 0))
        a1 = a0 + dur(d / x["arquivo"])
        ins += ["-itsoffset", str(a0), "-i", str(d / x["arquivo"])]
        fc.append("[%d:v]format=yuv420p[e%d];%s[e%d]overlay=0:0:enable='between(t,%.3f,%.3f)':eof_action=pass[o%d]"
                  % (k, k, ult, k, a0, a1 - 0.001, k))
        ult = "[o%d]" % k
    na = len(vids) + 1
    ins += ["-i", str(mixf)]
    fc.append("%ssetpts=PTS/%s,fps=30,format=yuv420p[vf]" % (ult, vel))
    fc.append("[%d:a]atempo=%s[af]" % (na, vel) if vel != 1.0 else "[%d:a]anull[af]" % na)
    final = d / "mix" / ("final_%sx.mp4" % vel)
    run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(fc), "-map", "[vf]", "-map", "[af]",
         *venc(16), "-g", "30", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
         "-movflags", "+faststart", str(final)])

    # 4. entrega
    return entregar(d, nome, final)


def pasta_entrega() -> Path | None:
    """Pasta onde sai a entrega: <usuario>\\Videos\\Edicoes. ENTREGA_DIR troca o lugar."""
    p = Path(os.environ.get("ENTREGA_DIR") or Path.home() / "Videos" / "Edicoes")
    p.mkdir(parents=True, exist_ok=True)
    return p


def entregar(d: Path, nome: str, editado: Path) -> list[Path]:
    """Entrega so o bruto e o editado, numa pasta por video: <entrega>/<nome>/<nome> (editado).mp4 e (bruto).
    Sem versao leve."""
    base = pasta_entrega() or d / "entrega"
    pasta = base / nome if base != d / "entrega" else base
    pasta.mkdir(parents=True, exist_ok=True)
    ed = pasta / ("%s (editado).mp4" % nome)
    run(["ffmpeg", "-v", "error", "-y", "-i", str(editado), "-c", "copy", "-movflags", "+faststart", str(ed)])
    saida = [ed]
    pj = json.loads((d / "projeto.json").read_text(encoding="utf-8")) if (d / "projeto.json").exists() else {}
    bruto = d / "bruto" / pj.get("bruto", "") if pj.get("bruto") else None
    if bruto and bruto.is_file():
        br = pasta / ("%s (bruto)%s" % (nome, bruto.suffix))
        if not br.exists() or br.stat().st_size != bruto.stat().st_size:
            shutil.copy2(bruto, br)
        saida.append(br)
    return saida


if __name__ == "__main__":
    p = Path(sys.argv[1]).resolve()
    for f in finalizar(p, sys.argv[2] if len(sys.argv) > 2 else p.name):
        print(f)
