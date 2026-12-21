param([switch]$NoML)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

py -3.11 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not $NoML) {
    & .\.venv\Scripts\python.exe -m pip install -r requirements-ml.txt
}

git config core.hooksPath .githooks

Write-Host ""
Write-Host "Setup done. For the AI stylist, install Ollama and pull the model:"
Write-Host "  winget install Ollama.Ollama"
Write-Host "  ollama pull qwen2.5:7b"
Write-Host "Then start the app with: .\scripts\run.ps1"
