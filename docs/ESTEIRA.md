# A esteira, passo a passo

Tudo roda por `python esteira/esteira.py <comando> <projeto>`, a partir da raiz da pasta. A esteira é para vídeo em
pé (1080 x 1920, 30 quadros por segundo), com uma pessoa falando para a câmera.

Os tempos abaixo foram medidos num Ryzen 7 com RTX 5070, num vídeo que ficou com uns 2 minutos. Em máquina mais
fraca, conte o dobro.

| Etapa | Comando | O que sai | Tempo |
|---|---|---|---|
| 1 | `novo` | `projetos/<nome>/` com o bruto dentro | segundos |
| 2 | `modelo` | o padrão pronto copiado para o projeto | segundos |
| 3 | `analisar` | `corte/tomadas.txt` | 30 s |
| 4 | (decisão) | `cortes.txt` preenchido | leitura |
| 5 | `cortar` | `corte/base.mp4` | 3 min |
| 6 | `transcrever` | `transcript.json` | 15 s |
| 7 | (decisão) | `_q/montar.py` escrito: legenda, destaques, cards | leitura |
| 8 | `zoom` | `corte/source.mp4` | 40 s |
| 9 | `matte --sem-recorte` | `legenda/frames_fg/` | segundos |
| 10 | `legenda` | `legenda/final_fx.mp4` | 8 min |
| 11 | `cards` | `cards/output.mp4` | 2,5 min |
| 12 | `final` | a entrega, com efeitos, -16 LUFS e 1.1x | 1 min |

## 1. novo

```
python esteira/esteira.py novo meu-video "C:\caminho\video.mp4"
```

Copia o vídeo para `bruto/` (com `--mover`, move). Cria `cortes.txt` e `zoom.txt` vazios, com a explicação do formato
no cabeçalho.

Antes de seguir, olhar um quadro do bruto. Se já tiver legenda gravada, a etapa de legenda não se aplica: vai empilhar
uma legenda em cima da outra.

## 2. modelo

```
python esteira/esteira.py modelo meu-video
```

Copia de `esteira/modelo/` o que todo vídeo no padrão usa, sem sobrescrever o que já existe:

- `comum.py` vai para `_q/`: gera `legenda.json`, `cards.json` e os tempos dos efeitos.
- `synth.py` vai para `som/audio/`: sintetiza os efeitos (impacto, brilho, whoosh em cada card e um "ding" no fecho).
- `studio.json`: volume dos efeitos (-9 dB) e velocidade 1.1x.

Só o `_q/montar.py` é escrito à mão em cada vídeo (etapa 7). Exemplo completo e comentado em
`esteira/modelo/montar.exemplo.py`.

## 3. analisar

Transcreve o bruto na própria máquina (Parakeet, sem custo) e detecta os silêncios pelo áudio. Junta os dois em
`corte/tomadas.txt`: uma linha por trecho de fala, com o tempo de início e fim e o texto dito.

## 4. Decidir os cortes (`cortes.txt`)

O `cortes.txt` fica na **raiz do projeto** (não dentro de `corte/`). Ler `tomadas.txt` do começo ao fim. O padrão de
gravação é: a pessoa começa, erra, para e recomeça. Então a mesma frase aparece duas, três, cinco vezes seguidas.

- De cada frase regravada, fica a **última tomada completa**.
- Sai também: "aham", "uh-huh" e parecidos quando são tique de recomeço, frase abortada no meio, palavra solta depois
  de uma frase que já fechou, a cabeça e o rabo da gravação.
- Cuidado com a regravação que **muda o texto**: se a última tomada pula uma frase que a anterior tinha, a frase cai
  junto.

Cada linha é `inicio-fim  # motivo`, em segundos do bruto. O corte é exato, sem folga: a folga devolveria o pedaço ruim.

`manter.txt` (mesmo formato) protege um trecho que o corte de pausa não pode comer, como um fim de frase falado baixo.

## 5. cortar

```
python esteira/esteira.py cortar meu-video --db -35 --min 0.10 --folga 0.045
python esteira/corte/buracos.py projetos/meu-video/corte/base.mp4
```

Aplica o `cortes.txt`, tira as pausas (pelo silêncio e pela energia da fala), converte para 30 quadros por segundo em
1080 x 1920 e nivela o áudio para -16 LUFS. Esses números deixam o corte em cima, sem respiro. Se ficar ofegante,
com palavra colada na anterior, subir a `--folga`.

- O `cortar` avisa **"CONFERIR no audio"** com as palavras do bruto que ficaram fora do corte. Ouvir cada uma.
- O `buracos.py` mede as pausas que sobraram. Acima de 1 s somado, tem pausa escapando.
- `--db -31` é mais agressivo, mas come fim de palavra falado baixo. Na dúvida, -35.

## 6. transcrever

Tempo de cada palavra do vídeo já cortado. **Ler o texto impresso até o fim**: é a conferência do corte. Frase
repetida que sobrou volta para o `cortes.txt` e refaz a etapa 5.

