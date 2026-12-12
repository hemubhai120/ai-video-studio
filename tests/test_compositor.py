"""Compositor + posed-figure helpers: synthetic images only (no model is loaded)."""
import numpy as np
import pytest
from PIL import Image


def plate(path):
    """Upper half grass (green), lower right a blue lake."""
    a = np.zeros((540, 960, 3), np.uint8)
    a[:] = (150, 190, 230)                       # sky
    a[200:] = (70, 140, 50)                      # grass bank
    a[330:, 480:] = (40, 110, 160)               # water
    Image.fromarray(a).save(path)
    return path


def figure(path, grey_patch=True):
    """Standing 'person' (dark red box + head) on the grey generation background, with a grey shadow patch."""
    a = np.zeros((300, 140, 4), np.uint8)
    a[40:290, 30:110] = (140, 30, 30, 255)
    a[5:45, 50:90] = (200, 150, 110, 255)
    if grey_patch:
        a[285:300, 10:130] = (198, 199, 201, 255)     # left-over generation background under the feet
    Image.fromarray(a).save(path)
    return path


def lay(tmp_path, **layer):
    L = {"id": "p", "cut": str(figure(tmp_path / "fig.png")), "anchor": [250, 450], "height": 200, **layer}
    return {"size": [960, 540], "plate": str(plate(tmp_path / "plate.png")), "grain": 0,
            "water": {"polygons": [[[480, 330], [960, 330], [960, 540], [480, 540]]]}, "layers": [L]}


def test_clean_matte_removes_background_residue_and_halo(tmp_path):
    from studio.production.compositor import clean_matte
    rgba = np.asarray(Image.open(figure(tmp_path / "f.png")))
    out, info = clean_matte(rgba)
    assert info["residue_px"] >= 15 * 120 * 0.9                  # the grey patch is gone
    assert out.shape[0] < 300                                     # trimmed to the figure
    semi = (out[..., 3] > 10) & (out[..., 3] < 245)
    rgb = out[..., :3][semi].astype(int)
    grey = (np.abs(rgb - 200).max(axis=1) < 20).mean()
    assert grey < 0.05                                            # no grey halo on the edge


def test_shadow_on_ground_and_clean_report(tmp_path):
    from studio.production.compositor import compose
    L = lay(tmp_path)
    img, rep = compose(L)
    a = np.asarray(img).astype(int)
    base = np.asarray(Image.open(tmp_path / "plate.png")).astype(int)
    # contact shadow darkens the grass right around the feet, but not far away
    near = (base[452:458, 215:285] - a[452:458, 215:285]).mean()
    far = (base[452:458, 20:60] - a[452:458, 20:60]).mean()
    assert near > 8 and abs(far) < 2
    assert rep["verdict"] == "PASS" and rep["layers"][0]["on_water"] is False


def test_figure_on_water_fails_and_reflection(tmp_path):
    from studio.production.compositor import compose
    _, rep = compose(lay(tmp_path, anchor=[700, 450]))
    assert rep["verdict"] == "FAIL" and "on water" in rep["issues"][0]["message"]
    # standing at the water's edge: allowed, and gets a reflection inside the water only
    img, rep = compose(lay(tmp_path, anchor=[560, 328], reflection="auto"))
    assert rep["verdict"] == "PASS" and rep["layers"][0]["reflection"]
    a = np.asarray(img).astype(int)
    base = np.asarray(Image.open(tmp_path / "plate.png")).astype(int)
    below = np.abs(a[340:400, 540:580] - base[340:400, 540:580]).mean()
    assert below > 5                                              # reflection visible in the water


def test_crop_and_overlap_reported(tmp_path):
    from studio.production.compositor import compose
    L = lay(tmp_path, anchor=[250, 150], height=300)              # head above the frame
    _, rep = compose(L)
    assert any(i["level"] == "fail" and "head cropped" in i["message"] for i in rep["issues"])
    L = lay(tmp_path)
    L["layers"].append({**L["layers"][0], "id": "q", "anchor": [270, 452]})
    _, rep = compose(L)
    assert any("overlap" in i["message"] for i in rep["issues"])


def test_auto_water_mask(tmp_path):
    from studio.production.compositor import water_mask
    m = water_mask(np.asarray(Image.open(plate(tmp_path / "p.png"))))
    assert m[400:, 600:].mean() > 0.9 and m[250:320, :400].mean() < 0.05


def test_posed_skeleton_and_face_crop():
    from studio.production import posed
    kp = [(.5, .1), (.5, .2)] + [None] * 16
    im = posed.skeleton(kp, (200, 400))
    a = np.asarray(im)
    assert im.size == (200, 400) and a[80, 100].any()             # neck-nose limb drawn
    assert not a[300, 20].any()
    f = posed.face_crop(Image.new("RGB", (832, 1216), (9, 9, 9)), (.5, .2))
    assert f.size == (512, 512)
    assert {m["licence"].split()[0] for k, m in posed.MODELS.items() if k != "sdxl-unet-config"} <= {"Apache-2.0", "MIT"}


def test_posed_refuses_small_machine(monkeypatch):
    from studio.production import posed
    monkeypatch.setattr(posed, "MIN_TOTAL_RAM_GB", 10 ** 6)
    with pytest.raises(SystemExit, match="cloud only"):
        posed.check_machine()
