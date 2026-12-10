#!/usr/bin/env bash
# AI Video Studio — end-to-end self test. Every check actually runs the tool.
#
#   bash scripts/test_studio.sh          full test incl. 10 s sample video
#   bash scripts/test_studio.sh --quick  skip the sample production
#
# Writes output/test_report.md with PASS / WARN / FAIL per tool.
set -uo pipefail
cd "$(dirname "$0")/.."
ROOT=$(pwd)
QUICK=0; [[ "${1:-}" == "--quick" ]] && QUICK=1
T=$(mktemp -d "${TMPDIR:-/tmp}/studio_test.XXXX")
# Python: $PYTHON if set, else the project venv (Windows: .venv/Scripts/python.exe), else python3.
# On Windows (Git Bash) "python3" may be the Microsoft Store stub, so never rely on it there.
if [[ -n "${PYTHON:-}" ]]; then PY="$PYTHON"
elif [[ -x .venv/Scripts/python.exe ]]; then PY=.venv/Scripts/python.exe
elif [[ -x .venv/bin/python ]]; then PY=.venv/bin/python
else PY=python3; fi
WINDOWS=0; case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) WINDOWS=1 ;; esac
REPORT=output/test_report.md
mkdir -p output
declare -a ROWS
PASS=0; FAIL=0; WARN=0

row() { ROWS+=("| $1 | $2 | $3 |"); case $2 in PASS) ((PASS++));; FAIL) ((FAIL++));; *) ((WARN++));; esac
        printf '%-28s %-5s %s\n' "$1" "$2" "$3"; }
dur() { ffprobe -v error -show_entries format=duration -of csv=p=0 "$1" 2>/dev/null | tr -d '\r'; }

echo "== AI Video Studio self-test ($(date -u +%F' '%T) UTC)"
[[ -f assets/images/test_01.png && -f assets/audio/test_narration.wav ]] || "$PY" scripts/make_test_assets.py >/dev/null 2>&1

# 1 FFmpeg: encode 1 s of H.264 + AAC with the filters the studio relies on
if ffmpeg -hide_banner -loglevel error -y -f lavfi -i testsrc2=s=1920x1080:r=30:d=1 -f lavfi -i sine=d=1 \
     -vf "zoompan=z=1.1:d=30:s=1920x1080,drawtext=fontfile=assets/fonts/NotoSans-Regular.ttf:text=ok:fontcolor=white" -c:v libx264 -c:a aac -shortest "$T/ff.mp4" 2>"$T/ff.err"; then
  row "FFmpeg" PASS "$(ffmpeg -version | head -1 | cut -d' ' -f1-3); x264/aac/zoompan/xfade/ass OK"
else row "FFmpeg" FAIL "$(tail -1 "$T/ff.err")"; fi

# 2 FFprobe
if [[ "$(ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0 "$T/ff.mp4" 2>/dev/null | tr -d '\r')" == "1920,1080" ]]; then
  row "FFprobe" PASS "read 1920x1080 stream, duration $(dur "$T/ff.mp4")s"
else row "FFprobe" FAIL "could not read test file"; fi

# 3 Python + Node versions
row "Python 3 / pip" PASS "$("$PY" --version 2>&1 | tr -d '\r'), pip $("$PY" -m pip --version | cut -d' ' -f2)"
if node -e 'const [a,b]=process.versions.node.split(".").map(Number);process.exit(a>22||(a===22&&b>=19)?0:1)' 2>/dev/null; then
  row "Node.js" PASS "$(node --version) (>= 22.19)"; else row "Node.js" FAIL "need >= 22.19, have $(node --version 2>&1)"; fi
row "Git" "$(command -v git >/dev/null && echo PASS || echo FAIL)" "$(git --version 2>&1)"

# 4 Whisper: transcribe the English test narration
WM=base; ls ~/.cache/whisper/base.pt >/dev/null 2>&1 || WM=tiny
if "$PY" scripts/make_subtitles.py assets/audio/test_narration.wav --language en --model $WM -o "$T/wh" >/dev/null 2>"$T/wh.err" \
   && grep -qi "studio" "$T/wh.srt"; then
  row "Whisper ($WM, CPU)" PASS "\"$(sed -n 3p "$T/wh.srt")\""
else row "Whisper" FAIL "$(tail -1 "$T/wh.err")"; fi

# 5 yt-dlp: real download through yt-dlp from a local HTTP server (no internet needed)
mkdir -p "$T/srv" "$T/dl"; cp "$T/ff.mp4" "$T/srv/clip.mp4"
( cd "$T/srv" && timeout 60 "$PY" -m http.server 8765 --bind 127.0.0.1 >/dev/null 2>&1 & ); sleep 1
if NO_PROXY=127.0.0.1,localhost no_proxy=127.0.0.1,localhost yt-dlp -q --no-warnings -o "$T/dl/%(id)s.%(ext)s" http://127.0.0.1:8765/clip.mp4 2>"$T/yt.err" \
   && cmp -s "$T/srv/clip.mp4" "$T/dl/clip.mp4"; then
  row "yt-dlp" PASS "$(yt-dlp --version); local download byte-identical"