Palavra errada se corrige no `montar.py` (ele parte do `transcript.orig.json` e grava o `transcript.json` corrigido).

## 7. Escrever o `_q/montar.py`

Copiar `esteira/modelo/montar.exemplo.py` para `projetos/<nome>/_q/montar.py` e trocar:

- **correções** da transcrição, conferidas no áudio;
- **B**: os blocos da legenda separados por `|`, palavra por palavra na ordem da transcrição, até 19 letras por bloco;
- **minors**: as palavras em amarelo, uma ou duas por frase forte;
- **CARDS**: um a cada 4 a 8 segundos, cada um entrando na palavra em que o assunto começa. Linha de até 22 letras;
- **DING** e **DING_PALAVRA**: o tempo e a palavra do fecho, onde toca o "ding" (`DING=None` para não tocar);
- **TOPO=205** se o card cair em cima da boca (sobe os cards para cima da cabeça). O padrão é 1165, entre a boca e a
  legenda.

Rodar dentro do projeto e depois gerar os efeitos:

```
cd projetos/meu-video
python _q/montar.py
cd som
python audio/synth.py sfx
```

O `montar.py` recusa bloco grande demais, linha de card grande demais e destaque que não existe na fala.

## 8. zoom

`zoom.txt` lista os intervalos do vídeo **já cortado** que recebem aproximação de 12%. Alternar: uma frase com zoom, a
seguinte sem. Isso esconde o pulo que o corte deixa quando duas tomadas têm o enquadramento quase igual.

O zoom tem de vir **antes** do `matte`. Recortou ou mudou o zoom depois? `matte --refazer`.

## 9. matte

Com o tema do padrão (`anchor-destaque`, toda a legenda na frente da pessoa), usar `--sem-recorte`: leva segundos.

Sem essa opção ele recorta a pessoa quadro a quadro (uns 18 minutos) para pôr texto **atrás** dela. Isso só funciona
em gravação aberta, com parede visível acima e ao lado; em close não dá, e o comando avisa.

## 10. legenda

```
python esteira/esteira.py legenda meu-video --previa 5,30,64
python esteira/esteira.py legenda meu-video
```

A prévia monta os quadros pedidos em `legenda/preview/sheet.png` em poucos segundos. Conferir: legível, não cobre a
boca, não sai pela borda. Só então renderizar.

## 11. cards

```
python esteira/esteira.py cards meu-video --previa 15,30,50 --sem-legenda
python esteira/esteira.py cards meu-video
```

Usa o vídeo já legendado como base. A prévia com `--sem-legenda` serve para ver os cards antes de ter a legenda.

Há cinco tipos de card: `pilula`, `carimbo`, `titulo`, `lista` e `dado`. O formato está no cabeçalho de
`esteira/cards/gera_cards.py`. O padrão usa `titulo` com painel e `pilula` para a chamada de comentário.

## 12. final

```
python esteira/esteira.py final meu-video --nome "Titulo do video" --velocidade 1.1
```

Mistura a voz com os efeitos de `studio.json`, nivela em -16 LUFS (o padrão das redes), acelera e entrega em
`<usuário>\Videos\Edicoes\<Titulo do video>\` o editado e uma cópia do bruto. `ENTREGA_DIR` troca a pasta.

Depois de entregar, conferir: duração, volume (`ffmpeg -i arquivo -af ebur128 -f null -`) e uma folha de quadros.

## Depois de aprovado

O projeto guarda as decisões (`cortes.txt`, `zoom.txt`, `transcript.json`, `legenda.json`, `cards.json`,
`_q/montar.py`). Os vídeos intermediários de `corte/`, `legenda/`, `cards/` e `mix/` podem ser apagados: somam de 4 a
9 GB por vídeo. Para reeditar, basta o bruto e as decisões.

## Outros formatos

A esteira entrega 9:16. Para feed 4:5, quadrado ou 16:9:
`python esteira/corte/formatar.py "arquivo.mp4" --formato feed`. Conferir antes: legenda e card podem ficar fora do
quadro.

## Timeline e prévia ao vivo: `studio`

```
python esteira/esteira.py studio meu-video            # monta projetos/meu-video/studio/ e sobe o servidor
python esteira/esteira.py studio meu-video --trazer   # grava no cards.json o tempo dos cards mexidos la
python esteira/esteira.py studio meu-video --parar    # desliga o servidor
```

Abre o projeto no HyperFrames Studio em `http://localhost:3017/#project/studio`. O servidor sobe sem abrir janela; o
link se abre quando quiser.

- Faixas: o vídeo com zoom, a legenda (depois de rodar `legenda`), um clipe por card e os extras de `studio.json`.
- O play no navegador é a prévia, sem render.
- Dá para mexer na posição e na duração dos cards, nos extras e no volume. O texto da legenda continua no
  `montar.py`.
- Depois de mexer: `--trazer`, `cards` e `final`.
