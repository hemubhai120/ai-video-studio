# HKstories / AI Video Studio - Windows installer for the HP 15s-du3563TU laptop profile.
#
# Written and reviewed in a Linux cloud container; the first run on the laptop is its test.
# Installs only free software and never asks for API keys.
#
#   powershell -ExecutionPolicy Bypass -File setup_windows.ps1 -DataRoot "D:\HKstories-data-test"
#   powershell -ExecutionPolicy Bypass -File setup_windows.ps1 -Check        report only, changes nothing
#   ... -Models "base small"         Whisper models to pre-download ("" = none)
#   ... -HardwareProfile <name>      profile from config\profiles (default hp-15s-du3563tu)
#
# What it NEVER touches: .env, *.key, credentials*.json, an existing studio.local.json,
# an existing .venv (reused), your projects or media. Test media is only created if missing.
# What it does change: installs missing tools with winget (asks Windows for permission),
# creates .venv, reinstalls node_modules (npm ci), downloads Chrome for HyperFrames,
# Whisper models (into %USERPROFILE%\.cache\whisper) and Natural Earth map data (into the data root).
param(
  [switch]$Check,
  [string]$DataRoot = "$env:USERPROFILE\HKstories-data",
  [string]$Models = "base small",
  [string]$HardwareProfile = "hp-15s-du3563tu"
)
$ErrorActionPreference = "Continue"
Set-Location -Path $PSScriptRoot

function Say($m) { Write-Host "`n==> $m" -ForegroundColor Cyan }
function Ok($m) { Write-Host "  [ok] $m" -ForegroundColor Green }
function Warn($m) { Write-Host "  [!] $m" -ForegroundColor Yellow }
function Has($cmd) { return [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }
function FirstLine($cmd, $arg) {
  try { return ((& $cmd $arg 2>&1 | Select-Object -First 1) | Out-String).Trim() } catch { return "" }
}
function Refresh-Path {
  $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
  foreach ($d in "C:\Program Files\eSpeak NG", "C:\Program Files\Git\bin") {
    if ((Test-Path $d) -and ($env:Path -notlike "*$d*")) { $env:Path += ";$d" }
  }
}
$Py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
Refresh-Path

function Report {
  Say "Machine"
  $cpu = (Get-CimInstance Win32_Processor | Select-Object -First 1).Name
  $ram = [Math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB, 1)
  Ok "$cpu, $ram GB RAM, $([Environment]::OSVersion.VersionString)"
  Say "Installed tools"
  foreach ($t in @(@("ffmpeg", "-version"), @("ffprobe", "-version"), @("git", "--version"), @("node", "--version"), @("espeak-ng", "--version"))) {
    if (Has $t[0]) { Ok "$($t[0]): $(FirstLine $t[0] $t[1])" } else { Warn "$($t[0]): missing" }
  }
  if (Test-Path "C:\Program Files\Git\bin\bash.exe") { Ok "Git Bash (for the Phase 1 self-test)" } else { Warn "Git Bash missing (Phase 1 self-test needs it)" }
  if (Has "ffmpeg") {
    $cfg = (& ffmpeg -hide_banner -buildconf 2>&1) -join " "
    foreach ($lib in "libass", "libharfbuzz", "libfreetype", "libx264") {
      if ($cfg -match "enable-$lib") { Ok "ffmpeg built with $lib" } else { Warn "ffmpeg lacks $lib (Telugu subtitles / H.264 need it)" }
    }
  }
  if (Test-Path $Py) {
    Ok "python venv: $(FirstLine $Py '--version')"
    & $Py -c "from PIL import features; import sys; sys.exit(0 if features.check('raqm') else 1)" 2>$null
    if ($LASTEXITCODE -eq 0) { Ok "Pillow raqm (Telugu shaping in thumbnails)" }
    else { Warn "Pillow raqm NOT available: Telugu thumbnails will shape incorrectly (Pillow on Windows needs fribidi; see docs\LAPTOP_WINDOWS.md)" }
    & $Py -c "import whisper, psutil, jsonschema, cv2, soundfile, transformers, pytest" 2>$null
    if ($LASTEXITCODE -eq 0) { Ok "Python packages (Phase 1 + studio)" } else { Warn "some Python packages missing (requirements*.txt)" }
    & $Py -m studio profile 2>$null | Select-Object -First 2
  } else { Warn "no .venv yet" }
  if (Test-Path "node_modules\hyperframes\bin\hyperframes.mjs") { Ok "hyperframes $(node node_modules\hyperframes\bin\hyperframes.mjs --version)" }
  else { Warn "hyperframes not installed (npm ci)" }
  if (Test-Path "studio.local.json") { Ok "studio.local.json: $((Get-Content studio.local.json -Raw).Trim() -replace '\s+', ' ')" }
  else { Warn "no studio.local.json (no data root / hardware profile selected)" }
}

if ($Check) { Report; exit 0 }

Say "System tools (winget)"
if (-not (Has "winget")) { Warn "winget not found: install 'App Installer' from the Microsoft Store, then re-run"; exit 1 }
$pkgs = @(
  @{ id = "Python.Python.3.12"; test = { Has "py" } },
  @{ id = "OpenJS.NodeJS.LTS"; test = { Has "node" } },
  @{ id = "Git.Git"; test = { (Has "git") -and (Test-Path "C:\Program Files\Git\bin\bash.exe") } },
  @{ id = "Gyan.FFmpeg"; test = { Has "ffmpeg" } },
  @{ id = "eSpeak-NG.eSpeak-NG"; test = { (Has "espeak-ng") -or (Test-Path "C:\Program Files\eSpeak NG\espeak-ng.exe") } }
)
foreach ($p in $pkgs) {
  if (& $p.test) { Ok "$($p.id) present" }
  else {
    winget install --id $p.id -e --silent --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -eq 0) { Ok "installed $($p.id)" } else { Warn "could not install $($p.id): install it manually" }
    Refresh-Path
  }
}

