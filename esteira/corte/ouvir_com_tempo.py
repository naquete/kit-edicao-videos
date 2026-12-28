# -*- coding: utf-8 -*-
"""Transcreve pela OpenAI e diz QUANDO cada palavra foi falada.

O gpt-transcribe entende melhor que o Whisper, mas nao informa tempo nenhum, e o
whisper-1 (o unico que informa) sai do ar em 26/02/2027. Aqui o tempo sai do audio:
  1. acha a fala e as pausas pelo volume;
  2. manda pedacos de ate 25 s, cortados nas pausas: e deles que sai o TEXTO;
  3. manda os mesmos trechos em pedacinhos de 0,8 a 1,6 s, cortados no ponto mais
     quieto: como se sabe onde cada um comeca, eles dizem o TEMPO;
  4. casa as letras de um com as do outro.

Medido em 27/12/2026 em quatro videos do escritorio (8 min, texto corrigido a mao):
                              palavras erradas     inicio da palavra (metade ate / 90% ate)
                              Whisper    este      Whisper           este
  so a voz                     4,5%      1,9%       97 / 290 ms       92 / 296 ms
  com musica e efeitos         5,1%      1,9%      113 / 330 ms      118 / 369 ms
  ligacao ruidosa, 11 min      1,7%      1,7%      (sem referencia de tempo)
Em silencio, ruido e musica sem voz nao inventa nada. Custo: US$ 0,012 por minuto de
video (cada pedacinho e cobrado em segundos inteiros). So usa ffmpeg e Python puro.

  from ouvir_com_tempo import ouvir
  r = ouvir("video.mp4", chave)   # {"duration", "text", "words": [{word,start,end}], "segments": [{start,end,text}]}

⚠️ Este arquivo e copiado, igual, em: skill editar-video, kit-edicao-videos, Estudio IA,
Edicao Videos Henriette (esteira/corte) e no agente que baixa e transcreve video.
Mudou aqui, copie para os outros.
"""
from __future__ import annotations
import array, concurrent.futures as cf, http.client, io, json, math, operator, re, shutil, subprocess, threading, time
import unicodedata, uuid, wave

MODELO = "gpt-transcribe"
TAXA = 16000                 # o modelo ouve em 16 kHz
QUADRO = TAXA // 100         # 10 ms
PAUSA = 0.14                 # silencio menor que isto nao separa trecho
PEDACO = (12.0, 25.0)       # texto: curto demais perde o contexto, comprido demais o modelo "limpa" a fala
RESPIRO = 0.30               # folga em volta do pedaco, sem entrar no vizinho
PEDACINHO = (0.8, 1.6)       # tempo: menor corta palavra demais, maior perde precisao
AO_MESMO_TEMPO = 24


class Recusa(Exception):
    """A OpenAI recusou o pedido (chave, limite de gasto, arquivo)."""