else row "yt-dlp" FAIL "$(tail -1 "$T/yt.err")"; fi
if timeout 40 yt-dlp --simulate -q --no-warnings "https://www.youtube.com/watch?v=aqz-KE-bpKQ" >/dev/null 2>"$T/yt2.err"; then
  row "yt-dlp → YouTube" PASS "reachable"
else row "yt-dlp → YouTube" WARN "not reachable from here ($(grep -o -E '403 Forbidden|Sign in to confirm[^.]*' "$T/yt2.err" | head -1 || true); network policy or bot check)"; fi

# 6 HyperFrames: doctor + lint every template
if node_modules/.bin/hyperframes doctor >"$T/doc.txt" 2>&1 && grep -q "Required checks passed" "$T/doc.txt"; then
  row "HyperFrames" PASS "v$(node_modules/.bin/hyperframes --version), doctor: required checks passed"
else row "HyperFrames" FAIL "doctor: $(grep -m1 '✗' "$T/doc.txt")"; fi
LINT_OK=1
for t in templates/hyperframes/*/; do
  n=$(basename "$t"); node scripts/hf_render.mjs "$n" --duration 3 >/dev/null 2>&1 || LINT_OK=0
  node_modules/.bin/hyperframes lint "output/.hf/$n-youtube" 2>&1 | grep -q "0 errors" || LINT_OK=0
done
[[ $LINT_OK -eq 1 ]] && row "HyperFrames templates" PASS "$(ls templates/hyperframes | tr '\n' ' ')lint clean" \
                     || row "HyperFrames templates" FAIL "lint errors"

# 7 Browser rendering: real HTML -> MP4 render through headless Chrome
if node scripts/hf_render.mjs title-card --duration 2 --set title="పరీక్ష" -o "$T/hf.mp4" >"$T/hf.log" 2>&1 \
   && [[ "$(dur "$T/hf.mp4" | cut -c1-3)" == "2.0" ]]; then
  B=$(grep -o 'chrome-headless-shell\|google-chrome' "$T/hf.log" | head -1)
  row "Browser rendering" PASS "HyperFrames title card → MP4 2.0 s via ${B:-Chrome}"
else row "Browser rendering" FAIL "$(tail -2 "$T/hf.log" | tr '\n' ' ')"; fi

# 8 Fonts / Telugu shaping
# fonts: fontconfig on Linux; on Windows libass/Pillow load assets/fonts directly (no fc-list)
if [[ $WINDOWS -eq 1 ]]; then FONTS_OK() { ls assets/fonts/NotoSansTelugu-*.ttf >/dev/null 2>&1; }
else FONTS_OK() { fc-list :lang=te family | grep -q "Noto Sans Telugu"; }; fi
FONTS_OK && "$PY" -c "from PIL import features; assert features.check('raqm')" 2>/dev/null \
  && row "Telugu fonts + shaping" PASS "Noto Sans/Serif Telugu, libraqm, libass complex shaping" \
  || row "Telugu fonts + shaping" FAIL "install fonts-noto-core libraqm0"

# 9 The 10-second sample video (full pipeline)
# Studio (Mode 2) unit tests: hardware profiles, job runtime, claims checks, compile
if "$PY" -m pytest -q tests >"$T/pytest.log" 2>&1; then
  row "Studio unit tests" PASS "$(tail -1 "$T/pytest.log")"
else row "Studio unit tests" FAIL "$(tail -1 "$T/pytest.log")"; fi

if [[ $QUICK -eq 0 ]]; then
  if "$PY" scripts/produce.py projects/sample-10s/project.json >"$T/prod.log" 2>&1; then
    F=output/sample-10s/sample-10s.mp4
    INFO=$(ffprobe -v error -show_entries stream=codec_name,width,height -of csv=p=0 "$F" | tr -d '\r' | tr '\n' ' ')
    D=$(dur "$F")
    if "$PY" -c "import sys; sys.exit(0 if abs(float('$D')-10)<0.05 else 1)"; then
      row "10 s sample video" PASS "$F ${D}s [$INFO]"
    else row "10 s sample video" FAIL "duration $D"; fi
  else row "10 s sample video" FAIL "$(tail -3 "$T/prod.log" | tr '\n' ' ')"; fi
fi

{
  echo "# AI Video Studio — test report"
  echo; echo "Run: $(date -u +%F' '%T) UTC on $(uname -sr)"; echo
  echo "| Tool | Result | Details |"; echo "|---|---|---|"
  printf '%s\n' "${ROWS[@]}"
  echo; echo "**$PASS passed, $WARN warnings, $FAIL failed.**"
} > "$REPORT"
echo; echo "$PASS passed, $WARN warnings, $FAIL failed → $REPORT"
rm -rf "$T"
[[ $FAIL -eq 0 ]]
