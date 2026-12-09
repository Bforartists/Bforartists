"""Animator poses through the controls, same world moves on any rig described by an adapter.

  bforartists -b --factory-startup <file> --python pose_probe.py -- <adapter.json> <out.json>

Positions in rig space (metres). Every pose is reached along a path of 10 steps from rest so pops/flips
on the way are seen. Output per pose: evaluated mesh vertices, deform-bone heads/tails, knee/elbow distance
from the pole plane, mesh floor penetration, worst edge shortening, volume change, largest per-step jump.
"""
import bpy, sys, os, json, math, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rr import R, knee_metrics, edge_ratio, volume
from mathutils import Vector, Matrix, Quaternion

argv = sys.argv[sys.argv.index("--") + 1:]
AD = json.load(open(argv[0]))
OUT = argv[1]
r = R(AD["armature"])
C = AD["ctrl"]
MESH = AD["mesh"]
LM_BONES = {"hip": "DEF-thigh", "knee": "DEF-shin", "ankle": "DEF-foot", "ball": "DEF-toe",
            "shoulder": "DEF-upper_arm", "elbow": "DEF-forearm", "wrist": "DEF-hand"}


def bn(base, side):
    return base + AD.get("sfx", {}).get(side, "." + side)


def lm(name):
    """rest landmark, e.g. 'knee.L' -> rest head of DEF-shin.L; 'hips' -> DEF-spine head (own: spine_1)"""
    if name == "hips":
        return Vector(AD["hips"])
    base, side = name.split(".")
    return r.bones[bn(LM_BONES[base], side)].head_local.copy()


def mirror_ops(ops):
    out = []
    for o in ops:
        o = json.loads(json.dumps(o))
        for k in ("ctrl", "pivot", "base", "side"):
            if k in o and isinstance(o[k], str):
                o[k] = o[k].replace(".L", ".#").replace(".R", ".L").replace(".#", ".R")
                if k == "side":
                    o[k] = {"L": "R", "R": "L"}[o[k]]
        if "off" in o:
            o["off"][0] = -o["off"][0]
        if "rot" in o and o["rot"]:
            ax = o["rot"][0]
            o["rot"][0] = [ax[0], -ax[1], -ax[2]]
        if o.get("op") == "bank":
            o["deg"] = -o["deg"]     # world rotation about Y mirrors to the opposite sign
        out.append(o)
    return out


DEFS = [b.name for b in r.bones if b.use_deform]
mo = bpy.data.objects[MESH]
EDGES = [tuple(e.vertices) for e in mo.data.edges]
POLYS = [tuple(p.vertices) for p in mo.data.polygons]


def settle(mode="ik"):
    r.reset()
    r.apply_settings(AD["settings"])
    if mode == "fk":
        r.apply_settings(AD["settings_fk"])


def roll_sign(side):
    """+1 if a positive local X rotation of the roll control lifts the heel"""
    settle()
    a0 = r.head(bn("DEF-foot", side)).z
    r.local_rot(C["roll." + side], 0, 20)
    r.upd()
    a1 = r.head(bn("DEF-foot", side)).z
    settle()
    return 1 if a1 > a0 else -1


SIGN = {s: roll_sign(s) for s in ("L", "R") if ("roll." + s) in C}


