"""Layered still compositor: character cut-outs on an empty background plate.

Built to fix what makes a cut-out look pasted on:

  * matte clean-up  — removes the generation background left in the matte (grey patches
                      connected to the outside), erodes/feathers the edge and de-contaminates
                      edge colours (no white/grey halo)
  * ground contact  — every figure has an anchor = where it touches the ground; contact
                      occlusion + a cast shadow projected from the light direction
                      (`contact: feet` standing/kneeling, `body` lying)
  * water           — water mask (auto from the plate, or a mask file); a figure whose
                      contact point is on water is an error unless `on_water: true`; figures
                      at the water's edge get a rippled, tinted reflection clipped to the water
  * light & colour  — partial colour/brightness match to the plate around the figure,
                      light wrap from the plate onto the edges, distance haze by depth
  * depth order     — far (higher anchor) first; overlap between figures is reported
  * framing         — figures cut by the frame edge are reported (e.g. a cropped head)

The result is a PNG plus a report: placements, applied effects and issues (fail/warn).
Nothing here generates images: it only arranges approved layers.

  python -m studio compose <layout.json> [-o frame.png]

Layout (pixel coordinates in the output frame):
  {"size": [1920, 1080], "plate": "bg.png", "plate_crop": [x0, y0, x1, y1]?,
   "light": {"from": [-0.5, -1.0], "shadow_opacity": 0.45, "shadow_length": 0.35, "color_match": 0.35},
   "water": "auto" | {"auto": true, "horizon": 0.5} | {"polygons": [[[x, y], ...]]} | "mask.png" | null, "haze": 0.15, "grain": 0.02,
   "layers": [{"id": "nakula", "cut": "nak_kneel_cut.png", "anchor": [520, 900], "height": 600,
               "contact": "feet" | "body", "flip": false, "reflection": "auto" | true | false,
               "on_water": false, "bg_colour": [200, 200, 200]}]}
"""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


# ------------------------------------------------------------------ matte
def clean_matte(rgba: np.ndarray, bg_colour=(200, 200, 200), tol: float = 26.0, erode: int = 1,
                feather: float = 1.2) -> tuple[np.ndarray, dict]:
    """Remove left-over generation background and edge halos from an RGBA cut-out."""
    rgb = rgba[..., :3].astype(np.float32)
    a = rgba[..., 3].astype(np.float32) / 255.0
    info = {}
    # 1. background residue: pixels close to the generation background colour, low saturation,
    #    connected to the transparent outside -> transparent (the grey patches under bodies)
    hsv = cv2.cvtColor(rgba[..., :3], cv2.COLOR_RGB2HSV)
    near = (np.linalg.norm(rgb - np.array(bg_colour, np.float32), axis=2) < tol) & (hsv[..., 1] < 40)
    outside = a < 0.1
    cand = (near | outside).astype(np.uint8)
    n, lab = cv2.connectedComponents(cand, connectivity=4)
    touch = np.unique(lab[outside])
    residue = np.isin(lab, touch[touch > 0]) & near & ~outside
    info["residue_px"] = int(residue.sum())
    a[residue] = 0.0
    # 2. erode + feather the edge
    if erode:
        a = cv2.erode(a, np.ones((2 * erode + 1, 2 * erode + 1), np.uint8))
    if feather:
        a = cv2.GaussianBlur(a, (0, 0), feather)
    # 3. edge colour decontamination: semi-transparent pixels take the colour of nearby solid pixels
    solid = (a > 0.95).astype(np.float32)
    k = 7
    num = cv2.blur(rgb * solid[..., None], (k, k))
    den = cv2.blur(solid, (k, k))[..., None]
    edge = (a > 0.01) & (a < 0.95) & (den[..., 0] > 0.02)
    fixed = np.where(den > 1e-3, num / np.maximum(den, 1e-3), rgb)
    rgb[edge] = fixed[edge]
    info["edge_px"] = int(edge.sum())
    out = np.dstack([np.clip(rgb, 0, 255), np.clip(a * 255, 0, 255)]).astype(np.uint8)
    ys, xs = np.nonzero(out[..., 3] > 8)
    if len(ys):
        out = out[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    return out, info


# ------------------------------------------------------------------ plate
def cover(img: Image.Image, size: tuple[int, int]) -> Image.Image:
    w, h = size
    s = max(w / img.width, h / img.height)
    im = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    x0, y0 = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x0, y0, x0 + w, y0 + h))


