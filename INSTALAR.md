# Instalação

## Jeito rápido

Abra o PowerShell **dentro desta pasta** e rode:

```
powershell -ExecutionPolicy Bypass -File .\instalar.ps1
```

Ele instala o que faltar e pula o que já existe. Se no meio ele pedir para fechar e abrir o PowerShell de novo (o
Windows só enxerga programa novo num terminal novo), feche, abra outro na mesma pasta e rode o mesmo comando: ele
continua de onde parou.

No fim, entre no Claude Code uma vez (`claude`) e faça o login com a sua conta. O Claude Code precisa de assinatura
paga do Claude (Pro ou Max) ou de uma conta de API.

## O que o script instala

| O quê | Para quê | Como, se for fazer à mão |
|---|---|---|
| Python 3.12 | a esteira | `winget install -e --id Python.Python.3.12` |
| Node.js (LTS) | HyperFrames | `winget install -e --id OpenJS.NodeJS.LTS` |
| FFmpeg | corte, zoom, áudio | `winget install -e --id Gyan.FFmpeg` |
| Git (com Git Bash) | os scripts `.sh` do motor de legenda | `winget install -e --id Git.Git` |
| yt-dlp | baixar vídeo de referência (plugin watch) | `winget install -e --id yt-dlp.yt-dlp` |
| numpy e scipy | efeitos sonoros | `python -m pip install numpy scipy` |
| Claude Code | quem opera tudo | `irm https://claude.ai/install.ps1 \| iex` |
| Plugin HyperFrames (HeyGen) | legenda, cards, recorte, Studio e as skills `/hyperframes:*` | `claude plugin marketplace add heygen-com/hyperframes` e `claude plugin install hyperframes@hyperframes` |
| Plugin watch | o Claude assistir vídeo de link ou arquivo (estudar referência) | `claude plugin marketplace add bradautomates/claude-video` e `claude plugin install watch@claude-video` |
| Modelo Parakeet (640 MB) | transcrição local | `npx -y hyperframes@0.8.143 models install parakeet` |

## Conferir

Com tudo instalado, no PowerShell dentro da pasta:

```
python --version
node --version
ffmpeg -version
python -c "import numpy, scipy; print('ok')"
python esteira/esteira.py --help
```

O primeiro vídeo demora mais: na primeira legenda o HyperFrames baixa o navegador que usa para renderizar e instala
três dependências no projeto (uns 55 MB).

## Problemas comuns

- **`python` abre a Microsoft Store**: desligue os "aliases de execução de aplicativo" do Python em Configurações >
  Aplicativos > Configurações avançadas de aplicativos, e abra um terminal novo.
- **`claude` não é reconhecido** logo depois de instalar: feche e abra o terminal.
- **`rail render failed`** na legenda: quase sempre é falta de espaço no C: (ver `docs/PEGADINHAS.md`).
