# Kit de edição de vídeo com o Claude Code

Edição de vídeo vertical (Reels, TikTok, Shorts) de uma pessoa falando para a câmera, feita por conversa com o Claude
Code. Você larga o vídeo cru e pede; ele corta as regravações e os silêncios, aproxima a câmera em trechos alternados,
põe legenda palavra por palavra com destaque, cards de chamada, efeitos sonoros, nivela o volume e entrega o MP4.

Nada aqui é publicado em lugar nenhum: tudo roda no seu computador. A transcrição também é local (modelo Parakeet),
sem custo e sem chave de API.

## Começar

1. Baixe esta pasta para um lugar **fora** do OneDrive, Google Drive ou Dropbox (pasta sincronizada com vídeo e
   `node_modules` dá problema). Com o Git: `git clone https://github.com/naquete/kit-edicao-videos C:\edicao-videos`.
   Sem o Git: botão verde "Code" > "Download ZIP" e descompactar em `C:\edicao-videos`.
2. Instale tudo: `INSTALAR.md` (tem um script que faz quase tudo sozinho).
3. Abra o Claude Code dentro da pasta (`cd C:\edicao-videos` e depois `claude`).
4. Peça: `edita este vídeo: C:\caminho\do\video.mp4`. O Claude lê o `CLAUDE.md` e os `docs/` e segue a esteira.

## O que tem aqui

```
CLAUDE.md               regras que o Claude lê em toda conversa aberta nesta pasta
INSTALAR.md             o que instalar e como
instalar.ps1            instalador (Windows)
docs/
  ESTEIRA.md            o passo a passo, com os comandos e o tempo de cada etapa
  PEGADINHAS.md         tudo que já deu errado na prática e como não repetir
  SEU-ESTILO.md         como trocar cores, fontes, legenda, cards e efeitos para criar o seu estilo
esteira/
  esteira.py            o comando único (novo, analisar, cortar, transcrever, zoom, matte, legenda, cards, final...)
  corte/                cortador de silêncio e de regravação (ffmpeg)
  cards/                gerador dos cards de chamada
  modelo/               o padrão pronto: legenda em caixa alta, cards em painel, efeitos e 1.1x
  studio/               timeline no navegador (HyperFrames Studio)
motor-legenda/          motor de legenda do HyperFrames (HeyGen), ajustado para vídeo em pé
vendor/hyperframes-plugin/  lançador do HyperFrames 0.8.143, a versão em que tudo foi testado
.claude/skills/editar-video/  a skill /editar-video, que dispara este fluxo
```

## De onde vem cada peça

- **HyperFrames**, da HeyGen (código aberto, licença Apache 2.0): renderiza a legenda e os cards a partir de HTML,
  recorta a pessoa do fundo e tem o Studio, uma timeline no navegador. Entra como plugin do Claude Code.
- **FFmpeg**: corte, zoom, mixagem e volume.
- **Parakeet** (NVIDIA, via HyperFrames): transcrição com o tempo de cada palavra, local.
- **Python** com numpy e scipy: os efeitos sonoros são sintetizados, sem banco de sons.

## Requisitos da máquina

- Windows 10 ou 11. Funciona sem placa de vídeo; com placa NVIDIA o render final usa a GPU e fica mais rápido.
- Uns **40 GB livres no C:** durante a edição. O render da legenda grava cada quadro na pasta temporária.
- 16 GB de RAM ou mais.
