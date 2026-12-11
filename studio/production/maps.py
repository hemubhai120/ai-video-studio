"""Map layers for animated map scenes (HyperFrames templates map-route / map-india).

Natural Earth v5.1.2 (public domain, `python -m studio geo fetch`) -> SVG layers that share one
viewBox, so a template can stack them as <img> layers and animate only transforms/opacity:

  world:  land.svg (+ India highlighted) for a route across oceans
  india:  india.svg (India point-of-view outline), state_<slug>.svg (one highlighted state)

Plus <name>.json with the pixel positions of named points and route polylines in that viewBox.

  python3 -m studio.production.maps world  OUT_DIR --bbox -60,-40,95,45 --width 3200
  python3 -m studio.production.maps india  OUT_DIR --state "Andhra Pradesh" --width 1600
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from studio import config

NE = "library/geo/natural-earth"

# Well-known coordinates (lon, lat) used by HKstories map scenes.
PLACES = {
    "Recife": (-34.909, -8.061), "Lisbon": (-9.147, 38.725), "Cape of Good Hope": (18.474, -34.357),
    "Goa": (73.828, 15.491), "Guntur": (80.437, 16.307), "Vijayawada": (80.628, 16.522),
    "Lasalgaon": (74.233, 20.150), "Nashik": (73.790, 19.997),
    "Mozambique Channel": (41.0, -17.0), "Arabian Sea": (65.0, 12.0), "Mid Atlantic": (-25.0, 10.0),
    "South Atlantic": (-10.0, -28.0), "Cape Verde": (-23.5, 15.0),
}


def _geo(name: str) -> dict:
    p = config.data_root() / NE / name
    if not p.exists():
        raise SystemExit(f"{p} missing — run: python -m studio geo fetch")
    return json.loads(p.read_text(encoding="utf-8"))


class Projection:
    """Equirectangular (plate carrée) with cos(mid-lat) x-scaling, cropped to bbox, `width` px wide."""

    def __init__(self, bbox: tuple[float, float, float, float], width: int):
        self.w0, self.s0, self.e0, self.n0 = bbox
        self.k = math.cos(math.radians((self.s0 + self.n0) / 2))
        self.scale = width / ((self.e0 - self.w0) * self.k)
        self.width = width
        self.height = round((self.n0 - self.s0) * self.scale)

    def __call__(self, lon: float, lat: float) -> tuple[float, float]:
        return ((lon - self.w0) * self.k * self.scale, (self.n0 - lat) * self.scale)


def _rings(geom: dict):
    t, c = geom["type"], geom["coordinates"]
    polys = [c] if t == "Polygon" else c if t == "MultiPolygon" else []
    for poly in polys:
        yield from poly


def _path(features: list[dict], proj: Projection, min_px: float = 1.5) -> str:
    out = []
    for f in features:
        for ring in _rings(f["geometry"]):
            pts, last = [], None
            for lon, lat in ring:
                x, y = proj(lon, lat)
                if last is None or abs(x - last[0]) + abs(y - last[1]) >= min_px:
                    pts.append((x, y))
                    last = (x, y)
            if len(pts) >= 3:
                out.append("M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + "Z")
    return "".join(out)


def _svg(proj: Projection, body: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {proj.width} {proj.height}" '
            f'width="{proj.width}" height="{proj.height}">{body}</svg>\n')


def _write(out: Path, proj: Projection, d: str, fill: str, stroke: str, sw: float) -> None:
    out.write_text(_svg(proj, f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" '
                              f'stroke-linejoin="round" fill-rule="evenodd"/>'), encoding="utf-8")


def _route(names: list[str], proj: Projection, n: int = 60) -> list[list[float]]:
    """A smooth polyline (Catmull-Rom through the named places), `n` points per leg."""
    P = [proj(*PLACES[x]) for x in names]
    P = [P[0]] + P + [P[-1]]
    pts = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for j in range(n):
            t = j / n
            pts.append([round(0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t * t
                                     + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t ** 3), 1) for k in (0, 1)])
    pts.append([round(c, 1) for c in P[-2]])
    return pts


def world(out_dir: Path, bbox=(-82.0, -58.0, 112.0, 78.0), width: int = 3600,
          route: list[str] | None = None, places: list[str] | None = None) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    proj = Projection(bbox, width)
    land = _geo("ne_110m_land.geojson")["features"]
    _write(out_dir / "land.svg", proj, _path(land, proj), "#1f4a4f", "#3f8f8a", 2)
    ind = [f for f in _geo("ne_10m_admin_0_countries_ind.geojson")["features"]
           if f["properties"].get("ADM0_A3") == "IND" or f["properties"].get("adm0_a3") == "IND"]
    _write(out_dir / "india.svg", proj, _path(ind, proj, 1.0), "#ff8a3d", "#ffd2a8", 2.5)
    info = {"width": proj.width, "height": proj.height, "bbox": list(bbox),
            "places": {p: [round(c, 1) for c in proj(*PLACES[p])] for p in (places or [])}}
    if route:
        info["route"] = _route(route, proj)
    (out_dir / "world.json").write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
    return info


def india(out_dir: Path, state: str, bbox=(67.5, 5.5, 98.5, 37.5), width: int = 1600,
          places: list[str] | None = None) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    proj = Projection(bbox, width)
    ind = [f for f in _geo("ne_10m_admin_0_countries_ind.geojson")["features"]
           if f["properties"].get("ADM0_A3") == "IND"]
    if not ind:
        raise SystemExit("India not found in ne_10m_admin_0_countries_ind")
    _write(out_dir / "india.svg", proj, _path(ind, proj, 1.0), "#24414a", "#6fb3b8", 3)
    st = [f for f in _geo("ne_50m_admin_1_states_provinces.geojson")["features"]
          if f["properties"].get("adm0_a3") == "IND" and f["properties"].get("name") == state]
    if not st:
        raise SystemExit(f"state {state!r} not found")
    slug = state.lower().replace(" ", "_")
    _write(out_dir / f"state_{slug}.svg", proj, _path(st, proj, 0.8), "#e8322b", "#ffd0b0", 3)
    xs = [proj(lon, lat) for f in st for ring in _rings(f["geometry"]) for lon, lat in ring]
    box = [min(x for x, _ in xs), min(y for _, y in xs), max(x for x, _ in xs), max(y for _, y in xs)]
    info = {"width": proj.width, "height": proj.height, "bbox": list(bbox), "state": state,
            "state_box": [round(v, 1) for v in box],
            "places": {p: [round(c, 1) for c in proj(*PLACES[p])] for p in (places or [])}}
    (out_dir / "india.json").write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
    return info


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="python -m studio.production.maps", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=["world", "india"])
    ap.add_argument("out", type=Path)
    ap.add_argument("--bbox", help="west,south,east,north")
    ap.add_argument("--width", type=int)
    ap.add_argument("--state", default="Andhra Pradesh")
    ap.add_argument("--route", help="comma-separated place names")
    ap.add_argument("--places", help="comma-separated place names")
    a = ap.parse_args(argv)
    kw = {}
    if a.bbox:
        kw["bbox"] = tuple(float(x) for x in a.bbox.split(","))
    if a.width:
        kw["width"] = a.width
    places = a.places.split(",") if a.places else None
    if a.kind == "world":
        info = world(a.out, route=a.route.split(",") if a.route else None, places=places, **kw)
    else:
        info = india(a.out, a.state, places=places, **kw)
    print(json.dumps({k: v for k, v in info.items() if k != "route"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
