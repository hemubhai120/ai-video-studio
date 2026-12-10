# HKstories / AI Video Studio - Windows installer (HP 15s-du3563TU laptop profile).
#
#   powershell -ExecutionPolicy Bypass -File setup_windows.ps1 -Check
#       report only; changes nothing
#   powershell -ExecutionPolicy Bypass -File setup_windows.ps1 -DataRoot "C:\Users\<you>\HKstories-data-test"
#       install / repair; safe to re-run; STOPS at the first failed required step
#
# Options: -Models "base small" (Whisper models, "" = none)   -HardwareProfile hp-15s-du3563tu
#
# Fail-fast: every required step is verified after it runs (exit codes AND a real check, e.g.
# the node version, a 1-second HyperFrames render, a Telugu shaping render). The first failure
# prints [FAIL] with the reason and the script exits with code 1. [ok] is printed only after
# the verification succeeded.
#
# Never touched: .env, *.key, credentials*.json, your projects and media. An existing
# studio.local.json is only changed if its data_root is invalid (or you pass -DataRoot), and a
# timestamped backup copy is made first; its other settings are kept. An existing .venv is reused.
# Changed: missing tools installed with winget; .venv packages; node_modules (npm ci);
# Chrome for HyperFrames; FriBiDi DLL inside .venv; Whisper models in %USERPROFILE%\.cache\whisper;
# generated test media (only missing files); map data and test files in the data root.
#
# This file must stay ASCII-only: Windows PowerShell 5.1 reads BOM-less scripts as ANSI.
param(
  [switch]$Check,
  [string]$DataRoot = (Join-Path $env:USERPROFILE "HKstories-data-test"),
  [string]$Models = "base small",
  [string]$HardwareProfile = "hp-15s-du3563tu"
)
# Native tools (ffmpeg, npm, pip) write progress to stderr, so errors are checked explicitly
# ($LASTEXITCODE + verification) instead of through $ErrorActionPreference.
$ErrorActionPreference = "Continue"
Set-Location -LiteralPath $PSScriptRoot
$Repo = $PSScriptRoot
$Py = Join-Path $Repo ".venv\Scripts\python.exe"
$HfCli = Join-Path $Repo "node_modules\hyperframes\bin\hyperframes.mjs"
$NodeMin = [version]"22.19.0"
$CfgPath = Join-Path $Repo "studio.local.json"

