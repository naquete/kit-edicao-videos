# Pegadinhas

Tudo aqui aconteceu de verdade, em dezenas de vídeos editados com esta esteira.

## Corte

- **A transcrição mente sobre onde a pessoa parou.** Ela estica uma palavra por cima do silêncio: a palavra "a" já
  ficou de 39,7 s a 46,0 s, cobrindo uma pausa real de quase 3 segundos. Tomada se separa pelo áudio, nunca pelo tempo
  da palavra.
- **A transcrição também omite trecho inteiro.** Na dúvida, fatiar o áudio e transcrever os pedaços.
- **Cortar silêncio antes de ler esconde a tomada falsa.** O corte apaga a pausa que separa as tomadas e cola a ruim
  na boa. Achar as regravações no bruto (`analisar`), depois cortar tudo de uma vez.
- **Regravação que muda o texto.** A tomada abortada tinha uma frase que a regravação pulou. Manter as duas deixou o
  vídeo 8 segundos mais longo e com a frase repetida em parte. Vale a última tomada, inteira.
- **"Aham" no meio da gravação é tique de recomeço** e sai. Exceção: "aham" usado como resposta, emendado na frase
  seguinte, pode ficar.
- **`cortes.txt` dentro de `corte/` não vale.** O arquivo fica na raiz do projeto; no lugar errado a regravação não sai
  e nada avisa.
- **Sem folga o corte fica ofegante.** Se o resultado ficou acelerado, subir a `--folga` antes de mexer em qualquer
  outra coisa.
- **Frase que começa em vogal**: corte apertado come a primeira sílaba.
- **Gravação na rua: o silêncio não aparece.** Carro e buzina no meio da pausa quebram o limiar fixo. O cortador soma
  as pausas pela energia da fala, mas conferir sempre com o `buracos.py`.
- **O corte por energia come fim de frase falado baixinho.** "trabalha um e folga o outro" virou "trabalha um e
  folga". O `cortar` avisa "CONFERIR no audio"; o conserto é um `manter.txt` com o trecho do bruto.
- **`--db -31` come fim de palavra** ("República" virou "Repúbli"). Voltar para -35.
- **Recortou depois do `matte`?** Rodar `matte --refazer`: sem isso a legenda usa o vídeo antigo e o `final` sai com o
  corte velho.

## Transcrição

- **O Parakeet erra número.** Trocou "15 anos" por "1". Conferir todo número no áudio.
- **Gagueira vira palavra.** "Passadas, das, pra trás": o "das" solto sai à mão.
- **Palavra que o Parakeet não ouviu** some da transcrição e, portanto, da legenda. Comparar a transcrição com o que
  se ouve e inserir no `montar.py`.
- **O whisper.cpp do HyperFrames não se instala sozinho no Windows.** Por isso o Parakeet.

## Legenda

- **Vídeo já legendado.** Rodar legenda nele empilha duas. Olhar um quadro antes.
- **Os temas do HyperFrames são calibrados para 16:9.** No vertical a legenda sai pequena e colada na base. Por isso
  existem `anchor-vertical` e `anchor-destaque` em `motor-legenda/themes/`.
- **O motor só lê tema de dentro da própria pasta.** Tema novo vai em `motor-legenda/themes/`.
- **Bloco com mais de 19 letras corta nas bordas** no tema em caixa alta, e o verificador do motor não percebe. O
  `montar.py` recusa acima de 19. Mesmo com 19, palavra larga em destaque pode encostar na borda: olhar a prévia.
- **Carimbo com mais de uns 14 letras** quebra em duas linhas e sai da tela.
- **Âncora de card pega a primeira ocorrência da palavra.** "Pessoas" do fecho casou com "pessoas" de 8 segundos
  antes. Por isso cada âncora leva o tempo aproximado (`S("palavra", tempo)`).
- **Texto atrás da pessoa não funciona em close.** O `matte` avisa quando é inviável.
- **A folha de contato engana.** Quadro pego no meio da animação parece defeito. Conferir com quadros seguidos.

## Zona segura

- **O Instagram cobre uns 150 px em cima e quase 400 embaixo.** Legenda a 500 px da base.
- **Em anúncio a faixa livre é menor**: de 270 a 1250 px de altura (temas `-anuncio`).
- **Em close o card pode cobrir a boca.** `TOPO=205` sobe os cards para cima da cabeça.

## Render

- **`rail render failed` com o C: quase cheio.** A legenda grava cada quadro na pasta temporária: uns 29 GB para 2
  minutos de vídeo. Liberar espaço ou apontar o TEMP para outro disco:
  `$env:TEMP='D:\tmp-render'; $env:TMP='D:\tmp-render'; python esteira/esteira.py legenda <projeto>`.
  O motivo aparece em `legenda/_render.log`.
- **`rail render failed` com `ERR_UNSAFE_PORT` no `legenda/_render.log`**: o render sorteou uma porta que o Chrome
  bloqueia. Nada errado, é só rodar de novo.
- **Não renderizar em modo silencioso.** Ele esconde justamente o aviso que importa.
- **`snapshot` sem `--no-describe` manda os quadros para o Gemini.**
- **O `drawtext` do ffmpeg não roda em muito Windows** (falta o fontconfig). Texto na imagem vai por HTML.
- **Mexer em JSON pelo PowerShell 5.1** (`Set-Content -Encoding UTF8`) grava BOM e o `final` quebra com "Unexpected
  UTF-8 BOM". Editar com o Claude ou com Python.

## Ferramenta

- **Remotion não é o caminho para cortar material gravado.** Ele refaz em minutos o que o ffmpeg faz em segundos.
- **`node_modules` e vídeo em pasta sincronizada (OneDrive, Drive) dão problema.** Esta pasta fica fora.
- **Correção de um trecho não precisa de render do vídeo todo.** Renderizar só uma janela que comece e termine numa
  troca de bloco da legenda e emendar.
