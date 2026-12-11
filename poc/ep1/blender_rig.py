"""Blender bone rig for a cut-out character (runs INSIDE Blender, headless).

  blender -b --factory-startup -P poc/ep1/blender_rig.py -- job.json

job.json (written by rig_anim.py):
  {"texture": ".../krishna.png", "size": [w, h],            # cut-out texture and its size in px
   "parts": {name: {"poly": [[x,y],...], "pivot": [x,y], "parent": name|null, "blend": px, "z": order}},
   "torso": {"pivot": [x,y], "line": y, "band": px},          # region above `line` bends at the waist
   "cells": [name|null, ...],                                 # optional region per CELL (refined)
   "margin": [left, right, top, bottom] px, "scale": render px per texture px, "samples": n,
   "frames": [{bone: degrees, ...}, ...],                     # + = counter-clockwise on screen
   "out": "dir/"}                                              # writes dir/0001.png ... (RGBA)

How it works: the cut-out is a grid mesh (one quad per CELL px) with the texture mapped 1:1. Faces are
split from the body along each limb's outline except near its joint, so a limb can swing away from the
torso without dragging it; vertices are weighted to their limb bone with a smooth blend of `blend` px
around the joint (shoulder, elbow, hip, waist), which gives real bends instead of rigid cut lines.
Bones point at the camera, so a rotation about a bone's own Y axis is a rotation in the picture plane.
Unlit (emission) material, orthographic camera, Cycles on CPU, transparent film, Standard view transform
(colours stay as painted). Frames identical to the previous one are copied, not re-rendered.
"""
import json
import math
import shutil
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

CELL = 4          # px per grid cell
PX = 0.01         # Blender units per texture px


def point_in_poly(x, y, poly):
    inside = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-9) + xi:
            inside = not inside
        j = i
    return inside


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def region_of(x, y, parts):
    # forearms are listed after upper arms; the last matching polygon wins
    r = None
    for name, p in parts.items():
        if point_in_poly(x, y, p["poly"]):
            r = name
    return r