Say "Node.js version (HyperFrames needs >= 22.19)"
node -e "const [a,b]=process.versions.node.split('.').map(Number);process.exit(a>22||(a===22&&b>=19)?0:1)"
if ($LASTEXITCODE -eq 0) { Ok "node $(node --version)" } else { Warn "Node.js >= 22.19 required (winget upgrade OpenJS.NodeJS.LTS)" }

Say "Python virtual environment (.venv)"
if (Test-Path $Py) { Ok ".venv exists: reused" }
else {
  py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"
  if ($LASTEXITCODE -ne 0) { Warn "Python >= 3.10 needed (py -3 is older); installing 3.12"; winget install --id Python.Python.3.12 -e --silent; Refresh-Path }
  py -3 -m venv .venv
}
& $Py -m pip install -q --upgrade pip
& $Py -c "import torch" 2>$null
if ($LASTEXITCODE -ne 0) {
  & $Py -m pip install -q torch --index-url https://download.pytorch.org/whl/cpu
  if ($LASTEXITCODE -eq 0) { Ok "torch (CPU-only wheel)" } else { Warn "torch install failed" }
}
& $Py -m pip install -q -r requirements.txt -r requirements-studio.txt pytest
if ($LASTEXITCODE -eq 0) { Ok "pip requirements installed" } else { Warn "pip install had errors" }

Say "Node packages"
npm ci --no-audit --no-fund
if ($LASTEXITCODE -eq 0) { Ok "npm packages installed" } else { Warn "npm ci failed" }
node node_modules\hyperframes\bin\hyperframes.mjs browser ensure
if ($LASTEXITCODE -eq 0) { Ok "Chrome for HyperFrames ready" } else { Warn "HyperFrames could not find/download Chrome" }

Say "Studio configuration (studio.local.json, gitignored)"
if (Test-Path "studio.local.json") { Ok "studio.local.json exists: left unchanged" }
else {
  New-Item -ItemType Directory -Force -Path $DataRoot | Out-Null
  $json = @{ data_root = $DataRoot; profile = $HardwareProfile } | ConvertTo-Json
  # UTF-8 WITHOUT BOM (Windows PowerShell 5.1's -Encoding UTF8 adds a BOM)
  [System.IO.File]::WriteAllText((Join-Path $PSScriptRoot "studio.local.json"), $json, (New-Object System.Text.UTF8Encoding $false))
  Ok "data root $DataRoot, profile $HardwareProfile"
}

if ($Models) {
  Say "Whisper models: $Models (one-time download)"
  foreach ($m in $Models.Split(" ", [StringSplitOptions]::RemoveEmptyEntries)) {
    & $Py -c "import whisper; whisper.load_model('$m', device='cpu')" 2>$null
    if ($LASTEXITCODE -eq 0) { Ok "whisper $m" } else { Warn "whisper $m download failed" }
  }
}

Say "Test media (only files that are missing)"
& $Py scripts\make_test_assets.py
if ($LASTEXITCODE -eq 0) { Ok "assets\ test media ready" }

Say "Map data (Natural Earth, public domain, about 27 MB)"
& $Py -m studio geo fetch

Report
Say "Next: .venv\Scripts\python -m studio validate     (about 10-20 minutes; writes one report to send back)"