def water_mask(plate: np.ndarray, horizon: float = 0.3) -> np.ndarray:
    """Heuristic water mask: blue/cyan (pale sky reflections included), smooth, below `horizon`
    (fraction of the height). Distant blue haze can be mistaken for water: for a final frame
    give the water as polygons in the layout instead."""
    h, w = plate.shape[:2]
    hsv = cv2.cvtColor(plate, cv2.COLOR_RGB2HSV)
    hue, sat, val = hsv[..., 0].astype(int), hsv[..., 1].astype(int), hsv[..., 2].astype(int)
    blue = (hue >= 65) & (hue <= 125) & (sat >= 6) & (val >= 40)   # pale sky reflections included
    grey = cv2.cvtColor(plate, cv2.COLOR_RGB2GRAY).astype(np.float32)
    tex = cv2.GaussianBlur(np.abs(cv2.Laplacian(grey, cv2.CV_32F)), (0, 0), 4)
    smooth = tex <= np.percentile(tex, 85)
    m = (blue & smooth).astype(np.uint8)
    m[: int(h * horizon)] = 0                                  # sky / distant haze is not water
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m)
    keep = np.zeros_like(m)
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] > 0.01 * h * w:
            keep[lab == i] = 1
    return keep.astype(bool)


# ---------------------------------------------------------------- effects
def _place(canvas_hw, layer: np.ndarray, x0: int, y0: int) -> tuple[np.ndarray, tuple]:
    """Full-frame float RGBA (0..1) with `layer` at (x0, y0), clipped."""
    H, W = canvas_hw
    full = np.zeros((H, W, 4), np.float32)
    lh, lw = layer.shape[:2]
    ax0, ay0, ax1, ay1 = max(x0, 0), max(y0, 0), min(x0 + lw, W), min(y0 + lh, H)
    if ax1 > ax0 and ay1 > ay0:
        full[ay0:ay1, ax0:ax1] = layer[ay0 - y0:ay1 - y0, ax0 - x0:ax1 - x0].astype(np.float32) / 255.0
    return full, (ax0, ay0, ax1, ay1)


