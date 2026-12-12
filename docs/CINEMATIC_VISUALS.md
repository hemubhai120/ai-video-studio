# Cinematic visuals — posed figures (ControlNet + IP-Adapter) and the layered compositor

Phase 3 of the cinematic workflow. Characters keep their **approved reference designs**;
poses come from a drawn skeleton; the scene is assembled from an empty background plate
and cut-out figures by the compositor. Generation is **cloud only** (refused below 14 GB RAM;
the 8 GB laptop never generates images).

## Posed figures (`studio/production/posed.py`)

| part | model | licence |
|---|---|---|
| base | segmind/SSD-1B | Apache-2.0 |
| pose | xinsir/controlnet-openpose-sdxl-1.0 (OpenPose COCO-18 skeleton drawn from keypoints) | Apache-2.0 |
| identity: costume / look | h94/IP-Adapter `ip-adapter-plus_sdxl_vit-h` ← approved cut-out, hand items removed | Apache-2.0 |
| identity: face | h94/IP-Adapter `ip-adapter-plus-face_sdxl_vit-h` ← face crop of the approved master | Apache-2.0 |
| image encoder | h94/IP-Adapter `models/image_encoder` (OpenCLIP ViT-H-14) | MIT |

* The adapters are trained for SDXL. SSD-1B keeps SDXL's attention-layer names for its 68
  layers, so `ssd1b_state()` maps the adapter weights by layer name (it stops on an unknown name
  instead of guessing).
* RAM: the image encoder runs first (`encode_refs`) and is freed; then SSD-1B + ControlNet +
  adapters (~10–12 GB). CPU: about 3–4 min per 1024 px figure.
* Figures are generated on plain grey, then cut out (matte) for the compositor.
* Identity transfer is approximate: compare every figure with the approved sheet.

## Compositor (`studio/production/compositor.py`, `python -m studio compose layout.json`)

Takes a layout (plate, water, light, layers with a ground **anchor**) and produces a frame plus a
report. Per layer: matte clean-up (removes left-over grey generation background, erodes/feathers,
de-contaminates edge colour → no halo), partial colour/brightness match to the plate, cast
shadow from the light direction + contact occlusion (`contact: feet` or `body` for lying
figures), reflection clipped to the water at the water's edge, light wrap, distance haze; far
figures first.

Checks (report `issues`, verdict PASS/WARN/FAIL): contact point on water (fail unless
`on_water`), head cropped by the frame (fail) or other frame edges (warn), figures overlapping
(warn). Water: `{"polygons": [...]}` (recommended for final frames), a mask file, or `"auto"`
(heuristic; distant blue haze can be mistaken for water — use `horizon`).

Tests: `tests/test_compositor.py` (synthetic images; no model loaded).
