#!/usr/bin/env python3
"""2D cut-out puppet rig for Ep1 (no new model, no install: numpy + OpenCV).

A full-body turnaround view (plain grey background) is cut out, then arm / forearm / leg / foot
pieces are separated along hand-placed polygons and rotated about joint pivots. The body keeps a hole
where a limb was: it shows the plate behind, which is correct for a cut-out. Parts are drawn with their
parent's transform (shoulder -> elbow), so a pose is just a dict of joint angles in degrees.

  python3 poc/ep1/puppet.py      # writes a pose contact sheet for checking
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))

import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from studio import config  # noqa: E402

PD = config.project_dir("ep1-jambavan-krishna")
CH = PD / "characters"

# Rigs: coordinates in the CROPPED sheet view (crop box given). Parts: name -> (polygon, pivot, parent).
RIGS = {
    "krishna": {
        "src": CH / "krishna" / "sheet_s11.png", "crop": (0, 0, 335, 768),
        "parts": {
            "armL": ([(48, 192), (112, 196), (110, 300), (52, 300)], (84, 212), None),
            "foreL": ([(45, 298), (112, 298), (104, 425), (44, 425)], (78, 305), "armL"),
            "armR": ([(222, 196), (280, 194), (282, 300), (226, 300)], (244, 212), None),
            "foreR": ([(224, 298), (284, 298), (280, 415), (230, 415)], (254, 305), "armR"),
            "footL": ([(90, 672), (165, 672), (165, 768), (90, 768)], (130, 680), None),
            "footR": ([(165, 672), (240, 672), (240, 768), (165, 768)], (195, 680), None),
        },
        # colour grade toward the chosen master (blue-black skin instead of the sheet's grey-blue)
        "grade": "krishna",
    },
    "jambavan": {
        "src": CH / "jambavan" / "sheet_s22.png", "crop": (0, 0, 410, 768),
        "parts": {
            "armL": ([(36, 180), (128, 182), (130, 322), (38, 322)], (82, 205), None),
            "foreL": ([(34, 318), (132, 318), (125, 475), (50, 475)], (80, 325), "armL"),
            "armR": ([(312, 182), (404, 180), (406, 322), (318, 322)], (356, 205), None),
            "foreR": ([(312, 318), (410, 318), (395, 475), (325, 475)], (360, 325), "armR"),
            "legL": ([(92, 560), (205, 560), (205, 768), (88, 768)], (155, 565), None),
            "legR": ([(235, 560), (352, 560), (356, 768), (235, 768)], (290, 565), None),
        },
        "grade": None,
    },
}


def _cutout(src: Path, crop: tuple) -> np.ndarray:
    import pose_layer
    img = Image.open(src).convert("RGB").crop(crop)
    tmp = PD / "test67" / "work" / f"rig_{src.parent.name}_{src.stem}.png"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    img.save(tmp)
    a = pose_layer.matte(tmp, mode="plain").astype(np.float32) / 255
    return np.dstack([np.asarray(img, np.float32) / 255, a])


def _grade_krishna(rgba: np.ndarray) -> np.ndarray:
    rgb = rgba[..., :3]
    hsv = cv2.cvtColor((rgb * 255).astype(np.uint8), cv2.COLOR_RGB2HSV).astype(np.float32)
    skin = (hsv[..., 0] > 95) & (hsv[..., 0] < 135) & (hsv[..., 1] < 110) & (hsv[..., 2] > 60)
    k = cv2.GaussianBlur(skin.astype(np.float32), (0, 0), 1.5)[..., None]
    target = rgb * np.array([.42, .46, .62], np.float32)          # deep blue-black like master_s12
    out = rgba.copy()
    out[..., :3] = rgb * (1 - k) + target * k
    return out


class Puppet:
    def __init__(self, name: str, scale: float = 1.0):
        r = RIGS[name]
        base = _cutout(r["src"], r["crop"])
        if r["grade"] == "krishna":
            base = _grade_krishna(base)
        if scale != 1.0:
            base = cv2.resize(base, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        h, w = base.shape[:2]
        self.pad = int(max(w, h) * .45)
        P = self.pad
        self.size = (w + 2 * P, h + 2 * P)
        canvas = np.zeros((h + 2 * P, w + 2 * P, 4), np.float32)
        canvas[P:P + h, P:P + w] = base
        self.body = canvas.copy()
        self.parts = {}
        for pname, (poly, piv, parent) in r["parts"].items():
            pts = (np.array(poly, np.float32) * scale + P).astype(np.int32)
            m = np.zeros(canvas.shape[:2], np.float32)
            cv2.fillPoly(m, [pts], 1.0)
            m = cv2.GaussianBlur(m, (0, 0), 1.0)
            layer = canvas.copy()
            layer[..., 3] *= m
            self.body[..., 3] *= (1 - m)
            self.parts[pname] = {"layer": layer, "pivot": (piv[0] * scale + P, piv[1] * scale + P), "parent": parent}
        self.order = list(self.parts)

    def _matrix(self, pname: str, pose: dict) -> np.ndarray:
        p = self.parts[pname]
        M = np.vstack([cv2.getRotationMatrix2D(p["pivot"], pose.get(pname, 0.0), 1.0), [0, 0, 1]])
        if p["parent"]:
            M = self._matrix(p["parent"], pose) @ M
        return M

    def render(self, pose: dict | None = None, back: tuple = ()) -> np.ndarray:
        """RGBA canvas for a pose (angles in degrees, + = counter-clockwise on screen).
        Parts listed in `back` are drawn behind the body."""
        pose = pose or {}
        W, H = self.size
        out = np.zeros((H, W, 4), np.float32)

        def comp(layer):
            a = layer[..., 3:4]
            out[..., :3] = out[..., :3] * (1 - a) + layer[..., :3] * a
            out[..., 3:4] = out[..., 3:4] + a * (1 - out[..., 3:4])
        lift = pose.get("lift", {})
        for pname in [p for p in self.order if p in back]:
            comp(self._warp(pname, pose, lift))
        comp(self.body)
        for pname in [p for p in self.order if p not in back]:
            comp(self._warp(pname, pose, lift))
        return out

    def _warp(self, pname, pose, lift):
        M = self._matrix(pname, pose)
        dy = lift.get(pname, 0.0)
        M = M.copy()
        M[1, 2] -= dy
        return cv2.warpAffine(self.parts[pname]["layer"], M[:2], self.size, flags=cv2.INTER_LINEAR,
                              borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))


def walk_pose(t: float, period: float = .9, amp: float = 1.0, rig: str = "krishna") -> tuple[dict, float]:
    """Walk cycle: arms swing opposite to the legs/feet; returns (pose, vertical bob in canvas px)."""
    ph = 2 * math.pi * t / period
    s = math.sin(ph)
    pose = {"armL": 12 * s * amp, "foreL": 6 * s * amp, "armR": 12 * s * amp, "foreR": -6 * s * amp}
    if rig == "krishna":
        pose["lift"] = {"footL": max(0.0, s) * 14 * amp, "footR": max(0.0, -s) * 14 * amp}
    else:
        pose["legL"], pose["legR"] = -9 * s * amp, 9 * s * amp
    return pose, abs(math.cos(ph)) * 8 * amp


def _check() -> None:
    tiles = []
    for name, poses in (("krishna", [{}, walk_pose(.2)[0], walk_pose(.65)[0], {"armR": 110, "foreR": 40},
                                     {"armL": -120, "foreL": -30}, {"armL": -80, "foreL": -60, "armR": 80, "foreR": 60}]),
                        ("jambavan", [{}, walk_pose(.2, rig="jambavan")[0], {"armL": -100, "foreL": -20},
                                      {"armR": 140, "foreR": 30}, {"armL": -150, "armR": 150}])):
        pup = Puppet(name)
        for pose in poses:
            c = pup.render(pose)
            rgb = c[..., :3] * c[..., 3:] + np.array([.9, .2, .9]) * (1 - c[..., 3:])
            im = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8))
            im.thumbnail((300, 500))
            tiles.append(im)
    W = Image.new("RGB", (300 * len(tiles), 500), (30, 30, 30))
    for i, t in enumerate(tiles):
        W.paste(t, (i * 300, 0))
    out = PD / "test67" / "puppet_check.jpg"
    W.save(out, quality=88)
    print(out)


if __name__ == "__main__":
    _check()