def color_match(fig: np.ndarray, plate_region: np.ndarray, strength: float) -> np.ndarray:
    """Move the figure's Lab mean (and a little of its contrast) toward the plate region."""
    if strength <= 0 or plate_region.size == 0:
        return fig
    a = fig[..., 3] > 128
    if a.sum() < 50:
        return fig
    lab_f = cv2.cvtColor(fig[..., :3], cv2.COLOR_RGB2LAB).astype(np.float32)
    lab_p = cv2.cvtColor(plate_region, cv2.COLOR_RGB2LAB).reshape(-1, 3).astype(np.float32)
    mf, sf = lab_f[a].mean(0), lab_f[a].std(0) + 1e-3
    mp, sp = lab_p.mean(0), lab_p.std(0) + 1e-3
    w_mean = np.array([0.6, 0.35, 0.35]) * strength           # lightness moves more than colour
    w_std = np.array([0.3, 0.1, 0.1]) * strength
    scale = 1 + w_std * (sp / sf - 1)
    target = mf + w_mean * (mp - mf)
    out = (lab_f - mf) * scale + target
    rgb = cv2.cvtColor(np.clip(out, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB)
    return np.dstack([rgb, fig[..., 3]])


def cast_shadow(alpha_full: np.ndarray, anchor: tuple[int, int], light_from: tuple[float, float],
                length: float, contact: str) -> np.ndarray:
    """Shadow intensity 0..1 over the frame: silhouette flattened onto the ground plane."""
    H, W = alpha_full.shape
    ax, ay = anchor
    lx, ly = light_from
    # the shadow falls away from the light, on the ground (flattened vertically)
    dx = -lx / (abs(ly) + 1e-3)
    if contact == "body":
        sy = 0.35
    else:
        sy = length
    M = np.float32([[1, dx * sy, -dx * sy * ay], [0, sy, ay * (1 - sy)]])
    if contact != "body":
        # flip the standing silhouette down onto the ground, pivoting at the contact line
        M = np.float32([[1, -dx * sy, dx * sy * ay], [0, -sy, ay * (1 + sy)]])
    sh = cv2.warpAffine(alpha_full, M, (W, H), flags=cv2.INTER_LINEAR)
    sh = cv2.GaussianBlur(sh, (0, 0), 6) * 0.8
    # contact occlusion: a tight dark core where the figure meets the ground
    occ = np.zeros((H, W), np.float32)
    ys, xs = np.nonzero(alpha_full > 0.5)
    if len(xs):
        x0, x1 = xs.min(), xs.max()
        if contact == "body":
            # along the lowest edge of the lying body
            bottom = np.full(W, -1)
            for x in range(x0, x1 + 1):
                col = np.nonzero(alpha_full[:, x] > 0.5)[0]
                if len(col):
                    bottom[x] = col.max()
            pts = [(x, int(bottom[x])) for x in range(x0, x1 + 1, 4) if bottom[x] >= 0]
            for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
                cv2.line(occ, (xa, ya), (xb, yb), 1.0, 9)
        else:
            cv2.ellipse(occ, (int(ax), int(ay)), (max(6, int((x1 - x0) * 0.32)), max(4, int((x1 - x0) * 0.06))),
                        0, 0, 360, 1.0, -1)
        occ = cv2.GaussianBlur(occ, (0, 0), 5)
    return np.clip(np.maximum(sh, occ * 1.1), 0, 1) * (1 - np.clip(alpha_full, 0, 1))


def reflection(fig_full: np.ndarray, anchor_y: int, water: np.ndarray, height: int, opacity: float = 0.35, seed: int = 0) -> np.ndarray:
    """Mirrored, rippled, fading copy of the figure below its contact line, clipped to water."""
    H, W = water.shape
    ys = np.arange(H)
    src_y = 2 * anchor_y - ys                                   # mirror about the contact line
    valid = (src_y >= 0) & (src_y < H) & (ys >= anchor_y)
    refl = np.zeros_like(fig_full)
    refl[valid] = fig_full[src_y[valid]]
    # ripples: horizontal displacement growing with distance from the contact line
    rng = np.random.default_rng(seed)
    ph = rng.uniform(0, 6.28)
    d = np.clip(ys - anchor_y, 0, None)
    shift = (np.sin(d / 7.0 + ph) * np.minimum(d / 40.0, 1.0) * 4).astype(np.float32)
    mx = np.tile(np.arange(W, dtype=np.float32), (H, 1)) - shift[:, None]
    my = np.tile(ys[:, None].astype(np.float32), (1, W))
    refl = cv2.remap(refl, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    fade = np.clip(1 - d / max(height * 0.9, 1), 0, 1)
    refl[..., 3] *= fade[:, None] * opacity * water
    return refl


def over(dst: np.ndarray, src: np.ndarray) -> np.ndarray:
    a = src[..., 3:4]
    return dst * (1 - a) + src[..., :3] * a


# ------------------------------------------------------------------ main
def compose(layout: dict, base: Path | None = None) -> tuple[Image.Image, dict]:
    base = Path(base or ".")

    def P(p):
        p = Path(p)
        return p if p.is_absolute() else base / p

    W, H = layout.get("size", [1920, 1080])
    plate_img = Image.open(P(layout["plate"])).convert("RGB")
    if layout.get("plate_crop"):
        plate_img = plate_img.crop(tuple(layout["plate_crop"]))
    plate = np.asarray(cover(plate_img, (W, H))).copy()
    light = {"from": [-0.5, -1.0], "shadow_opacity": 0.45, "shadow_length": 0.35, "color_match": 0.35, **layout.get("light", {})}
    wm = layout.get("water", "auto")
    if wm == "auto" or (isinstance(wm, dict) and wm.get("auto")):
        water = water_mask(plate, wm.get("horizon", 0.3) if isinstance(wm, dict) else 0.3)
    elif isinstance(wm, dict) and wm.get("polygons"):
        m = np.zeros((H, W), np.uint8)
        for poly in wm["polygons"]:
            cv2.fillPoly(m, [np.array(poly, np.int32)], 1)
        water = m.astype(bool)
    elif wm:
        water = np.asarray(Image.open(P(wm)).convert("L").resize((W, H))) > 127
    else:
        water = np.zeros((H, W), bool)
    canvas = plate.astype(np.float32) / 255.0
    haze_col = plate[: H // 3].reshape(-1, 3).mean(0) / 255.0
    report = {"size": [W, H], "plate": str(layout["plate"]), "water_fraction": round(float(water.mean()), 3),
              "layers": [], "issues": []}
    issue = report["issues"].append
    alphas = {}
    order = sorted(layout["layers"], key=lambda L: L["anchor"][1])
    for L in order:
        rgba = np.asarray(Image.open(P(L["cut"])).convert("RGBA"))
        rgba, minfo = clean_matte(rgba, tuple(L.get("bg_colour", (200, 200, 200))))
        if L.get("flip"):
            rgba = rgba[:, ::-1]
        h0, w0 = rgba.shape[:2]
        s = (L["height"] / h0) if "height" in L else (L["width"] / w0)
        rgba = np.asarray(Image.fromarray(rgba).resize((max(1, round(w0 * s)), max(1, round(h0 * s))), Image.LANCZOS))
        fh, fw = rgba.shape[:2]
        ax, ay = int(L["anchor"][0]), int(L["anchor"][1])
        contact = L.get("contact", "feet")
        x0 = ax - fw // 2
        y0 = ay - fh if contact == "feet" else ay - fh + int(fh * 0.08)
        # colour match against the plate around the figure
        rx0, ry0 = max(0, x0 - fw // 2), max(0, y0 - fh // 4)
        region = plate[ry0:min(H, y0 + fh + fh // 4), rx0:min(W, x0 + fw + fw // 2)]
        rgba = color_match(rgba, region, light["color_match"])
        fig, box = _place((H, W), rgba, x0, y0)
        a = fig[..., 3]
        # framing: is part of the figure outside the frame?
        cut_px = {"top": y0 < 0, "bottom": y0 + fh > H, "left": x0 < 0, "right": x0 + fw > W}
        for side, c in cut_px.items():
            if c:
                issue({"level": "warn" if side != "top" else "fail", "layer": L["id"],
                       "message": f"figure cut by the {side} frame edge" + (" (head cropped)" if side == "top" and contact == "feet" else "")})
        # ground check
        on_water = bool(water[min(max(ay - 2, 0), H - 1), min(max(ax, 0), W - 1)])
        if contact == "body":
            ys, xs = np.nonzero(a > 0.5)
            low = ys >= ys.max() - max(4, fh // 10) if len(ys) else ys
            on_water = len(ys) > 0 and water[np.clip(ys[low] + 3, 0, H - 1), xs[low]].mean() > 0.5
        if on_water and not L.get("on_water"):
            issue({"level": "fail", "layer": L["id"], "message": "contact point is on water (figure would float); move the anchor onto the bank"})
        # shadow (not on water), reflection (water only)
        sh = cast_shadow(a, (ax, ay), tuple(light["from"]), light["shadow_length"], contact)
        sh *= ~water
        canvas *= (1 - sh[..., None] * light["shadow_opacity"])
        near_water = water[min(ay + 3, H - 1):min(ay + 40, H), max(ax - fw // 2, 0):min(ax + fw // 2, W)].mean() \
            if ay + 3 < H else 0.0
        do_refl = L.get("reflection", "auto")
        do_refl = (near_water > 0.3) if do_refl == "auto" else bool(do_refl)
        if do_refl and water.any():
            r = reflection(fig, ay if contact == "feet" else int(np.nonzero(a > 0.5)[0].max()), water, fh)
            tint = plate.astype(np.float32) / 255.0
            r[..., :3] = r[..., :3] * 0.6 + tint * 0.4
            canvas = over(canvas, r)
        # light wrap: plate light bleeding onto the figure's edge
        edge = np.clip(a - cv2.erode(a, np.ones((7, 7), np.uint8)), 0, 1)
        blur_plate = cv2.GaussianBlur(canvas, (0, 0), 12)
        fig[..., :3] = fig[..., :3] * (1 - 0.35 * edge[..., None]) + blur_plate * (0.35 * edge[..., None])
        # distance haze
        hz = layout.get("haze", 0.15) * float(np.clip(1 - ay / H, 0, 1))
        if hz > 0:
            fig[..., :3] = fig[..., :3] * (1 - hz) + haze_col * hz
        canvas = over(canvas, fig)
        alphas[L["id"]] = a > 0.5
        report["layers"].append({"id": L["id"], "anchor": [ax, ay], "box": [int(v) for v in box], "scale": round(s, 3),
                                 "contact": contact, "on_water": bool(on_water), "reflection": bool(do_refl and water.any()),
                                 "matte": minfo, "haze": round(hz, 3)})
    # overlaps between figures
    ids = list(alphas)
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            inter = (alphas[ids[i]] & alphas[ids[j]]).sum()
            small = min(alphas[ids[i]].sum(), alphas[ids[j]].sum())
            if small and inter / small > 0.05:
                issue({"level": "warn", "layer": f"{ids[i]}+{ids[j]}",
                       "message": f"figures overlap {inter / small:.0%} of the smaller one"})
    if layout.get("grain", 0.02):
        rng = np.random.default_rng(1)
        canvas += rng.standard_normal((H, W, 1)).astype(np.float32) * layout.get("grain", 0.02) * 0.5
    img = Image.fromarray((np.clip(canvas, 0, 1) * 255).astype(np.uint8))
    report["verdict"] = "FAIL" if any(i["level"] == "fail" for i in report["issues"]) else \
        "WARN" if report["issues"] else "PASS"
    return img, report


def main(argv: list[str]) -> None:
    import argparse
    ap = argparse.ArgumentParser(prog="python -m studio compose", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("layout", type=Path)
    ap.add_argument("-o", "--out", type=Path)
    ap.add_argument("--water-mask", type=Path, help="also save the water mask used")
    a = ap.parse_args(argv)
    layout = json.loads(a.layout.read_text(encoding="utf-8"))
    img, rep = compose(layout, a.layout.parent)
    out = a.out or a.layout.with_suffix(".png")
    img.save(out)
    out.with_suffix(".report.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
    for i in rep["issues"]:
        print(f"  {i['level']:4} {i['layer']}: {i['message']}")
    print(f"[compose] {rep['verdict']} -> {out}")
    if a.water_mask:
        plate = np.asarray(cover(Image.open(a.layout.parent / layout['plate']).convert('RGB'), tuple(layout.get('size', [1920, 1080]))))
        Image.fromarray((water_mask(plate) * 255).astype(np.uint8)).save(a.water_mask)