function Step($m) { Write-Host "`n==> $m" -ForegroundColor Cyan }
function Ok($m) { Write-Host "  [ok]   $m" -ForegroundColor Green }
function Info($m) { Write-Host "  [info] $m" }
function Warn($m) { Write-Host "  [warn] $m" -ForegroundColor Yellow }
function Fail($m) {
  Write-Host "  [FAIL] $m" -ForegroundColor Red
  Write-Host "`nSetup STOPPED at this step; nothing after it was run. Fix the problem above, then run the same command again (re-running is safe)." -ForegroundColor Red
  exit 1
}
function Has($c) { return [bool](Get-Command $c -ErrorAction SilentlyContinue) }
function Refresh-Path {
  $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
  foreach ($d in @("C:\Program Files\eSpeak NG", "C:\Program Files\Git\bin")) {
    if ((Test-Path -LiteralPath $d) -and ($env:Path -notlike "*$d*")) { $env:Path += ";$d" }
  }
}
function Native([string]$what, [scriptblock]$sb) {
  & $sb
  if ($LASTEXITCODE -ne 0) { Fail "$what failed (exit code $LASTEXITCODE)" }
}
function Node-Version {
  if (-not (Has "node")) { return $null }
  $v = ((& node --version 2>$null) | Out-String).Trim().TrimStart("v")
  try { return [version]$v } catch { return $null }
}
function Drive-Exists([string]$path) {
  try { $q = Split-Path -Path $path -Qualifier -ErrorAction Stop } catch { return $false }
  return (Test-Path -LiteralPath "$q\")
}
function Write-Utf8NoBom([string]$path, [string]$text) {
  [System.IO.File]::WriteAllText($path, $text, (New-Object System.Text.UTF8Encoding $false))
}
function Ensure-Tool([string]$id, [string]$name, [scriptblock]$test) {
  if (& $test) { Ok "$name present"; return }
  Info "installing $name with winget ($id)"
  winget install --id $id -e --silent --accept-package-agreements --accept-source-agreements
  $code = $LASTEXITCODE
  Refresh-Path
  if (& $test) { Ok "$name installed" }
  else { Fail "$name is still not available after 'winget install --id $id' (exit code $code). Install it manually, open a NEW PowerShell window and re-run." }
}
function Ffmpeg-Libs {
  $cfg = ((& ffmpeg -hide_banner -buildconf 2>&1) | Out-String)
  $missing = @()
  foreach ($lib in "libass", "libharfbuzz", "libfreetype", "libx264") { if ($cfg -notmatch "enable-$lib") { $missing += $lib } }
  return $missing
}
function Local-Config {
  if (-not (Test-Path -LiteralPath $CfgPath)) { return $null }
  try { return (Get-Content -LiteralPath $CfgPath -Raw -Encoding UTF8 | ConvertFrom-Json -ErrorAction Stop) } catch { return "INVALID" }
}

Refresh-Path

# ------------------------------------------------------------------ -Check (report only)
if ($Check) {
  Step "Report only (nothing is changed)"
  $cpu = (Get-CimInstance Win32_Processor | Select-Object -First 1).Name
  $ram = [Math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB, 1)
  Info "$cpu, $ram GB RAM"
  $nv = Node-Version
  if ($nv -and $nv -ge $NodeMin) { Ok "node v$nv" } else { Warn "node: $(if ($nv) { "v$nv is older than $NodeMin" } else { 'missing' })" }
  foreach ($t in "ffmpeg", "git", "py", "espeak-ng") { if (Has $t) { Ok "$t found" } else { Warn "$t missing" } }
  if (Test-Path "C:\Program Files\Git\bin\bash.exe") { Ok "Git Bash found" } else { Warn "Git Bash missing" }
  if (Has "ffmpeg") { $m = Ffmpeg-Libs; if ($m.Count -eq 0) { Ok "ffmpeg has libass, libharfbuzz, libfreetype, libx264" } else { Warn "ffmpeg lacks: $($m -join ', ')" } }
  $cfg = Local-Config
  if ($null -eq $cfg) { Warn "no studio.local.json" }
  elseif ($cfg -is [string]) { Warn "studio.local.json is not valid JSON" }
  elseif ($cfg.data_root -and (Drive-Exists $cfg.data_root) -and (Test-Path -LiteralPath $cfg.data_root -PathType Container)) { Ok "studio.local.json data_root = $($cfg.data_root)" }
  else { Warn "studio.local.json data_root '$($cfg.data_root)' does not exist (re-run setup with -DataRoot to correct it)" }
  if (Test-Path -LiteralPath $Py) {
    & $Py -m studio windeps telugu-test *> $null
    if ($LASTEXITCODE -eq 0) { Ok "Pillow Telugu shaping (raqm + FriBiDi)" } else { Warn "Pillow Telugu shaping NOT working (FriBiDi missing)" }
  } else { Warn "no .venv yet" }
  if (Test-Path -LiteralPath $HfCli) {
    $bp = ((& node $HfCli browser path 2>$null) | Select-Object -Last 1)
    if ($LASTEXITCODE -eq 0 -and $bp) { Ok "Chrome for HyperFrames: $bp" } else { Warn "Chrome for HyperFrames not found" }
  } else { Warn "node_modules not installed" }
  exit 0
}

# ------------------------------------------------------------------ install / repair
Step "1. Data root (projects, media, renders, test outputs)"
if (-not (Drive-Exists $DataRoot)) {
  Fail "The drive of '$DataRoot' does not exist on this computer. Use a folder on C:, for example: -DataRoot `"$env:USERPROFILE\HKstories-data-test`""
}
try { New-Item -ItemType Directory -Force -Path $DataRoot -ErrorAction Stop | Out-Null }
catch { Fail "Cannot create '$DataRoot': $($_.Exception.Message)" }
if (-not (Test-Path -LiteralPath $DataRoot -PathType Container)) { Fail "'$DataRoot' was not created" }
$probe = Join-Path $DataRoot ".hkstories-write-test"
try { Write-Utf8NoBom $probe "ok"; Remove-Item -LiteralPath $probe -ErrorAction Stop }
catch { Fail "'$DataRoot' exists but is not writable: $($_.Exception.Message)" }
Ok "data root ready and writable: $DataRoot"

Step "2. studio.local.json (machine settings, gitignored)"
$cfg = Local-Config
if ($cfg -is [string]) { Fail "studio.local.json is not valid JSON. Fix it or rename it (for example to studio.local.json.old), then re-run. It was not changed." }
if ($null -eq $cfg) {
  Write-Utf8NoBom $CfgPath ((@{ data_root = $DataRoot; profile = $HardwareProfile } | ConvertTo-Json) + "`n")
  Ok "created: data_root = $DataRoot, profile = $HardwareProfile"
} else {
  $cur = [string]$cfg.data_root
  $curValid = $cur -and (Drive-Exists $cur) -and (Test-Path -LiteralPath $cur -PathType Container)
  $explicit = $PSBoundParameters.ContainsKey("DataRoot")
  $changeRoot = (-not $curValid) -or ($explicit -and ($cur -ne $DataRoot))
  $addProfile = -not $cfg.profile
  if ($changeRoot -or $addProfile) {
    $bak = "$CfgPath.bak-$(Get-Date -Format yyyyMMdd-HHmmss)"
    try { Copy-Item -LiteralPath $CfgPath -Destination $bak -ErrorAction Stop } catch { Fail "Could not back up studio.local.json: $($_.Exception.Message)" }
    if ($changeRoot) { $cfg | Add-Member -NotePropertyName data_root -NotePropertyValue $DataRoot -Force }
    if ($addProfile) { $cfg | Add-Member -NotePropertyName profile -NotePropertyValue $HardwareProfile -Force }
    Write-Utf8NoBom $CfgPath (($cfg | ConvertTo-Json -Depth 10) + "`n")
    if ($changeRoot) { Ok "data_root corrected: '$cur' -> '$DataRoot' (other settings kept; backup: $bak)" }
    if ($addProfile) { Ok "profile set to $HardwareProfile (backup: $bak)" }
  } else { Ok "unchanged: data_root = $cur, profile = $($cfg.profile)" }
}

Step "3. System tools (winget)"
if (-not (Has "winget")) { Fail "winget not found: install 'App Installer' from the Microsoft Store, then re-run" }
Ensure-Tool "Git.Git" "Git + Git Bash" { (Has "git") -and (Test-Path "C:\Program Files\Git\bin\bash.exe") }
Ensure-Tool "Gyan.FFmpeg" "FFmpeg" { (Has "ffmpeg") -and (Has "ffprobe") }
$missing = Ffmpeg-Libs
if ($missing.Count -gt 0) { Fail "This FFmpeg build lacks $($missing -join ', ') (needed for Telugu subtitles / H.264). Run: winget install --id Gyan.FFmpeg -e --force  then re-run." }
Ok "FFmpeg has libass, libharfbuzz, libfreetype, libx264 ($((Get-Command ffmpeg).Source))"
Ensure-Tool "eSpeak-NG.eSpeak-NG" "eSpeak NG (test voice only)" { Has "espeak-ng" }

Step "4. Node.js >= $NodeMin (HyperFrames)"
$nv = Node-Version
if ($nv -and $nv -ge $NodeMin) { Ok "node v$nv ($((Get-Command node).Source))" }
else {
  if ($nv) { Info "node v$nv at $((Get-Command node).Source) is older than ${NodeMin}; upgrading" }
  if (Has "nvm") { Fail "Node.js is managed by nvm-windows on this computer. Run:  nvm install 22.21.0   then   nvm use 22.21.0   open a NEW PowerShell window and re-run this script." }
  if ($nv) { winget upgrade --id OpenJS.NodeJS.LTS -e --silent --accept-package-agreements --accept-source-agreements }
  Refresh-Path
  $nv = Node-Version
  if (-not $nv -or $nv -lt $NodeMin) {
    winget install --id OpenJS.NodeJS.LTS -e --silent --force --accept-package-agreements --accept-source-agreements
    Refresh-Path
    $nv = Node-Version
  }
  if (-not $nv -or $nv -lt $NodeMin) {
    Fail "Node.js is still $(if ($nv) { "v$nv" } else { 'missing' }) ($((Get-Command node -ErrorAction SilentlyContinue).Source)). Install the current LTS 'Windows Installer (.msi)' from https://nodejs.org, close ALL PowerShell windows, open a new one and re-run."
  }
  Ok "node v$nv ($((Get-Command node).Source))"
}

Step "5. Python virtual environment (.venv)"
if (-not (Has "py")) { Ensure-Tool "Python.Python.3.12" "Python launcher (py)" { Has "py" } }
& py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"
if ($LASTEXITCODE -ne 0) { Ensure-Tool "Python.Python.3.12" "Python 3.12" { & py -3.12 -c "pass" 2>$null; $LASTEXITCODE -eq 0 } }
if (Test-Path -LiteralPath $Py) {
  & $Py -c "import sys; assert sys.prefix != sys.base_prefix"
  if ($LASTEXITCODE -ne 0) { Fail ".venv exists but does not work. Rename it (Rename-Item .venv .venv.old) and re-run; nothing was deleted." }
  Ok ".venv exists and works: reused"
} else {
  Native "creating .venv" { py -3 -m venv .venv }
  Ok ".venv created"
}
Native "pip upgrade" { & $Py -m pip install -q --upgrade pip }
& $Py -c "import torch" 2>$null
if ($LASTEXITCODE -ne 0) { Native "torch (CPU) install" { & $Py -m pip install -q torch --index-url https://download.pytorch.org/whl/cpu } }
Native "pip install requirements" { & $Py -m pip install -q -r requirements.txt -r requirements-studio.txt }
Native "Python package import check" { & $Py -c "import torch, whisper, PIL, psutil, jsonschema, cv2, soundfile, transformers, pytest, zstandard" }
Ok "Python packages installed and importable"
$where = ((& $Py -m studio where 2>&1) | Out-String).Trim()
if ($LASTEXITCODE -ne 0) { Fail "studio cannot use the data root: $where" }
Ok "studio data root: $where"

Step "6. Node packages"
Native "npm ci" { npm ci --no-audit --no-fund }
if (-not (Test-Path -LiteralPath $HfCli)) { Fail "HyperFrames is not in node_modules after npm ci" }
Ok "hyperframes $((& node $HfCli --version 2>$null | Out-String).Trim())"

Step "7. Chrome for HyperFrames (download about 100 MB from Google's Chrome for Testing site)"
& node $HfCli browser ensure
$ensure = $LASTEXITCODE
if ($ensure -ne 0) {
  Warn "'hyperframes browser ensure' failed (exit code $ensure); retrying once with --force"
  & node $HfCli browser ensure --force
  $ensure = $LASTEXITCODE
}
$checkDir = Join-Path $DataRoot "setup-check"
New-Item -ItemType Directory -Force -Path $checkDir -ErrorAction SilentlyContinue | Out-Null
$card = Join-Path $checkDir "chrome_test_card.mp4"
Remove-Item -LiteralPath $card -ErrorAction SilentlyContinue
& node scripts\hf_render.mjs title-card --duration 1 --set "title=Chrome test" -o $card
$renderCode = $LASTEXITCODE
$dur = 0
if (Test-Path -LiteralPath $card) { try { $dur = [double](((& ffprobe -v error -show_entries format=duration -of csv=p=0 $card) | Out-String).Trim()) } catch { $dur = 0 } }
if ($renderCode -ne 0 -or $dur -lt 0.9) {
  Fail "HyperFrames could not render with Chrome (ensure exit $ensure, render exit $renderCode). Check the internet connection and that antivirus/firewall allows node.exe to download from storage.googleapis.com, then re-run. Alternative: winget install --id Google.Chrome -e  then re-run (HyperFrames then uses the installed Chrome, slower screenshot mode)."
}
$bp = ((& node $HfCli browser path 2>$null) | Select-Object -Last 1)
if ($ensure -eq 0) { Ok "Chrome ready ($bp); 1-second test render OK: $card" }
else { Warn "chrome-headless-shell could not be installed; rendering works with the system Chrome ($bp) in slower screenshot mode" }

Step "8. Telugu text shaping for thumbnails (Pillow + FriBiDi)"
Native "FriBiDi install" { & $Py -m studio windeps install-fribidi }
$png = Join-Path $checkDir "telugu_shaping_test.png"
& $Py -m studio windeps telugu-test --out $png
if ($LASTEXITCODE -ne 0) { Fail "Telugu shaping test failed (see the JSON above). Telugu thumbnails would render broken conjuncts." }
Ok "Telugu shaping verified by a real render. Look at $png : the TOP line must show joined conjuncts."

Step "9. Whisper models: $Models"
foreach ($m in $Models.Split(" ", [StringSplitOptions]::RemoveEmptyEntries)) {
  Native "Whisper model '$m' download" { & $Py -c "import whisper; whisper.load_model('$m', device='cpu')" }
  Ok "whisper $m"
}

Step "10. Test media (only files that are missing)"
Native "make_test_assets.py" { & $Py scripts\make_test_assets.py }
foreach ($f in "assets\images\test_01.png", "assets\audio\test_narration.wav", "assets\audio\sample_narration.wav", "assets\music\test_music.wav", "assets\sfx\test_whoosh.wav") {
  if (-not (Test-Path -LiteralPath (Join-Path $Repo $f))) { Fail "test media missing after generation: $f (is espeak-ng working? run: espeak-ng --version)" }
}
Ok "test media present"

Step "11. Map data (Natural Earth, public domain, about 27 MB)"
Native "Natural Earth download" { & $Py -m studio geo fetch }
Native "Natural Earth checksum verify" { & $Py -m studio geo verify }
Ok "map data verified"

Write-Host "`nALL REQUIRED SETUP STEPS PASSED." -ForegroundColor Green
Write-Host "Next (about 10-20 minutes, one report to send back):  .venv\Scripts\python -m studio validate"
