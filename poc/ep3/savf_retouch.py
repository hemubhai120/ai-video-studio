"""Remove the moustache-like shadow from Savitri's upper lip (local retouch, identity kept).

Only the skin between nose and upper lip (and the dark smudges at the mouth corners) is changed:
its low-frequency tone is lifted/warmed toward her own neighbouring cheek skin (slightly darker
just under the nose, as natural shading); dark stubble-like speckle is softened; all other texture
is kept. Weights fade to zero 3 px before the lips. Lips, nose, eyes, hair, saree, jewellery: unchanged pixels.
The original file is never overwritten.

  python3 poc/ep3/savf_retouch.py SRC OUT --face X0,Y0,X1,Y1 [--strength 0.85] [--debug DIR]

--face is a box around the mouth+nose (in SRC pixels); everything is detected inside it.
"""
import argparse
import os

import cv2
import numpy as np
from PIL import Image


def lip_mask(rgb):
    # Lab: lips are pink/red (a > b); her golden skin has b well above a (about -25)
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.int16)
    m = ((lab[..., 1] - lab[..., 2]) > 0) & (lab[..., 1] > 138)
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    n, labl, st, _ = cv2.connectedComponentsWithStats(m)
    if n < 2:
        raise SystemExit("no lips found in the face box")
    k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    return labl == k


def blob(h, w, cx, cy, rx, ry, p=4):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
    return np.exp(-(d ** (p / 2)))          # flat-topped, smooth edge


def retouch(img, box, strength=0.9, debug=None, skin=None):
    """Shadow lift: brighten/warm only the LOW-frequency tone of the upper-lip skin toward the
    cheek tone; all original texture and every lip pixel are kept."""
    x0, y0, x1, y1 = box
    rgb = np.asarray(img.convert("RGB")).copy()
    crop = rgb[y0:y1, x0:x1]
    h, w = crop.shape[:2]
    lips = lip_mask(crop)
    ys, xs = np.nonzero(lips)
    lx0, lx1 = int(xs.min()), int(xs.max())
    cx = (lx0 + lx1) / 2
    lip_top_c = int(np.nonzero(lips[:, int(cx)])[0].min())
    lab = cv2.cvtColor(crop, cv2.COLOR_RGB2LAB).astype(np.float32)
    L = lab[..., 0]
    band = L[max(0, lip_top_c - 40):lip_top_c - 6, int(cx) - 30:int(cx) + 30].mean(axis=1)
    nose_y = max(0, lip_top_c - 40) + int(np.argmin(band)) + 3
    # corners = lip pixels at the extreme left/right
    cly = ys[xs <= lx0 + 2].mean(); cry = ys[xs >= lx1 - 2].mean()

    # weight: upper-lip blob + two mouth-corner blobs
    wgt = blob(h, w, cx, (nose_y + lip_top_c) / 2 + 1, (lx1 - lx0) / 2 + 6, (lip_top_c - nose_y) / 2 + 3)
    wgt = np.maximum(wgt, 0.9 * blob(h, w, lx0 - 2, cly - 3, 10, 8))
    wgt = np.maximum(wgt, 0.9 * blob(h, w, lx1 + 2, cry - 3, 10, 8))
    # never touch lips (fade over 3 px away from them) or the nostrils above nose_y
    dist = cv2.distanceTransform((~lips).astype(np.uint8), cv2.DIST_L2, 3)
    wgt *= np.clip((dist - 0.5) / 2.0, 0, 1)
    yy = np.arange(h, dtype=np.float32)[:, None]
    wgt *= np.clip((yy - (nose_y - 2)) / 4.0, 0, 1)
    wgt = cv2.GaussianBlur(wgt, (0, 0), 1.0) * strength

    # cheek tone (left/right of the mouth, same height), interpolated across
    yb0, yb1 = nose_y, lip_top_c + 4
    cl = np.median(lab[yb0:yb1, max(0, lx0 - 30):max(1, lx0 - 14)].reshape(-1, 3), 0)
    cr = np.median(lab[yb0:yb1, min(w - 1, lx1 + 14):min(w, lx1 + 30)].reshape(-1, 3), 0)
    if skin:   # explicit skin sample (e.g. a profile view, where one side of the mouth is background)
        sx0, sy0, sx1, sy1 = skin
        cl = cr = np.median(cv2.cvtColor(rgb[sy0:sy1, sx0:sx1], cv2.COLOR_RGB2LAB).astype(np.float32).reshape(-1, 3), 0)
    t = np.clip((np.arange(w) - lx0) / max(1, lx1 - lx0), 0, 1)[None, :, None]
    target = np.repeat(cl * (1 - t) + cr * t, h, axis=0).astype(np.float32)
    target[..., 0] -= np.clip(1 - (yy - nose_y) / 7.0, 0, 1) * 8.0     # soft natural shade under the nose

    low = cv2.GaussianBlur(lab, (0, 0), 3.0)
    dL = np.maximum(0, target[..., 0] - low[..., 0])                    # only lift, never darken
    dab = target[..., 1:] - low[..., 1:]                                # warm the grey tint
    out = lab.copy()
    out[..., 0] += wgt * dL
    out[..., 1:] += (wgt * 0.8)[..., None] * dab
    # soften stubble-like dark speckle: shrink negative fine detail inside the zone
    hp = lab[..., 0] - cv2.GaussianBlur(lab[..., 0], (0, 0), 1.2)
    out[..., 0] -= wgt * 0.6 * np.minimum(hp, 0)
    res = cv2.cvtColor(np.clip(out, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB)
    rgb[y0:y1, x0:x1] = res
    if debug:
        os.makedirs(debug, exist_ok=True)
        Image.fromarray((wgt / max(wgt.max(), 1e-6) * 255).astype(np.uint8)).resize((w * 6, h * 6), Image.NEAREST).save(f"{debug}/mask.png")
    return Image.fromarray(rgb), {"nose_y": nose_y + y0, "lip_top": lip_top_c + y0, "lips_x": [lx0 + x0, lx1 + x0],
                                  "changed_px": int((wgt > 0.02).sum())}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("out")
    ap.add_argument("--face", required=True)
    ap.add_argument("--strength", type=float, default=0.9)
    ap.add_argument("--debug")
    ap.add_argument("--skin", help="X0,Y0,X1,Y1 skin sample box (default: cheeks left/right of the mouth)")
    a = ap.parse_args()
    box = tuple(int(v) for v in a.face.split(","))
    src = Image.open(a.src)
    skin = tuple(int(v) for v in a.skin.split(",")) if a.skin else None
    im, info = retouch(src, box, a.strength, a.debug, skin)
    if src.mode == "RGBA":   # cut-out layers: keep the alpha matte exactly
        im = im.convert("RGBA"); im.putalpha(src.getchannel("A"))
    assert os.path.abspath(a.out) != os.path.abspath(a.src), "never overwrite the original"
    im.save(a.out)
    print(info)
