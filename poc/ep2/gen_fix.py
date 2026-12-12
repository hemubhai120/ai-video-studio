#!/usr/bin/env python3
"""Ep2 full video: one corrective attempt for shots whose first image had the wrong action.

Pose-critical shots (kneel + touch water, drink, lie unconscious) use ControlNet OpenPose (hand-drawn skeleton placed
in the 1344x768 frame) + IP-Adapter identity (studio.production.posed). Group shots run without identity adapters
(prompt only). The first images are kept as try1_<id>.png. One attempt each; failures are reported, not retried.

  python3 poc/ep2/gen_fix.py [SHOT_ID ...]
"""
from __future__ import annotations

import gc
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("HKSTORIES_DATA", str(ROOT / "data"))
WT = Path(os.environ.get("CINEMATIC_WT", ROOT.parent / "cinematic-wt"))
for p in (Path(__file__).parent, WT):
    sys.path.insert(0, str(p))
from PIL import Image  # noqa: E402

from studio import config  # noqa: E402
config.use_model_cache()
from studio.production import posed  # noqa: E402

import scenes_full as SF  # noqa: E402

PD = config.project_dir("ep2-yaksha-prashna")
SC, IPT = PD / "scenes", PD / "ip_test"
STYLE = "epic Indian mythology digital painting, cinematic, painterly, golden rim light, detailed face"
W, H = 1344, 768

# COCO-18 keypoints in a unit box (nose, neck, r-shoulder, r-elbow, r-wrist, l-shoulder, l-elbow, l-wrist,
# r-hip, r-knee, r-ankle, l-hip, l-knee, l-ankle, r-eye, l-eye, r-ear, l-ear)
KNEEL_TOUCH = [(.70, .26), (.60, .33), (.58, .34), (.70, .55), (.84, .84), (.62, .33), (.66, .48), (.72, .62),
               (.46, .60), (.40, .86), (.22, .88), (.49, .60), (.62, .68), (.62, .88), (.71, .24), None, (.66, .24), None]
KNEEL_DRINK = [(.56, .24), (.50, .32), (.43, .33), (.46, .46), (.54, .36), (.57, .33), (.60, .46), (.56, .37),
               (.46, .62), (.38, .86), (.22, .88), (.54, .62), (.66, .70), (.66, .90), (.54, .22), (.58, .22), None, (.60, .23)]
LIE = [(.13, .47), (.21, .52), (.22, .45), (.35, .42), (.47, .45), (.22, .60), (.33, .67), (.43, .69),
       (.51, .48), (.69, .46), (.87, .51), (.51, .58), (.68, .60), (.85, .63), (.12, .45), (.12, .49), (.16, .44), None]
RUN = [(.55, .14), (.52, .22), (.45, .23), (.36, .32), (.30, .24), (.59, .22), (.66, .32), (.74, .26),
       (.47, .50), (.36, .66), (.24, .80), (.56, .50), (.66, .68), (.62, .90), (.54, .12), (.57, .12), None, (.59, .13)]

KNEEL_NAMASTE = [(.50, .16), (.50, .25), (.42, .26), (.40, .40), (.49, .36), (.58, .26), (.60, .40), (.51, .36),
                 (.45, .55), (.44, .78), (.40, .97), (.55, .55), (.58, .78), (.62, .97), (.48, .14), (.52, .14), (.45, .15), (.55, .15)]


def place(kp, box):
    x0, y0, x1, y1 = box
    return [None if p is None else (x0 + p[0] * (x1 - x0), y0 + p[1] * (y1 - y0)) for p in kp]


