"""Audio QC for a sound-design result (stems + timeline from `studio sound`).

Checks (verdict FAIL if any fail, WARN if any warn):
  narration   source file unchanged (SHA-256) and the voice stem is the decoded source
  clarity     voice vs everything else while the narrator speaks, per 400 ms window,
              broadband and in the 1–4 kHz speech-intelligibility band
  sfx-speech  every SFX: its level against the voice where it overlaps speech
  clipping    sample peaks in the pre-master mix and the master
  loudness    master integrated loudness -14 LUFS ±1, true peak <= -1 dBTP
  music       no unintended silence inside the continuous music bed
  licences    every asset used has an allowed licence; placeholders flagged

  python -m studio audioqc <sound dir>      -> audio_qc.json / audio_qc.md
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from studio.production import sounddesign as sd

WIN = 0.4
CLARITY_FAIL, CLARITY_WARN = 10.0, 15.0        # dB voice over background (median of speech windows)
WINDOW_FAIL = 6.0                               # any single speech window worse than this
SFX_FAIL, SFX_WARN = 10.0, 16.0                 # dB voice over an SFX that overlaps speech
LUFS_TARGET, LUFS_TOL, TP_MAX = -14.0, 1.0, -1.0


def _load(path: Path) -> np.ndarray:
    import soundfile as sf
    x, sr = sf.read(path, dtype="float32", always_2d=True)
    assert sr == sd.SR, f"{path}: {sr} Hz"
    return x


def _band(x: np.ndarray, lo: float = 1000, hi: float = 4000) -> np.ndarray:
    m = x.mean(axis=1)
    spec = np.fft.rfft(m)
    f = np.fft.rfftfreq(len(m), 1 / sd.SR)
    spec[(f < lo) | (f > hi)] = 0
    return np.fft.irfft(spec, n=len(m))


def _win_db(m: np.ndarray, n: int) -> np.ndarray:
    k = len(m) // n
    fr = m[: k * n].reshape(k, n)
    return 20 * np.log10(np.sqrt((fr ** 2).mean(axis=1)) + 1e-9)


def run(sound_dir: Path) -> dict:
    sound_dir = Path(sound_dir)
    tl = json.loads((sound_dir / "timeline.json").read_text(encoding="utf-8"))
    checks: list[dict] = []

    def add(check, level, msg, **data):
        checks.append({"check": check, "level": level, "message": msg, **data})

    voice = _load(Path(tl["stems"]["voice"]))
    music = _load(Path(tl["stems"]["music"]))
    amb = _load(Path(tl["stems"]["ambience"]))
    sfx = _load(Path(tl["stems"]["sfx"]))
    bg = music + amb + sfx
    n = len(voice)

    # narration integrity
    src = Path(tl["narration"]["file"])
    if not src.exists():
        add("narration", "fail", f"narration file missing: {src}")
    elif sd.sha256(src) != tl["narration"]["sha256"]:
        add("narration", "fail", "narration file changed since the sound design (SHA-256 differs)")
    else:
        r = tl["range"]
        ref = sd.voice_range(src, r["t0"], r["t1"])[:n]
        diff = float(np.abs(voice[: len(ref), 0] - ref).max()) if len(ref) else 1.0
        if diff < 1e-6 and np.array_equal(voice[:, 0], voice[:, 1]):
            add("narration", "pass", "source unchanged; voice stem = decoded source (no edit, stretch or pitch change)")
        else:
            add("narration", "fail", f"voice stem differs from the decoded source (max diff {diff:.2e})")

    # clarity during speech: per window, power of voice vs background over the SPEECH frames only
    env = sd.envelope(voice)
    mask, _ = sd.speech_mask(env)
    # voiced frames: within 15 dB of the median speech level (short gaps between syllables excluded,
    # a sound in such a gap does not cover a word)
    mask = sd.voiced_mask(env, mask)
    vp, bp, bpb, vpb = sd.frame_pow(voice), sd.frame_pow(bg), sd.frame_pow(_band(bg)), sd.frame_pow(_band(voice))
    m = min(len(mask), len(vp), len(bp))
    mask, vp, bp, vpb, bpb = mask[:m], vp[:m], bp[:m], vpb[:m], bpb[:m]
    win = sd.windows(vp, bp, mask, int(round(WIN / sd.FRAME)))
    winb = sd.windows(vpb, bpb, mask, int(round(WIN / sd.FRAME)))
    if win:
        r = np.array([x[1] for x in win])
        med, worst = float(np.median(r)), float(r.min())
        worst_t = win[int(np.argmin(r))][0]
        med_b = float(np.median([x[1] for x in winb])) if winb else med
        lvl = "fail" if (med < CLARITY_FAIL or worst < WINDOW_FAIL) else "warn" if (med < CLARITY_WARN or med_b < CLARITY_WARN) else "pass"
        add("clarity", lvl, f"voice over background during speech: median {med:.1f} dB (1–4 kHz band {med_b:.1f} dB), "
            f"worst 400 ms window {worst:.1f} dB at {worst_t:.1f} s", median_db=round(med, 2), band_median_db=round(med_b, 2),
            worst_db=round(worst, 2), worst_at_s=round(worst_t, 2), windows=len(win))
    else:
        add("clarity", "warn", "no speech detected in the voice stem")

    # every SFX vs voice where it overlaps voiced frames (300 ms windows)
    sp = sd.frame_pow(sfx)[:m]
    for s in tl["sfx"]:
        f0 = int(s["t_placed"] / sd.FRAME)
        f1 = min(m, f0 + int(s["duration_s"] / sd.FRAME))
        if f1 <= f0:
            continue
        seg_mask = mask[f0:f1]
        if not seg_mask.any():
            add("sfx-speech", "pass", f"{s['id']} ({s['action']}) sits in a pause", sfx=s["id"])
            continue
        loud = sp[f0:f1] > sp[f0:f1].max() * 1e-3          # within 30 dB of its peak
        w = sd.windows(vp[f0:f1], sp[f0:f1], seg_mask & loud, int(round(0.3 / sd.FRAME)), min_frames=8)
        if not w:
            add("sfx-speech", "pass", f"{s['id']} ({s['action']}) only its quiet tail is under speech", sfx=s["id"])
            continue
        r = min(x[1] for x in w)
        lvl = "fail" if r < SFX_FAIL else "warn" if r < SFX_WARN else "pass"
        add("sfx-speech", lvl, f"{s['id']} ({s['action']}) overlaps speech {int(s['overlap_speech'] * 100)} %: "
            f"voice {r:.1f} dB above it (worst 300 ms)", sfx=s["id"], margin_db=round(r, 2))

    # clipping
    mix = _load(Path(tl["mix"]))
    peak = float(np.abs(mix).max())
    add("clipping", "pass" if peak < 1.0 else "warn",
        f"pre-master mix peak {sd.db(peak):.1f} dBFS" + ("" if peak < 1.0 else " (over 0 dBFS before mastering; the limiter handles it)"))
    if tl.get("master") and Path(tl["master"]).exists():
        mm = _load(Path(tl["master"]))
        clipped = int((np.abs(mm) >= 0.9999).sum())
        add("clipping", "fail" if clipped else "pass", f"master: {clipped} clipped samples, peak {sd.db(float(np.abs(mm).max())):.2f} dBFS")
        ld = sd.loudness(Path(tl["master"]))
        ok_l = ld["lufs"] is not None and abs(ld["lufs"] - LUFS_TARGET) <= LUFS_TOL
        ok_p = ld["true_peak"] is not None and ld["true_peak"] <= TP_MAX
        add("loudness", "pass" if ok_l and ok_p else "fail",
            f"master {ld['lufs']} LUFS (target {LUFS_TARGET}±{LUFS_TOL}), true peak {ld['true_peak']} dBTP (max {TP_MAX})", **ld)
    else:
        add("loudness", "warn", "no master rendered")

    # music continuity
    on = [m for m in tl["music"] if m.get("asset")]
    if on:
        a, b = int((on[0]["t0"] + 2.0) * sd.SR), int((on[-1]["t1"] - 3.0) * sd.SR)
        gaps = []
        if b > a:
            # windows where the music sits more than 45 dB under its own median = a hole
            wd = _win_db(music[a:b].mean(axis=1), int(0.25 * sd.SR))
            silent = wd < np.median(wd) - 45
            gaps = [(a / sd.SR + x * 0.25) for x in np.flatnonzero(silent)]
        nones = [m for m in tl["music"] if not m.get("asset")]
        add("music", "warn" if gaps else "pass",
            (f"music drops out at {', '.join(f'{g:.1f}' for g in gaps[:5])} s" if gaps else
             f"continuous music bed: {len(on)} segment(s), crossfades at "
             + (", ".join(f"{m['t0']:.1f}s" for m in tl['music'][1:]) or "none"))
            + (f"; {len(nones)} intentional 'none' segment(s)" if nones else ""))
    # licences / placeholders
    from studio import assets
    idx = assets.load_index()["assets"]
    bad = [a for a in tl["assets_used"] if idx.get(a, {}).get("licence") not in assets.LICENCES]
    add("licences", "fail" if bad else "pass", f"assets with a licence problem: {', '.join(bad)}" if bad
        else f"{len(tl['assets_used'])} asset(s), all with allowed licence records")
    if tl["placeholders_used"]:
        add("licences", "warn", f"placeholder sounds (generated locally, not final quality): {', '.join(tl['placeholders_used'])}")

    verdict = "FAIL" if any(c["level"] == "fail" for c in checks) else "WARN" if any(c["level"] == "warn" for c in checks) else "PASS"
    rep = {"verdict": verdict, "sound_dir": str(sound_dir), "checks": checks,
           "thresholds": {"clarity_fail_db": CLARITY_FAIL, "clarity_warn_db": CLARITY_WARN, "window_fail_db": WINDOW_FAIL,
                          "sfx_fail_db": SFX_FAIL, "sfx_warn_db": SFX_WARN, "lufs": LUFS_TARGET, "lufs_tol": LUFS_TOL,
                          "true_peak_max": TP_MAX}}
    (sound_dir / "audio_qc.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    L = [f"# Audio QC — {verdict}", "", f"`{sound_dir}`", "", "| check | result | detail |", "|---|---|---|"]
    L += [f"| {c['check']} | {c['level'].upper()} | {c['message']} |" for c in checks]
    (sound_dir / "audio_qc.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    return rep


def main(argv: list[str]) -> None:
    if not argv:
        raise SystemExit(__doc__)
    r = run(Path(argv[0]))
    for c in r["checks"]:
        print(f"  {c['level']:4} {c['check']:10} {c['message']}")
    print(f"[audioqc] {r['verdict']}")
    raise SystemExit(1 if r["verdict"] == "FAIL" else 0)
