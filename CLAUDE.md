# Edição de vídeo vertical por conversa

Esta pasta edita vídeo em pé (1080 x 1920, 30 quadros por segundo) de uma pessoa falando para a câmera: Reels, TikTok
e Shorts. O dono da pasta larga o vídeo cru e pede; você corta, legenda, põe zoom, cards e efeitos, e entrega o MP4.

Antes de editar qualquer coisa, ler nesta ordem:

1. `docs/ESTEIRA.md`: o passo a passo e os comandos.
2. `docs/PEGADINHAS.md`: o que já deu errado. Cada item custou tempo de verdade.
3. `docs/SEU-ESTILO.md`: onde mudar cores, fontes, legenda, cards e efeitos.

## Como responder

- Português do Brasil, resultado primeiro, curto. Dizer o que foi feito, o que não foi e o que não foi testado.
- Pedido claro: fazer, sem pedir confirmação. Pedido ambíguo: escolher o óbvio e avisar.
- Trabalho longo (render de minutos): avisar em uma linha o que está rodando. Não ficar em silêncio.
- Quando o dono disser que tem algo errado, descobrir pela própria análise: reler as tomadas, a transcrição e os
  quadros até achar a causa.

## O fluxo de um vídeo novo

```
python esteira/esteira.py novo <nome> "C:\caminho\video.mp4"
python esteira/esteira.py modelo <nome>          # copia o padrao pronto (legenda, cards, efeitos, 1.1x)
python esteira/esteira.py analisar <nome>        # corte/tomadas.txt: cada trecho de fala com tempo e texto
  (ler tomadas.txt e escrever cortes.txt NA RAIZ do projeto)
python esteira/esteira.py cortar <nome> --db -35 --min 0.10 --folga 0.045
python esteira/corte/buracos.py projetos/<nome>/corte/base.mp4
python esteira/esteira.py transcrever <nome>     # ler o texto ate o fim: e a conferencia do corte
  (escrever projetos/<nome>/_q/montar.py a partir de esteira/modelo/montar.exemplo.py)
cd projetos/<nome> ; python _q/montar.py ; cd som ; python audio/synth.py sfx ; cd ../../..
python esteira/esteira.py zoom <nome>
python esteira/esteira.py matte <nome> --sem-recorte
python esteira/esteira.py cards <nome> --previa 5,20,40 --sem-legenda    # olhar antes de renderizar
python esteira/esteira.py legenda <nome> --previa 5,20,40                 # olhar antes de renderizar
python esteira/esteira.py legenda <nome>
python esteira/esteira.py cards <nome>
python esteira/esteira.py final <nome> --nome "Titulo do video" --velocidade 1.1
```

A entrega sai em `<sua pasta de usuário>\Videos\Edicoes\<Titulo do video>\`, com o bruto e o editado. A variável
`ENTREGA_DIR` troca esse lugar.

## Regras de edição

1. **O bruto nunca é alterado.** Cada etapa grava arquivo novo.
2. **Ponto de corte vem de ferramenta**, nunca de estimativa: silêncio pelo áudio, fala pela transcrição com tempo por
   palavra. O áudio diz ONDE a pessoa parou; a transcrição diz O QUE ela disse.
3. **Frase regravada: fica a última tomada completa.** Vale mesmo quando a última tomada deixa de fora algo que a
   anterior tinha.
4. **Depois de cortar, transcrever de novo e ler até o fim.** Frase repetida que sobrou volta para o `cortes.txt`.
   O `cortar` avisa "CONFERIR no audio" quando alguma palavra ficou de fora: ouvir o trecho.
5. **Medir os buracos** com `buracos.py` depois de todo corte. Pausa esquecida no fim de tomada é o defeito que mais
   aparece para quem assiste.
6. **Conferir todo número da transcrição** contra o áudio. O Parakeet já trocou "15 anos" por "1".
7. **Olhar um quadro antes de legendar.** Vídeo que já chega legendado não recebe outra legenda por cima.
8. **Prévia antes de render** (`--previa`). Render custa minutos; prévia custa segundos.
9. **Zona segura.** O Instagram cobre uns 150 px em cima e quase 400 embaixo. Em anúncio, texto só entre 270 e 1250 px
   de altura.
10. **Card repete o que foi dito, não inventa.** Nada de número, prazo ou promessa que não esteja na fala.
11. **Card não cobre a boca.** Se cobrir, `TOPO=205` no `montar.py` sobe os cards para cima da cabeça.
12. **Ler os avisos de todo render.** Não rodar em modo silencioso.

## Cuidados

- **Nada sai do computador sem o dono pedir.** Não usar `hyperframes publish` e não mandar vídeo para lugar nenhum.
- **`hyperframes snapshot` manda os quadros para o Gemini** se não levar `--no-describe`. A esteira já passa a opção.
- **Nunca abrir navegador ou janela sozinho.** O Studio sobe com `--no-open` e o dono abre o link quando quiser.
- Vídeo e quadros não entram no git (`.gitignore`). Só os arquivos de decisão de cada projeto.
- `motor-legenda/` é uma cópia ajustada do HyperFrames 0.8.143 e `vendor/hyperframes-plugin/` fixa essa versão para a
  esteira. Atualizar o plugin no Claude Code não muda a esteira.