# ------------------------------------------------------------------ audio
def abrir(midia):
    """-> amostras de 16 bits, mono, 16 kHz"""
    r = subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-v", "error", "-i", str(midia), "-vn", "-ac", "1",
                        "-ar", str(TAXA), "-f", "s16le", "-"], capture_output=True)
    if r.returncode or not r.stdout:
        raise RuntimeError("o FFmpeg nao conseguiu ler o audio: " + r.stderr.decode("utf-8", "replace").strip()[-200:])
    a = array.array("h")
    a.frombytes(r.stdout[:len(r.stdout) // 2 * 2])
    return a


def volume(a):
    """dB de cada quadro de 10 ms, suavizado com os vizinhos"""
    db = []
    for i in range(0, len(a) - QUADRO + 1, QUADRO):
        q = a[i:i + QUADRO]
        db.append(10 * math.log10((sum(map(operator.mul, q, q)) / QUADRO + 1) / 1073741824))
    return [sum(db[max(0, i - 1):i + 2]) / len(db[max(0, i - 1):i + 2]) for i in range(len(db))]


def onde_ha_som(db):
    """[(inicio, fim)] em segundos, separados por pausas de PAUSA ou mais"""
    if not db:
        return []
    o = sorted(db)
    alto, baixo = o[int(len(o) * .9)], o[int(len(o) * .05)]
    corte = max(baixo + .35 * (alto - baixo), alto - 32)
    if alto < -60:                       # audio mudo
        return []
    trechos, i = [], 0
    while i < len(db):
        if db[i] <= corte:
            i += 1; continue
        j = i
        while j < len(db) and db[j] > corte:
            j += 1
        if j - i >= 4:                   # menos de 40 ms e estalo
            if trechos and i - trechos[-1][1] < PAUSA * 100:
                trechos[-1][1] = j
            else:
                trechos.append([i, j])
        i = j
    return [(x / 100, y / 100) for x, y in trechos]


def fatiar(db, ini, fim, minimo, maximo):
    """corta um trecho sem pausa no quadro mais quieto, de preferencia perto do meio da faixa"""
    pontos = [ini]
    while fim - pontos[-1] > maximo:
        a, b = int((pontos[-1] + minimo) * 100), int(min(pontos[-1] + maximo, fim - minimo * .6) * 100)
        if b <= a:
            break
        meio = (a + b) / 2
        pontos.append(min(range(a, min(b, len(db))), key=lambda k: db[k] + 6 * abs(k - meio) / (b - a)) / 100)
    return list(zip(pontos, pontos[1:] + [fim]))


def em_pedacos(db, trechos, separar):
    """junta trechos vizinhos ate PEDACO, cortando na maior pausa; trecho comprido demais e fatiado antes.
    Pausa de `separar` segundos ou mais sempre divide."""
    minimo, maximo = PEDACO
    t = [f for a, b in trechos for f in (fatiar(db, a, b, minimo, maximo) if b - a > maximo else [(a, b)])]
    saida, i = [], 0
    while i < len(t):
        melhor, j = None, i
        while j < len(t) and t[j][1] - t[i][0] <= maximo:
            pausa = t[j + 1][0] - t[j][1] if j + 1 < len(t) else 9
            if pausa >= separar:
                melhor = (9, j); break
            if t[j][1] - t[i][0] >= minimo and (melhor is None or pausa > melhor[0]):
                melhor = (pausa, j)
            j += 1
        k = melhor[1] if melhor else max(i, j - 1)
        saida.append(t[i:k + 1])
        i = k + 1
    return saida


# ------------------------------------------------------------------ OpenAI
_linha = threading.local()


def _enviar(corpo, cabecalhos):
    for vez in range(2):                 # conexao reaproveitada pode ter caido: abre outra e repete uma vez
        c = getattr(_linha, "c", None)
        if c is None:
            c = _linha.c = http.client.HTTPSConnection("api.openai.com", timeout=120)
        try:
            c.request("POST", "/v1/audio/transcriptions", corpo, cabecalhos)
            r = c.getresponse()
            return r.status, r.read()
        except (http.client.HTTPException, OSError):
            c.close(); _linha.c = None
            if vez:
                raise


def pedir(amostras, chave, idioma="pt", contexto=""):
    """amostras -> texto. Tenta de novo quando a falha e passageira."""
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(TAXA); w.writeframes(amostras.tobytes())
    limite, corpo = uuid.uuid4().hex, bytearray()
    campos = [("model", MODELO), ("response_format", "json")]
    if idioma and idioma != "auto":
        campos.append(("languages[]", idioma))
    if contexto:
        campos.append(("prompt", contexto))
    for nome, valor in campos:
        corpo += f'--{limite}\r\nContent-Disposition: form-data; name="{nome}"\r\n\r\n{valor}\r\n'.encode("utf-8")
    corpo += (f'--{limite}\r\nContent-Disposition: form-data; name="file"; filename="a.wav"\r\n'
              "Content-Type: audio/wav\r\n\r\n").encode() + b.getvalue() + f"\r\n--{limite}--\r\n".encode()
    cab = {"Authorization": "Bearer " + chave, "Content-Type": "multipart/form-data; boundary=" + limite}
    for vez in range(6):
        try:
            codigo, resposta = _enviar(bytes(corpo), cab)
        except (http.client.HTTPException, OSError) as e:
            codigo, resposta = 0, str(e).encode()
        if codigo == 200:
            return (json.loads(resposta).get("text") or "").strip()
        texto = resposta.decode("utf-8", "replace")
        if codigo not in (0, 408, 409, 429, 500, 502, 503, 504) or "insufficient_quota" in texto:
            break
        time.sleep(min(20, 1.5 * 2 ** vez))
    try:
        motivo = json.loads(texto)["error"]["message"]
    except (ValueError, KeyError, TypeError):
        motivo = texto
    raise Recusa(f"a OpenAI respondeu {codigo or 'nada'}: {re.sub(r'sk-[A-Za-z0-9*_-]+', 'sk-...', str(motivo))[:200]}")


# ------------------------------------------------------------------ casar o texto com o tempo
def letras(p):
    s = unicodedata.normalize("NFKD", p.lower())
    return re.sub(r"[\W_]", "", "".join(c for c in s if not unicodedata.combining(c)))


def casar(a, b):
    """pares (i, j) de letras iguais no melhor alinhamento entre as duas cadeias"""
    n, m = len(a), len(b)
    antes, setas = [-j for j in range(m + 1)], []
    for i in range(1, n + 1):
        atual, seta, x = [-i] + [0] * m, bytearray(m + 1), a[i - 1]
        for j in range(1, m + 1):
            d, c, e = antes[j - 1] + (2 if x == b[j - 1] else -1), antes[j] - 1, atual[j - 1] - 1
            if d >= c and d >= e:
                atual[j], seta[j] = d, 1
            elif c >= e:
                atual[j], seta[j] = c, 2
            else:
                atual[j], seta[j] = e, 3
        setas.append(seta); antes = atual
    i, j, pares = n, m, []
    while i and j:
        s = setas[i - 1][j]
        if s == 1:
            if a[i - 1] == b[j - 1]:
                pares.append((i - 1, j - 1))
            i -= 1; j -= 1
        elif s == 2:
            i -= 1
        else:
            j -= 1
    return pares[::-1]


def tempos(palavras, pedaco, janelas, ouvidas):
    """inicio de cada palavra do pedaco, em segundos"""
    texto, dono = "", []
    for i, p in enumerate(palavras):
        x = letras(p); texto += x; dono += [(i, k) for k in range(len(x))]
    ouvido, quando = "", []
    for (a, b), o in zip(janelas, ouvidas):
        x = letras(o); ouvido += x; quando += [a + (b - a) * (k + .5) / len(x) for k in range(len(x))]
    ini = [None] * len(palavras)
    for i, j in casar(texto, ouvido):
        p, k = dono[i]
        if ini[p] is None:
            ini[p] = quando[j] - .055 * k - .03     # a letra k vem uns 55 ms por letra depois do comeco da palavra
    # palavra sem nenhuma letra casada: reparte o vao entre as vizinhas, pelo tamanho
    comeco, fim = pedaco[0][0], pedaco[-1][1]
    i = 0
    while i < len(ini):
        if ini[i] is not None:
            i += 1; continue
        j = i
        while j < len(ini) and ini[j] is None:
            j += 1
        a = ini[i - 1] if i else comeco
        b = ini[j] if j < len(ini) else fim
        pesos = [len(letras(p)) + 1 for p in palavras[max(0, i - 1):j]]
        total, soma = sum(pesos), 0 if i == 0 else pesos[0]
        for k in range(i, j):
            ini[k] = a + max(0, b - a) * soma / total
            soma += pesos[k - max(0, i - 1)]
        i = j
    for k in range(len(ini)):
        ini[k] = max(ini[k], comeco if k == 0 else ini[k - 1] + .02)
        # caiu dentro de uma pausa: a palavra comeca com o som seguinte
        for (_, x), (y, _) in zip(pedaco, pedaco[1:]):
            if x - .02 < ini[k] < y:
                ini[k] = y
    return [min(x, fim) for x in ini]


def frases(palavras):
    """junta as palavras em frases: fecha no ponto, na pausa de 0,7 s, ou na virgula quando ja passou de 7 s"""
    saida, atual = [], []
    for k, w in enumerate(palavras):
        atual.append(w)
        prox = palavras[k + 1]["start"] if k + 1 < len(palavras) else None
        dura = w["end"] - atual[0]["start"]
        if prox is None or prox - w["end"] >= .7 or re.search(r"[.!?…]$", w["word"]) or (dura > 7 and re.search(r"[,;:]$", w["word"])) or dura > 12:
            saida.append({"start": atual[0]["start"], "end": w["end"], "text": " ".join(x["word"] for x in atual)})
            atual = []
    return saida


def ouvir(midia, chave, idioma="pt", contexto="", separar=2.0):
    """separar=0.7 para gravacao crua: cada tomada vai sozinha. Juntas, o modelo as vezes "limpa" a frase que a
    pessoa errou e repetiu, e e justamente ela que se quer achar."""
    a = abrir(midia)
    dur, db = len(a) / TAXA, volume(a)
    trechos = onde_ha_som(db)
    pedacos = em_pedacos(db, trechos, separar)

    def borda(k):                        # um respiro nas pontas, sem entrar no pedaco vizinho
        p = pedacos[k]
        ini = max(p[0][0] - RESPIRO, (pedacos[k - 1][-1][1] + p[0][0]) / 2 if k else 0)
        fim = min(p[-1][1] + RESPIRO, (pedacos[k + 1][0][0] + p[-1][1]) / 2 if k + 1 < len(pedacos) else dur)
        return ini, fim

    def mandar(ini, fim, ctx=""):
        ini, fim = max(0, ini), min(dur, fim)
        return pedir(a[int(ini * TAXA):int(fim * TAXA)], chave, idioma, ctx) if fim - ini >= .12 else ""

    janelas = [[f for x, y in p for f in fatiar(db, x, y, *PEDACINHO)] for p in pedacos]
    with cf.ThreadPoolExecutor(AO_MESMO_TEMPO) as ex:
        textos = [ex.submit(mandar, *borda(k), contexto) for k in range(len(pedacos))]
        curtos = [[ex.submit(mandar, x - .06, y + .06) for x, y in js] for js in janelas]
        try:
            textos = [f.result() for f in textos]
            curtos = [[f.result() for f in l] for l in curtos]
        except BaseException:
            ex.shutdown(wait=False, cancel_futures=True)   # uma recusa vale para todos: nao insiste nos outros
            raise

    palavras = []
    for p, texto, js, ouvidas in zip(pedacos, textos, janelas, curtos):
        ps = texto.split()
        ini = tempos(ps, p, js, ouvidas) if ps else []
        for k, (w, x) in enumerate(zip(ps, ini)):
            fim = ini[k + 1] if k + 1 < len(ps) else p[-1][1]
            som = next((y for z, y in p if z - .02 <= x <= y), fim)     # nao atravessa a pausa
            palavras.append({"word": w, "start": round(x, 3), "end": round(max(x + .04, min(fim, som)), 3)})
    return {"duration": dur, "text": " ".join(t for t in textos if t), "words": palavras, "segments": frases(palavras)}