def build(job):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    w, h = job["size"]
    parts = job["parts"]
    torso = job.get("torso")
    sc = bpy.context.scene

    # ---------- mesh: grid, faces tagged by region, split along limb outlines ----------
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    nx, ny = w // CELL, h // CELL
    cells = job.get("cells")          # optional per-cell region (row-major, ny x nx), from rig_anim.py
    verts = {}
    for j in range(ny + 1):
        for i in range(nx + 1):
            x, y = min(i * CELL, w), min(j * CELL, h)
            verts[i, j] = bm.verts.new((x * PX, -y * PX, 0))
    bm.verts.ensure_lookup_table()
    tag = {}
    for j in range(ny):
        for i in range(nx):
            cx, cy = (i + .5) * CELL, (j + .5) * CELL
            f = bm.faces.new([verts[i, j], verts[i + 1, j], verts[i + 1, j + 1], verts[i, j + 1]])
            for loop in f.loops:
                co = loop.vert.co
                loop[uv].uv = (co.x / PX / w, 1 + co.y / PX / h)
            tag[f] = cells[j * nx + i] if cells else region_of(cx, cy, parts)
    # split edges between different regions, except near the child's joint (keeps shoulders etc. joined)
    split = []
    for e in bm.edges:
        fs = e.link_faces
        if len(fs) != 2:
            continue
        a, b = tag[fs[0]], tag[fs[1]]
        if a == b:
            continue
        mid = (e.verts[0].co + e.verts[1].co) / 2 / PX
        mx, my = mid.x, -mid.y
        joined = False
        for r in (a, b):
            if r is None:
                continue
            p = parts[r]
            other = b if r == a else a
            if other == p["parent"] or (other is None and p["parent"] is None):
                px, py = p["pivot"]
                if math.hypot(mx - px, my - py) < p.get("joint", 40):
                    joined = True
        if not joined:
            split.append(e)
    bmesh.ops.split_edges(bm, edges=split)
    # per-vertex region from its faces (after the split each vertex belongs to one side)
    vreg = {}
    for f in bm.faces:
        for v in f.verts:
            vreg.setdefault(v.index if False else v, set()).add(tag[f])
    me = bpy.data.meshes.new("cut")
    bm.verts.index_update()
    regmap = {v.index: s for v, s in vreg.items()}
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("cut", me)
    sc.collection.objects.link(ob)

    # ---------- armature ----------
    arm = bpy.data.armatures.new("rig")
    ao = bpy.data.objects.new("rig", arm)
    sc.collection.objects.link(ao)
    bpy.context.view_layer.objects.active = ao
    bpy.ops.object.mode_set(mode="EDIT")

    def mk(name, x, y, parent=None):
        b = arm.edit_bones.new(name)
        b.head = (x * PX, -y * PX, 0)
        b.tail = (x * PX, -y * PX, 0.2)       # points at the camera
        b.roll = 0
        if parent:
            b.parent = arm.edit_bones[parent]
        return b
    mk("root", w / 2, h * .6)
    if torso:
        mk("torso", *torso["pivot"], parent="root")
    order = list(parts)
    for name in order:
        p = parts[name]
        par = p["parent"] or (("torso" if torso and p["pivot"][1] < torso["line"] else "root"))
        p["_parent_bone"] = par
        mk(name, *p["pivot"], parent=par)
    bpy.ops.object.mode_set(mode="OBJECT")

    # ---------- weights ----------
    groups = {n: ob.vertex_groups.new(name=n) for n in ["root"] + (["torso"] if torso else []) + order}
    for v in me.vertices:
        x, y = v.co.x / PX, -v.co.y / PX
        regs = regmap.get(v.index, {None})
        r = None
        for cand in regs:
            if cand is not None:
                r = cand
        wts = {}
        if r is None:
            if torso:
                t = smooth((torso["line"] + torso["band"] - y) / (2 * torso["band"]))
                wts = {"torso": t, "root": 1 - t}
            else:
                wts = {"root": 1.0}
        else:
            p = parts[r]
            d = math.hypot(x - p["pivot"][0], y - p["pivot"][1])
            t = smooth(d / p.get("blend", 30))
            par = p["_parent_bone"]
            wts = {r: t, par: 1 - t}
            z = p.get("z", 1)
            v.co.z = z * 0.002
        for g, wv in wts.items():
            if wv > 1e-4:
                groups[g].add([v.index], wv, "REPLACE")
    ob.parent = ao
    mod = ob.modifiers.new("arm", "ARMATURE")
    mod.object = ao

    # ---------- material ----------
    mat = bpy.data.materials.new("cut")
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(job["texture"])
    tex.image.colorspace_settings.name = "sRGB"
    tex.interpolation = "Cubic"
    tex.extension = "CLIP"
    em = nt.nodes.new("ShaderNodeEmission")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    outn = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(tex.outputs["Color"], em.inputs["Color"])
    nt.links.new(tex.outputs["Alpha"], mix.inputs["Fac"])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], outn.inputs["Surface"])
    me.materials.append(mat)

    # ---------- camera / render ----------
    ml, mr, mt, mb = job["margin"]
    cw, ch = w + ml + mr, h + mt + mb
    cam = bpy.data.cameras.new("cam")
    cam.type = "ORTHO"
    cam.ortho_scale = max(cw, ch) * PX
    co = bpy.data.objects.new("cam", cam)
    co.location = ((-ml + (w + mr)) / 2 * PX, -((-mt + (h + mb)) / 2) * PX, 10)
    sc.collection.objects.link(co)
    sc.camera = co
    s = job["scale"]
    sc.render.resolution_x = int(round(cw * s / 2)) * 2
    sc.render.resolution_y = int(round(ch * s / 2)) * 2
    sc.render.resolution_percentage = 100
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = job.get("samples", 8)
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 0
    sc.cycles.transparent_max_bounces = 4
    sc.cycles.seed = 0
    sc.render.film_transparent = True
    sc.render.filter_size = 1.0
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.color_depth = "8"
    sc.render.threads_mode = "FIXED"
    sc.render.threads = job.get("threads", 4)
    return ao


def main():
    job = json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text())
    ao = build(job)
    out = Path(job["out"])
    out.mkdir(parents=True, exist_ok=True)
    bones = ao.pose.bones
    for b in bones:
        b.rotation_mode = "XYZ"
    prev, prev_path = None, None
    sc = bpy.context.scene
    for k, pose in enumerate(job["frames"], 1):
        path = out / f"{k:04d}.png"
        key = json.dumps(pose, sort_keys=True)
        if key == prev and prev_path:
            shutil.copyfile(prev_path, path)
            continue
        for b in bones:
            b.rotation_euler = (0, math.radians(pose.get(b.name, 0.0)), 0)
        sc.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        prev, prev_path = key, path
    print(f"[rig] {len(job['frames'])} frames -> {out}")


main()