def apply_ops(ops, t, mode="ik"):
    settle(mode)
    order = sorted(ops, key=lambda o: 0 if o.get("ctrl", "") == "torso" else 1)
    for o in order:
        op = o["op"]
        if op == "move":
            piv = lm(o["pivot"]) if o.get("pivot") else None
            if piv is not None and o.get("pivot_follows_torso"):
                piv = piv
            rot = [o["rot"][0], o["rot"][1] * t] if o.get("rot") else None
            r.move(C[o["ctrl"]], [x * t for x in o.get("off", [0, 0, 0])], rot, piv)
        elif op == "to":
            # head of the control goes to rest landmark + off (absolute target), interpolated from where it is
            if o.get("rot"):
                r.move(C[o["ctrl"]], (0, 0, 0), [o["rot"][0], o["rot"][1] * t])
            r.upd()
            cur = r.head(C[o["ctrl"]])
            tgt = lm(o["base"]) + Vector(o["off"])
            r.move(C[o["ctrl"]], list((tgt - cur) * t))
        elif op == "roll":
            r.local_rot(C["roll." + o["side"]], 0, SIGN[o["side"]] * o["deg"] * t)
            r.upd()
        elif op == "bank":
            spec = AD["bank"]
            n = spec["ctrl"].replace("{S}", o["side"])
            if spec["how"] == "local":
                r.local_rot(n, spec["axis"], spec["sign"] * o["deg"] * t, add=True)
                r.upd()
            else:  # world rotation about +Y through the control's head
                r.move(n, (0, 0, 0), [(0, 1, 0), o["deg"] * t])
        elif op == "fkrot":
            r.local_rot(C[o["ctrl"]], o["axis"], o["deg"] * t, add=True)
            r.upd()
    r.upd()


def bones_state():
    return {n: (tuple(r.head(n)), tuple(r.tail(n))) for n in DEFS}


def limb_metrics():
    out = {}
    for s in ("L", "R"):
        for nm, (a, b, c, pole) in (("leg", ("DEF-thigh", "DEF-shin", "DEF-foot", "pole_leg")),
                                    ("arm", ("DEF-upper_arm", "DEF-forearm", "DEF-hand", "pole_arm"))):
            if "%s.%s" % (pole, s) not in C:
                continue
            off, ang, pa = knee_metrics(r, bn(a, s), bn(b, s), bn(c, s), C["%s.%s" % (pole, s)])
            out["%s.%s" % (nm, s)] = {"off_plane_mm": None if off is None else round(off, 2),
                                     "angle_from_pole_deg": None if ang is None else round(ang, 2),
                                     "pole_to_limb_axis_deg": None if pa is None else round(pa, 1),
                                     "reach": round((r.head(bn(c, s)) - r.head(bn(a, s))).length /
                                                    ((r.bones[bn(a, s)].head_local - r.bones[bn(b, s)].head_local).length +
                                                     (r.bones[bn(b, s)].head_local - r.bones[bn(c, s)].head_local).length), 3)}
    return out


settle()
REST = r.mesh_verts(MESH)
VOL0 = volume(REST, POLYS)
FOOT = [i for i, v in enumerate(REST) if v[2] < 0.12]
res = {"adapter": os.path.basename(argv[0]), "roll_sign": SIGN, "rest_volume_m3": VOL0, "poses": {}}

POSES = json.load(open(AD["poses"]))
plist = []
for name, spec in POSES["poses"].items():
    plist.append((name, spec))
    if spec.get("mirror"):
        plist.append((name + "__mirrored", dict(spec, ops=mirror_ops(spec["ops"]))))

