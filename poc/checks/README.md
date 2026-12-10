# Animation sample checks (PoC)

Run after `python3 poc/chilli_sample_build.py` (from the repo root):

```bash
node poc/checks/tween_overlaps.cjs output/.hf/presenter2d-shorts data/poc/chilli-sample/vars.json   # two tweens fighting over one property = a snap
node poc/checks/frames.cjs output/.hf/presenter2d-shorts data/poc/chilli-sample/vars.json /tmp/frames.json
python3 poc/checks/frame_report.py /tmp/frames.json data/poc/chilli-sample/timing.json
python3 poc/checks/audio_sync_report.py
```

- `frames.cjs` steps the real composition in Chromium at 30 fps and records geometry + rig state per frame.
- `frame_report.py`: close-up vs face/labels overlap, every arm-movement interval and its action, glass rim to
  mouth distance and liquid level while drinking, chilli at the mouth on the bite, timing source of each action.
- `audio_sync_report.py`: narration sample-identical to the source, phrase timing vs speech, lip-sync stats,
  each effect's level vs the voice and its jump in the final mix, frozen frames / jumps, music level vs voice.
