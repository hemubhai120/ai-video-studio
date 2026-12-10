#!/usr/bin/env bash
# AI Video Studio — idempotent installer for Debian/Ubuntu (incl. Claude Code cloud).
#
#   ./setup.sh                  install everything + download Whisper models base, small
#   ./setup.sh --models "tiny"  choose Whisper models to pre-download ("" = none)
#   ./setup.sh --check          only report what is installed
#
# Installs: ffmpeg/ffprobe, git, Noto Telugu/Devanagari fonts, libraqm, espeak-ng
# (offline test voice), Python deps (openai-whisper, yt-dlp, Pillow, numpy),
# Node deps (hyperframes, gsap). Never uses paid APIs; needs no API keys.
set -uo pipefail
cd "$(dirname "$0")"

MODELS="base small"
CHECK_ONLY=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --models) MODELS="$2"; shift 2 ;;
    --check) CHECK_ONLY=1; shift ;;
    -h|--help) sed -n '2,12p' "$0"; exit 0 ;;
    *) echo "unknown option $1"; exit 2 ;;
  esac
done

say() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
ok() { printf '  \033[32m✓\033[0m %s\n' "$*"; }
warn() { printf '  \033[33m!\033[0m %s\n' "$*"; }

SUDO=""
[[ $EUID -ne 0 ]] && command -v sudo >/dev/null && SUDO="sudo"

check() {
  say "Installed tools"
  for t in ffmpeg ffprobe git python3 pip3 node npm yt-dlp whisper espeak-ng; do
    if command -v "$t" >/dev/null; then ok "$t: $("$t" --version 2>&1 | head -1 | cut -c1-70)"; else warn "$t: missing"; fi
  done
  fc-list :lang=te family 2>/dev/null | grep -q "Noto Sans Telugu" && ok "Telugu font: Noto Sans Telugu" || warn "Telugu font missing"
  python3 -c "from PIL import features; assert features.check('raqm')" 2>/dev/null && ok "Pillow raqm (complex text shaping)" || warn "Pillow raqm missing"
  [[ -x node_modules/.bin/hyperframes ]] && ok "hyperframes $(node_modules/.bin/hyperframes --version 2>/dev/null)" || warn "hyperframes not installed (npm install)"
  ls ~/.cache/whisper/*.pt >/dev/null 2>&1 && ok "whisper models: $(ls ~/.cache/whisper | tr '\n' ' ')" || warn "no whisper models cached"
}

if [[ $CHECK_ONLY -eq 1 ]]; then check; exit 0; fi

say "System packages (apt)"
PKGS=(ffmpeg git unzip fonts-noto-core libraqm0 espeak-ng)
MISSING=()
for p in "${PKGS[@]}"; do dpkg -s "$p" >/dev/null 2>&1 || MISSING+=("$p"); done
if [[ ${#MISSING[@]} -gt 0 ]]; then
  if command -v apt-get >/dev/null; then
    $SUDO apt-get update -qq || warn "apt-get update had errors (continuing)"
    $SUDO apt-get install -y -qq "${MISSING[@]}" || warn "could not install: ${MISSING[*]}"
  else
    warn "no apt-get: install manually: ${MISSING[*]}"
  fi
fi
ok "apt packages checked"

say "Node.js (need >= 22.19 for HyperFrames)"
if command -v node >/dev/null && node -e 'const [a,b]=process.versions.node.split(".").map(Number);process.exit(a>22||(a===22&&b>=19)?0:1)'; then
  ok "node $(node --version)"
else
  warn "Node.js >= 22.19 required: see https://nodejs.org/en/download (e.g. nvm install 22)"
fi

say "Python packages"
if ! python3 -c "import torch" 2>/dev/null; then
  pip3 install -q torch --index-url https://download.pytorch.org/whl/cpu 2>/dev/null \
    && ok "torch (CPU wheel)" \
    || { warn "CPU wheel index unreachable; using default PyPI torch (larger download)"; pip3 install -q torch; }
fi
pip3 install -q -r requirements.txt -r requirements-studio.txt && ok "pip requirements installed (Phase 1 + studio)"

say "Node packages (hyperframes, gsap)"
if [[ -f package-lock.json ]]; then npm ci --no-audit --no-fund --silent; else npm install --no-audit --no-fund --silent; fi
ok "npm packages installed"

if [[ -n "$MODELS" ]]; then
  say "Whisper models: $MODELS (one-time download from openaipublic.azureedge.net)"
  for m in $MODELS; do
    python3 -c "import whisper,sys; whisper.load_model('$m', device='cpu')" >/dev/null 2>&1 \
      && ok "whisper $m" || warn "whisper $m download failed (network policy may block openaipublic.azureedge.net)"
  done
fi

say "Test assets"
python3 scripts/make_test_assets.py && ok "assets/ test media generated"

say "HyperFrames doctor"
node_modules/.bin/hyperframes doctor 2>&1 | tail -4

check
say "Done. Run: bash scripts/test_studio.sh"
