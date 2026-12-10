import json, sys, math
F = json.load(open(sys.argv[1])); T = json.load(open(sys.argv[2]))
def ov(a, b):  # rect overlap area
    if not a or not b: return 0
    x = max(0, min(a[0]+a[2], b[0]+b[2]) - max(a[0], b[0])); y = max(0, min(a[1]+a[3], b[1]+b[3]) - max(a[1], b[1])); return x*y
def circ_ell(c, e):  # gap between bubble circle and face ellipse (negative = overlap), sampled on the ellipse
    cx, cy, r = c[0]+c[2]/2, c[1]+c[3]/2, c[2]/2; ex, ey, ax, by = e[0]+e[2]/2, e[1]+e[3]/2, e[2]/2, e[3]/2
    return min(math.hypot(ex+ax*math.cos(k/90*math.pi)-cx, ey+by*math.sin(k/90*math.pi)-cy) - r for k in range(180))
print("== 1. close-up vs face (every frame where the close-up is visible)")
vis = [f for f in F if f["bubOp"] > .05]
gaps = [(circ_ell(f["bub"], f["face"]), f["t"]) for f in vis]
g = min(gaps); print(f"   frames with close-up: {len(vis)}; min gap close-up edge -> face {g[0]:.0f} px at {g[1]:.2f} s; frames overlapping the face: {sum(1 for x,_ in gaps if x < 0)}")
lab = [(f["t"]) for f in vis for l in f["labs"] if ov(l, f["bub"]) > 0]
print(f"   frames where the close-up touches a label: {len(lab)}")
lf = [f["t"] for f in F for l in f["labs"] if ov(l, f["face"]) > 0]
print(f"   frames where a label covers the face: {len(lf)}")
print("== 2. arm movement: every interval in which an arm moves, and the action driving it")
L = ["lTip","lFan","lThumb","lShock","lPoint","lChin","lWipe","lBrow","browX","wipeX","lStop"]; Rk = ["rR","show","toward","rToMouth","lift","tilt"]
def intervals(keys):
    mv = [any(abs(F[i]["S"][k]-F[i-1]["S"][k]) > 1e-3 for k in keys) for i in range(1, len(F))]
    out, s = [], None
    for i, m in enumerate(mv + [False]):
        if m and s is None: s = i
        if not m and s is not None: out.append((F[s]["t"], F[i]["t"])); s = None
    return out
acts = T["actions"]
arm_acts = {"pick","toward","bite","grab","show","drink","brow","wipe","thumb","point","think","fan","stop"}
for x in acts:   # generic tweens that drive an arm count as arm actions
    if x["do"] == "tw" and set(x.get("v", {})) & set(L + ["rR","show","toward","rToMouth","lift","tilt"]): x["do"] = "tw(" + ",".join(x["v"]) + ")"; arm_acts.add(x["do"])
for side, keys in (("left", L), ("right", Rk)):
    for a, b in intervals(keys):
        prev = [x for x in acts if x["do"] in arm_acts and x["t"] - .6 <= a]
        near = [f'{prev[-1]["do"]}@{prev[-1]["t"]}'] if prev and a <= prev[-1]["t"] + prev[-1].get("dur", 1.2) + 1.3 else []
        print(f"   {side:5s} arm moves {a:5.2f}-{b:5.2f} s  <- {', '.join(near) or 'NO ACTION (unplanned movement!)'}")
print("== 3. drinking: glass rim to mouth while the glass is at the mouth; liquid level")
for which, rim, lvl, hold in (("water","rimW","lvlW","holdW"), ("milk","rimM","lvlM","holdM")):
    at = [f for f in F if f["S"][hold] > .5 and f["S"]["rToMouth"] > .97]
    d = [math.dist(f[rim], f["mouth"]) for f in at]
    lv = [f["S"][lvl] for f in F]
    mono = all(lv[i] <= lv[i-1] + 1e-9 for i in range(1, len(lv)))
    tilt = max(f["S"]["tilt"] for f in at) if at else 0
    print(f"   {which}: at mouth {at[0]['t']:.2f}-{at[-1]['t']:.2f} s ({len(at)} frames); rim-mouth distance {min(d):.0f}-{max(d):.0f} px; max tilt {tilt:.2f}; level {lv[0]:.2f} -> {lv[-1]:.2f}, never rises: {mono}")
print("== 4. bite: chilli tip at the mouth on the chomp")
ch = [a for a in acts if a["do"] == "bite"][0]["t"]
f = min(F, key=lambda f: abs(f["t"]-ch)); print(f"   at {f['t']:.2f} s tip-to-mouth {math.dist(f['chTip'], f['mouth']):.0f} px (bitten end after the chomp: {math.dist(min(F,key=lambda f:abs(f['t']-ch-.1))['chBite'], f['mouth']):.0f} px)")
hold = [f["t"] for f in F if f["S"]["holdChilli"] > .5]; print(f"   chilli in hand {hold[0]:.2f}-{hold[-1]:.2f} s; toward camera peak scale at", max(F, key=lambda f: f['S']['toward'])['t'])
print("== 5. timing source of every action")
for a in acts:
    if a["do"].startswith(("label","unlabel")): continue
    print(f"   {a['t']:6.2f} {a['do']:12s} {a.get('src','?')}")
