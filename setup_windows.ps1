# HKstories / AI Video Studio — Windows installer for the HP 15s-du3563TU laptop profile.
#
# UNTESTED ON WINDOWS: written in the Linux cloud container; the first run on the laptop
# is its test. It only installs free software and never asks for API keys.
#
#   powershell -ExecutionPolicy Bypass -File setup_windows.ps1                 install + configure
#   powershell -ExecutionPolicy Bypass -File setup_windows.ps1 -Check          report only
#   ... -DataRoot "D:\HKstories-data"   where projects, media, models and renders live (default %USERPROFILE%\HKstories-data)
#   ... -Models "base small"            Whisper models to pre-download ("" = none)
#
# Installs (winget): Python 3.12, Node.js LTS (>= 22.19), Git, FFmpeg (Gyan build), eSpeak NG (test voice only).
# Then: a Python virtual environment in .venv, CPU-only PyTorch, requirements*.txt, npm packages,
# the Chrome used by HyperFrames, test media, and studio.local.json selecting the laptop profile.
param(
  [switch]$Check,
  [string]$DataRoot = "$env:USERPROFILE\HKstories-data",
  [string]$Models = "base small",
  [string]$Profile = "hp-15s-du3563tu"
)
$ErrorActionPreference = "Continue"
Set-Location -Path $PSScriptRoot

function Say($m) { Write-Host "`n==> $m" -ForegroundColor Cyan }
function Ok($m) { Write-Host "  [ok] $m" -ForegroundColor Green }
function Warn($m) { Write-Host "  [!] $m" -ForegroundColor Yellow }
function Has($cmd) { return [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }
$Py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"

function Report {
  Say "Installed tools"
  foreach ($t in "ffmpeg", "ffprobe", "git", "node", "npm", "espeak-ng") {
    if (Has $t) { Ok "$t : $((& $t --version 2>&1 | Select-Object -First 1).ToString().Substring(0, [Math]::Min(70, (& $t --version 2>&1 | Select-Object -First 1).ToString().Length)))" }
    else { Warn "$t : missing" }
  }
  if (Test-Path $Py) {
    Ok "python venv: $(& $Py --version)"
    & $Py -c "from PIL import features; import sys; sys.exit(0 if features.check('raqm') else 1)" 2>$null
    if ($LASTEXITCODE -eq 0) { Ok "Pillow raqm (Telugu shaping in thumbnails)" }
    else { Warn "Pillow raqm NOT available: Telugu thumbnails will shape incorrectly (Pillow on Windows needs fribidi.dll; see docs/LAPTOP_WINDOWS.md)" }
    & $Py -c "import whisper" 2>$null; if ($LASTEXITCODE -eq 0) { Ok "openai-whisper" } else { Warn "openai-whisper missing" }
    & $Py -c "import psutil, jsonschema, cv2, soundfile, transformers" 2>$null
    if ($LASTEXITCODE -eq 0) { Ok "studio (Mode 2) packages" } else { Warn "studio packages missing (requirements-studio.txt)" }
    & $Py -m studio profile 2>$null | Select-Object -First 2
  } else { Warn "no .venv yet" }
  if (Test-Path "node_modules\hyperframes\bin\hyperframes.mjs") { Ok "hyperframes $(node node_modules\hyperframes\bin\hyperframes.mjs --version)" }
  else { Warn "hyperframes not installed (npm ci)" }
  if (Has ffmpeg) {
    $cfg = (& ffmpeg -hide_banner -buildconf 2>&1) -join " "
    foreach ($lib in "libass", "libharfbuzz", "libfreetype", "libx264") {
      if ($cfg -match "enable-$lib") { Ok "ffmpeg built with $lib" } else { Warn "ffmpeg lacks $lib (Telugu subtitle burn-in / H.264 need it)" }
    }
  }
}

if ($Check) { Report; exit 0 }

Say "System tools (winget)"
if (-not (Has "winget")) { Warn "winget not found: install 'App Installer' from the Microsoft Store, then re-run"; exit 1 }
$pkgs = @(
  @{ id = "Python.Python.3.12"; cmd = "py" },
  @{ id = "OpenJS.NodeJS.LTS"; cmd = "node" },
  @{ id = "Git.Git"; cmd = "git" },
  @{ id = "Gyan.FFmpeg"; cmd = "ffmpeg" },
  @{ id = "eSpeak-NG.eSpeak-NG"; cmd = "espeak-ng" }
)
foreach ($p in $pkgs) {
  if (Has $p.cmd) { Ok "$($p.cmd) present" }
  else {
    winget install --id $p.id -e --silent --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -eq 0) { Ok "installed $($p.id)" } else { Warn "could not install $($p.id) — install it manually" }
  }
}
# winget does not refresh PATH in this session
$env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
foreach ($d in "C:\Program Files\eSpeak NG") { if (Test-Path $d) { $env:Path += ";$d" } }

Say "Node.js version (HyperFrames needs >= 22.19)"
node -e "const [a,b]=process.versions.node.split('.').map(Number);process.exit(a>22||(a===22&&b>=19)?0:1)"
if ($LASTEXITCODE -eq 0) { Ok "node $(node --version)" } else { Warn "Node.js >= 22.19 required" }

Say "Python virtual environment (.venv)"
if (-not (Test-Path $Py)) { py -3.12 -m venv .venv }
& $Py -m pip install -q --upgrade pip
& $Py -c "import torch" 2>$null
if ($LASTEXITCODE -ne 0) {
  & $Py -m pip install -q torch --index-url https://download.pytorch.org/whl/cpu
  if ($LASTEXITCODE -eq 0) { Ok "torch (CPU-only wheel)" } else { Warn "torch install failed" }
}
& $Py -m pip install -q -r requirements.txt -r requirements-studio.txt
if ($LASTEXITCODE -eq 0) { Ok "pip requirements installed" } else { Warn "pip install had errors" }

Say "Node packages"
npm ci --no-audit --no-fund
if ($LASTEXITCODE -eq 0) { Ok "npm packages installed" } else { Warn "npm ci failed" }
node node_modules\hyperframes\bin\hyperframes.mjs browser ensure
if ($LASTEXITCODE -eq 0) { Ok "Chrome for HyperFrames ready" } else { Warn "HyperFrames could not find/download Chrome" }

Say "Studio configuration (studio.local.json, never committed)"
if (Test-Path "studio.local.json") { Ok "studio.local.json exists — left unchanged" }
else {
  New-Item -ItemType Directory -Force -Path $DataRoot | Out-Null
  @{ data_root = $DataRoot; profile = $Profile } | ConvertTo-Json | Set-Content -Encoding UTF8 "studio.local.json"
  Ok "data root $DataRoot, profile $Profile"
}

if ($Models) {
  Say "Whisper models: $Models (one-time download)"
  foreach ($m in $Models.Split(" ", [StringSplitOptions]::RemoveEmptyEntries)) {
    & $Py -c "import whisper; whisper.load_model('$m', device='cpu')" 2>$null
    if ($LASTEXITCODE -eq 0) { Ok "whisper $m" } else { Warn "whisper $m download failed" }
  }
}

Say "Test media"
& $Py scripts\make_test_assets.py
if ($LASTEXITCODE -eq 0) { Ok "assets\ test media generated" }

Say "Map data (Natural Earth, public domain, ~27 MB)"
& $Py -m studio geo fetch

Report
Say "Next: benchmark this laptop and send back the report:  .venv\Scripts\python -m studio bench"
