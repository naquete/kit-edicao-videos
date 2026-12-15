# motor-legenda

Cópia dos scripts do fluxo `embedded-captions` do HyperFrames (HeyGen), versão 0.8.143,
licença Apache-2.0 (arquivo `LICENSE` nesta pasta). Trazida do plugin instalado no Claude
Code em 10/10/2026 e ajustada para vídeo em pé.

Fica aqui, e não no plugin, por dois motivos: o plugin é somente leitura e é sobrescrito a
cada atualização, e o compilador só lê tema de dentro da própria pasta.

## O que foi mudado em relação ao original

1. `scripts/hf-cli.cjs`: passa a localizar o HyperFrames pelo plugin instalado no Claude
   Code (variável `HF_PLUGIN_CLI`, senão a versão mais nova no cache de plugins). O
   original só achava o plugin quando o script estava dentro dele.
2. `scripts/make-theme.cjs`: a legenda (classe `.rail`) passou a aceitar o peso da fonte
   pelo tema (`body.weight`). No original a legenda saía sempre fina.
3. `themes/anchor-vertical.json` e `themes/anchor-vertical-anuncio.json`: temas novos, derivados do
   `anchor`, para 1080 x 1920. Fonte 72, peso 700, sombra dura, branco com destaque amarelo
   `#FFD23F`. O primeiro põe a legenda a 500 px da base (Reels orgânico); o segundo a
   760 px (anúncio, faixa livre de 270 a 1250 px).

4. `scripts/make-theme.cjs` (17/11/2026): entrada nova `destaque` no paradigma `rail`. O bloco
   inteiro entra com pop, a palavra falada acende em amarelo e volta ao branco na seguinte, e a
   palavra de `minors` ganha tarja vermelha (`palette.tarja`) e fica marcada. Os `fromTo` levam
   `immediateRender: false`: sem isso as palavras ainda não ditas aparecem amarelas e ampliadas.
   Tema `themes/anchor-destaque.json` (caixa alta, Sora 700 com contorno de 7 px, a 520 px da
   base). É o estilo das referências de 10/10/2026; usado pela primeira vez no vídeo do 13º.

Nada mais foi alterado. `dna/`, `modes/` e `assets/` são os originais.

## Quando o plugin atualizar

Esta cópia continua na 0.8.143 e continua funcionando com o HyperFrames mais novo enquanto
os comandos `remove-background` e `render` não mudarem. Se um render falhar depois de uma
atualização do plugin, o primeiro suspeito é essa diferença de versão: copiar de novo
`scripts/` do plugin e reaplicar as mudanças 1 e 2.

## Uso

Não se roda nada daqui na mão. A esteira (`esteira/esteira.py`, comandos `matte` e
`legenda`) chama `prepare.sh`, `make-theme.cjs`, `preview-frames.cjs` e `render-theme.sh`.
