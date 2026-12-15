# Instalador do kit de edicao. Rode dentro da pasta do kit:
#   powershell -ExecutionPolicy Bypass -File .\instalar.ps1
# Pode rodar de novo quantas vezes quiser: o que ja existe e pulado.

$ErrorActionPreference = "Continue"

function Atualizar-Path {
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
}

function Tem($cmd) { return [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }

function Instalar-Winget($id, $cmd) {
    if (Tem $cmd) { Write-Host "[ok] $cmd ja instalado"; return }
    Write-Host "[..] instalando $id"
    winget install -e --id $id --accept-source-agreements --accept-package-agreements
    Atualizar-Path
}

if (-not (Tem "winget")) {
    Write-Host "[x] winget nao encontrado. Instale o 'Instalador de Aplicativo' pela Microsoft Store e rode de novo."
    exit 1
}

Instalar-Winget "Python.Python.3.12" "python"
Instalar-Winget "OpenJS.NodeJS.LTS" "node"
Instalar-Winget "Gyan.FFmpeg" "ffmpeg"
Instalar-Winget "Git.Git" "git"
Instalar-Winget "yt-dlp.yt-dlp" "yt-dlp"

$faltam = @("python", "node", "npx", "ffmpeg", "git") | Where-Object { -not (Tem $_) }
if ($faltam) {
    Write-Host ""
    Write-Host "[!] Ainda nao aparecem neste terminal: $($faltam -join ', ')"
    Write-Host "    Feche este PowerShell, abra outro nesta pasta e rode o instalador de novo."
    exit 0
}

Write-Host "[..] numpy e scipy"
python -m pip install --upgrade --quiet numpy scipy

if (-not (Tem "claude")) {
    Write-Host "[..] instalando o Claude Code"
    Invoke-RestMethod https://claude.ai/install.ps1 | Invoke-Expression
    Atualizar-Path
    $local = Join-Path $env:USERPROFILE ".local\bin"
    if (Test-Path $local) { $env:Path = "$local;$env:Path" }
}

if (Tem "claude") {
    Write-Host "[..] plugins do Claude Code (HyperFrames da HeyGen e watch)"
    claude plugin marketplace add heygen-com/hyperframes
    claude plugin install hyperframes@hyperframes
    claude plugin marketplace add bradautomates/claude-video
    claude plugin install watch@claude-video
} else {
    Write-Host "[!] o comando claude ainda nao aparece. Abra outro PowerShell e rode o instalador de novo para os plugins."
}

Write-Host "[..] modelo de transcricao Parakeet (640 MB, so na primeira vez)"
npx -y hyperframes@0.8.143 models install parakeet

Write-Host ""
Write-Host "Pronto. Agora rode 'claude' nesta pasta, faca o login e peca: edita este video: C:\caminho\do\video.mp4"
