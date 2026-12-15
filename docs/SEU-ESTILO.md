# Criar o seu estilo

O kit vem com um padrão que já funciona: legenda em caixa alta com a palavra forte em amarelo, cards em painel escuro
com a cor de destaque, efeito sonoro em cada card e vídeo acelerado em 1.1x. Tudo isso se muda. O jeito mais fácil é
pedir ao Claude ("troca a cor de destaque para azul", "quero a legenda em outra fonte") e olhar a prévia; abaixo está
onde cada coisa mora, para saber o que pedir.

## Cores

- **Cards**: `esteira/cards/gera_cards.py`. `#e11d28` é a cor de destaque (vermelho) e `#FFD23F` o amarelo das chamadas.
  O fundo dos painéis é `#0a0a0c`.
- **Legenda**: `motor-legenda/themes/anchor-destaque.json` (cor do texto, da palavra em destaque, contorno e sombra).
- Pedir ao Claude para trocar em todos os lugares de uma vez e rodar `cards --previa` e `legenda --previa`.

## Legenda

- Os temas ficam em `motor-legenda/themes/`. O padrão é `anchor-destaque` (caixa alta, Sora extra bold, toda na frente
  da pessoa). `anchor-vertical` é a versão mais discreta, em caixa normal. Os terminados em `-anuncio` sobem a legenda
  para a faixa que a interface de anúncio não cobre.
- Há outros 25 temas prontos do HyperFrames (`arcade`, `neonsign`, `vhs`, `chalkboard`...). Eles foram feitos para
  vídeo deitado: em pé, pedir ao Claude para adaptar como foi feito com o `anchor-destaque` (tamanho da fonte e
  distância da base).
- Para trocar o tema de um vídeo: no fim do `_q/comum.py`, `"dna":"anchor-destaque"`. Para trocar de todos: em
  `esteira/modelo/comum.py`.
- Fontes embutidas em `motor-legenda/modes/standard/fonts/files/`: Anton, Audiowide, Baloo 2, Bangers, Bodoni Moda,
  Caveat, Chakra Petch, Cinzel, Cormorant Garamond, Creepster, Fredoka, Inter, Monoton, Orbitron, Permanent Marker,
  Press Start 2P, Rajdhani, Saira Stencil One, Shippori Mincho, Sora, Space Grotesk, Special Elite, Teko e VT323.
- A skill `/hyperframes:embedded-captions` conhece um catálogo de 35 estilos de legenda e serve para experimentar.

## Cards

- Tipos: `pilula`, `carimbo`, `titulo`, `lista`, `dado` (formato no cabeçalho de `gera_cards.py`).
- Posição: `TOPO` no `montar.py` (1165 entre a boca e a legenda; 205 em cima da cabeça).
- Ritmo: um card a cada 4 a 8 segundos prende mais; menos que isso cansa.
- Fonte: Inter bold, embutida em `esteira/cards/assets/fonts/`.

## Efeitos sonoros

- Sintetizados em `esteira/modelo/synth.py`, sem banco de som: `impact` e `sparkle` na abertura, `whoosh_in` em cada
  card, `ding` no fecho. Os tempos saem do `comum.py`.
- Volume: `studio.json`, campo `volume_db` dos efeitos (-9 dB no padrão).
- Para usar um som seu (um `.wav` licenciado), pôr como extra de áudio no `studio.json`.

## Ritmo

- Velocidade: `--velocidade` no `final` (1.1 no padrão; 1.0 deixa natural).
- Corte: `--db`, `--min` e `--folga` no `cortar` (ver `docs/ESTEIRA.md`).
- Zoom: o `zoom.txt` decide onde aproxima (12%).

## Referências

Achou um Reels com o estilo que quer? Peça ao Claude para assistir (`/watch <link>`, do plugin watch) e dizer o que dá
para copiar com esta esteira: tamanho e posição da legenda, ritmo dos cards, efeitos. Copiar a estrutura, não a marca
de outra pessoa.

## Guardar o seu padrão

Quando chegar num estilo que goste, peça ao Claude para gravar no `esteira/modelo/`: dali em diante todo
`esteira.py modelo` já começa no seu estilo.
