param([switch]$NoML)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

function Find-Python {
    foreach ($version in "3.11", "3.13") {
        & py "-$version" --version *> $null
        if ($LASTEXITCODE -eq 0) { return $version }
    }
    throw "Python 3.11 or 3.13 is required but neither was found. Install one from https://www.python.org/downloads/ and retry."
}

if (-not (Test-Path .\.venv\Scripts\python.exe)) {
    $version = Find-Python
    Write-Host "Creating .venv with Python $version"
    & py "-$version" -m venv .venv
}

$python = ".\.venv\Scripts\python.exe"
& $python -m pip install --upgrade pip
& $python -m pip install -r requirements.txt
if (-not $NoML) {
    & $python -m pip install -r requirements-ml.txt
}

git config core.hooksPath .githooks

Write-Host ""
Write-Host "Setup done. For the AI stylist, install Ollama and pull the model:"
Write-Host "  winget install Ollama.Ollama"
Write-Host "  ollama pull qwen2.5:7b"
Write-Host "Then start the app with: .\scripts\run.ps1"