N, S = SF.N, SF.S
FIX = {  # id: (who, prompt, skeleton in frame or None, seed, ip scales, control scale)
    "s11": (None, "five Indian princes in colourful silk dhotis running along a forest path, seen from behind, far ahead a small golden deer, dust, sunbeams", None, 2011, (0, 0), 0),
    "s13": (None, "five ancient Indian princes in silk dhotis and gold jewellery, long black hair, resting exhausted in the shade of a huge banyan tree, hot sun, heat haze", None, 2013, (0, 0), 0),
    "s16": ("nak", f"{N} kneeling on one knee on the grassy lake bank, leaning forward, his right hand touching the water surface, ripples, dark clouds gathering, side view, full body",
            place(KNEEL_TOUCH, (.22, .10, .78, .98)), 2016, (0.3, 0.55), 1.0),
    "s18": ("nak", f"{N} kneeling on the grassy lake bank, drinking water from his cupped hands raised to his mouth, side view, misty lake",
            place(KNEEL_DRINK, (.25, .08, .75, .98)), 2018, (0.3, 0.55), 1.0),
    "s19": ("nak", f"{N} lying unconscious flat on his back on the grassy lake shore, eyes closed, arms at his sides, mist, full body",
            place(LIE, (.08, .30, .92, .90)), 2019, (0.3, 0.5), 1.0),
    "s20": ("sah", f"{S} running along the grassy lake shore, shocked face, full body, misty lake",
            place(RUN, (.28, .06, .72, .98)), 2020, (0.25, 0.55), 0.9),
    "s23": (None, "two unconscious warriors lying flat on their backs side by side on a grassy lake shore, one in green dhoti with gold armour, one giant in saffron dhoti, eyes closed, mist",
            [place(LIE, (.04, .22, .50, .62)), place(LIE, (.48, .48, .98, .92))], 2023, (0, 0), 1.0),
    "s25": ("yud", f"{SF.Y} kneeling on the grassy lake shore, grief, tears, head bowed, his brothers lying on the grass around him, dusk",
            place(KNEEL_NAMASTE, (.34, .06, .66, .98)), 2025, (0.25, 0.5), 0.9),
    "s28": ("yud", f"{SF.Y} kneeling on the grassy lake shore with folded hands in namaste, humble, calm eyes, misty lake at dusk",
            place(KNEEL_NAMASTE, (.34, .06, .66, .98)), 2028, (0.25, 0.5), 1.0),
    "s38": (None, "four princes lying unconscious in a row on a grassy lake shore, one in sky blue, one in purple, one in green with gold armour, one giant in saffron, peaceful, soft golden light, mist",
            [place(LIE, (.02, .20, .40, .48)), place(LIE, (.52, .22, .96, .50)), place(LIE, (.04, .56, .46, .88)),
             place(LIE, (.50, .58, .98, .94))], 2038, (0, 0), 0.9),
    "s45": (None, "an antique golden balance scale on a carved stone table, both pans perfectly level, one lotus flower in each pan, soft divine light, still life, no people, no statue, no deity", None, 2045, (0, 0), 0),
    "s49": (None, "five ancient Indian prince brothers with long black hair and gold jewellery embracing joyfully on a grassy sunlit lake shore, silk dhotis in white, saffron, green, sky blue and purple", None, 2049, (0, 0), 0),
}
NO_POSE = Image.new("RGB", (W, H), (0, 0, 0))


def main() -> None:
    ids = sys.argv[1:] or list(FIX)
    import torch  # noqa: F401
    who = sorted({FIX[i][0] for i in ids if FIX[i][0]}) or ["nak"]
    bodies = [Image.open(IPT / f"ref_{w}_body.png") for w in who]
    faces = [Image.open(IPT / f"ref_{w}_face.png") for w in who]
    eb, ef = posed.encode_refs([bodies, faces])
    gc.collect()
    for sid in ids:
        w, prompt, kp, seed, ips, cs = FIX[sid]
        src = SC / f"{sid}.png"
        if src.exists():
            n = 1
            while (SC / f"try{n}_{sid}.png").exists():
                n += 1
            src.rename(SC / f"try{n}_{sid}.png")
        k = who.index(w) if w in who else 0
        if kp and isinstance(kp[0], list):                     # several figures: one skeleton image each, merged
            import numpy as np
            pose = Image.fromarray(np.max([np.asarray(posed.skeleton(k_, (W, H), width=10)) for k_ in kp], axis=0))
        else:
            pose = posed.skeleton(kp, (W, H), width=10) if kp else NO_POSE
        t = time.time()
        posed.generate(f"{prompt}, {STYLE}", SF.negative((sid, 0, 0, w)), pose, [eb[:, k:k + 1], ef[:, k:k + 1]],
                       SC / f"{sid}.png", seed, ip_scales=ips, control_scale=float(cs), steps=24)
        print(f"[fix] {sid} {time.time() - t:.0f}s", flush=True)


if __name__ == "__main__":
    main()