for name, spec in plist:
    steps = spec.get("steps", 10)
    prev_b = None
    prev_v = None
    jumps = []
    vjumps = []
    for k in range(0, steps + 1):
        t = k / steps
        apply_ops(spec["ops"], t, spec.get("mode", "ik"))
        b = bones_state()
        v = r.mesh_verts(MESH)
        if prev_b is not None:
            j = max(((Vector(b[n][i]) - Vector(prev_b[n][i])).length, n) for n in DEFS for i in (0, 1))
            jumps.append((j[0] * 1000, j[1]))
            vj = max(((Vector(v[i]) - Vector(prev_v[i])).length, i) for i in range(len(v)))
            vjumps.append((vj[0] * 1000, vj[1]))
        prev_b, prev_v = b, v
    js = [x[0] for x in jumps]
    med = statistics.median(js) if js else 0
    worst = max(jumps) if jumps else (0, None)
    er = edge_ratio(REST, v, EDGES)
    row = {
        "limbs": limb_metrics(),
        "max_bone_step_mm": round(worst[0], 2), "max_bone_step_bone": worst[1],
        "bone_steps": [[round(x[0], 1), x[1]] for x in jumps],
        "median_bone_step_mm": round(med, 2),
        "step_ratio_max_over_median": round(worst[0] / med, 2) if med > 1e-6 else None,
        "max_vertex_step_mm": round(max(vjumps)[0], 2) if vjumps else 0, "max_vertex_step_index": max(vjumps)[1] if vjumps else None,
        "floor_min_z_mm": round(min(v[i][2] for i in FOOT) * 1000, 2) if FOOT else None,
        "min_edge_ratio": round(er[0], 3), "min_edge_ratio_edge": er[1],
        "volume_change_pct": round((volume(v, POLYS) / VOL0 - 1) * 100, 2),
        "verts": [[round(c, 5) for c in x] for x in v],
        "bones": {n: [[round(c, 5) for c in b[n][0]], [round(c, 5) for c in b[n][1]]] for n in DEFS},
    }
    res["poses"][name] = row
    print("POSE", name, "step max/med", row["max_bone_step_mm"], row["median_bone_step_mm"], "floor", row["floor_min_z_mm"],
          "edge", row["min_edge_ratio"], "vol", row["volume_change_pct"],
          {k: (v_["off_plane_mm"], v_["angle_from_pole_deg"]) for k, v_ in row["limbs"].items()})

# twist sweeps
res["sweeps"] = {}


def nearest(pt):
    return min(range(len(REST)), key=lambda i: (Vector(REST[i]) - Vector(pt)).length)


for name, spec in POSES.get("sweeps", {}).items():
    spec = dict(spec, rings={k: nearest(p) for k, p in spec["rings"].items()})
    rows = []
    for deg in range(spec["from"], spec["to"] + 1, spec["step"]):
        apply_ops(spec["base_ops"], 1.0, spec.get("mode", "ik"))
        # axis: posed elbow->wrist (or knee->ankle) after the base pose
        a, b = spec["axis_bones"]
        r.upd()
        if spec["kind"] == "ik":
            ax = (r.head(b) - r.head(a)).normalized()
            r.move(C[spec["ctrl"]], (0, 0, 0), [tuple(ax), deg], r.head(b))
        else:
            r.local_rot(C[spec["ctrl"]], spec["axis"], deg, add=True)
            r.upd()
        r.upd()
        v = r.mesh_verts(MESH)
        A, B = r.head(a), r.head(b)
        axv = (B - A).normalized()
        ref = (r.head(spec["ref_bone"]) - A) if spec.get("ref_bone") else Vector(spec["ref_vec"])
        ref = (ref - axv * ref.dot(axv)).normalized()
        ref2 = axv.cross(ref)
        rings = {}
        for frac, idx in spec["rings"].items():
            p = Vector(v[idx]) - A
            p = p - axv * p.dot(axv)
            rings[frac] = math.degrees(math.atan2(p.dot(ref2), p.dot(ref)))
        rows.append({"deg": deg, "rings": rings, "verts": v})
    # per step: change of ring angles, largest vertex jump
    out = []
    for i, row in enumerate(rows):
        d = {"deg": row["deg"], "ring_angle_deg": {k: round(x, 1) for k, x in row["rings"].items()}}
        if i:
            d["ring_step_deg"] = {k: round(((row["rings"][k] - rows[i - 1]["rings"][k] + 180) % 360) - 180, 1) for k in row["rings"]}
            d["max_vertex_step_mm"] = round(max((Vector(row["verts"][j]) - Vector(rows[i - 1]["verts"][j])).length
                                                for j in range(len(row["verts"]))) * 1000, 1)
        out.append(d)
    res["sweeps"][name] = {"ring_vertices": spec["rings"], "rows": out}
    print("SWEEP", name, [(d["deg"], d.get("max_vertex_step_mm"), d.get("ring_step_deg")) for d in out])

json.dump(res, open(OUT, "w"))
print("POSE_PROBE DONE", OUT)
