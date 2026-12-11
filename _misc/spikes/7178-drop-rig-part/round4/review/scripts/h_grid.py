# SPDX-License-Identifier: GPL-2.0-or-later
"""Review, headless (no GPU): the finder with the review's own grid on one body, against the Rigify rig of the same body from the master split files.
  1. Spine: aims (belly, chest, upper chest) x (centre, left, right of the midline) x views (front, 35 deg left, 35 deg right): found, socket errors.
  2. Leg without a spine: aims thigh, shin, foot x side x views (front, 35 deg toward the side, side): found, side right, hip/knee/ankle errors, and whether
     the knee and ankle lie BETWEEN the legs (within 35 % of the hip half-distance from the midline).
  3. The spine is built (from the front chest aim); the leg grid again (the rig exists: socket attach and the crotch limit).
  4. Arm grid (upper arm, forearm x side x views) without a spine: errors against the Rigify shoulder/elbow/wrist.
Every drop is the add-on's own make_state with a parallel ray (origin 3 m before the aim point, through it).
-- args: <subject light|heavy|female|male> <out json>"""
import bpy, sys, os, json, math, time
import numpy as np
from mathutils import Vector, Matrix
HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.join(os.path.dirname(HERE), "work")
sys.path.insert(0, W)
sys.dont_write_bytecode = True
ARGS = sys.argv[sys.argv.index("--") + 1:]
SUBJ, OUT = ARGS[0], ARGS[1]
import bfa_rigging
from bfa_rigging import drop, limb
BODY = {"light": "BIPED Light", "heavy": "BIPED Heavy", "female": "GEO-body_female_stylized", "male": "GEO-body_male_stylized"}[SUBJ]
RIGF = {"light": "biped_light", "heavy": "biped_heavy", "female": "body_female_stylized", "male": "body_male_stylized"}[SUBJ]
body = bpy.data.objects[BODY]
scene = bpy.context.scene
# ---------------------------------------------------------------- reference from the Rigify rig of the same body
path = os.path.join(r"" + os.environ.get("RIG_TESTFILES", ".") + "\rigs", "rigify__%s.blend" % RIGF)
with bpy.data.libraries.load(path, link=False) as (src, dst):
    dst.objects = [n for n in src.objects if n.startswith("RIG ") or n == "RGF " + BODY]
rigobj = [o for o in dst.objects if o is not None and o.type == 'ARMATURE'][0]
rmesh = [o for o in dst.objects if o is not None and o.type == 'MESH'][0]
n = len(body.data.vertices)
a = np.empty(n * 3, np.float32); body.data.vertices.foreach_get("co", a)
b = np.empty(n * 3, np.float32); rmesh.data.vertices.foreach_get("co", b)
local_diff = float(np.abs(a - b).max())
T = body.matrix_world @ rmesh.matrix_world.inverted()
RB = rigobj.data.bones


def rp(bone, end="head"):
    bb = RB[bone]
    return T @ (rigobj.matrix_world @ (bb.head_local if end == "head" else bb.tail_local))


REF = {}
for s in "LR":
    REF[s] = dict(hip=rp("DEF-thigh." + s), knee=rp("DEF-shin." + s), ankle=rp("DEF-foot." + s), toe=rp("DEF-toe." + s, "tail"),
                  shoulder=rp("DEF-upper_arm." + s), elbow=rp("DEF-forearm." + s), wrist=rp("DEF-hand." + s))
REF["neck"] = rp("DEF-spine.004") if "DEF-spine.004" in RB else rp("DEF-spine.003", "tail")
REF["pelvis"] = rp("DEF-spine")
for o in list(dst.objects):
    if o is not None:
        d = o.data
        bpy.data.objects.remove(o)
mid_x = (REF["L"]["hip"].x + REF["R"]["hip"].x) / 2
half = abs(REF["L"]["hip"].x - REF["R"]["hip"].x) / 2
parts_path = os.path.join(W, "bfa_rigging", "parts.blend")
DEF = {k: drop.read_definition_from_file(parts_path, "Part " + k.capitalize()) for k in ("arm", "leg", "spine")}
dg = bpy.context.evaluated_depsgraph_get()


def view_dir(name, side_sign=1.0):
    if name == "front":
        return Vector((0, 1, 0))
    if name == "left35":
        return Vector((-math.sin(math.radians(35)), math.cos(math.radians(35)), 0))
    if name == "right35":
        return Vector((math.sin(math.radians(35)), math.cos(math.radians(35)), 0))
    if name == "side":
        return Vector((-side_sign, 0, 0))                 # from the character's own side, looking in
    raise KeyError(name)


def drop_at(part, aim, d, variant=None):
    defn = DEF[part]
    v = variant or defn["default"]
    o = aim - d * 3.0
    t0 = time.perf_counter()
    st = drop.make_state(dg, scene, defn, v, o, d, max_radius=0.12)
    return st, (time.perf_counter() - t0) * 1000.0


def jpos(st, name):
    t = st.get("tube") or {}
    for nm, p, _s in t.get("joints", []):
        if nm == name:
            return Vector(p)
    return None


res = dict(subject=SUBJ, local_vertex_diff=local_diff, ref={s: {k: [round(c, 3) for c in v] for k, v in REF[s].items()} for s in "LR"})
# ---------------------------------------------------------------- 1. spine grid
sp = []
zs = {"belly": 0.25, "chest": 0.6, "upper_chest": 0.8}
for an, fz in zs.items():
    for xo in (0.0, -0.45, 0.45):
        for vn in ("front", "left35", "right35"):
            aim = REF["pelvis"].lerp(REF["neck"], fz) + Vector((xo * half * 2.0, 0, 0))
            st, ms = drop_at("spine", aim, view_dir(vn))
            t = st.get("tube") or {}
            rec = dict(aim=an, x=xo, view=vn, kind=st.get("kind"), reason=st.get("reason", "")[:80], ms=round(ms, 1))
            if st.get("kind") == "ok":
                sk = {nm: Vector(p) for nm, p, _k, _s, _e in t.get("socket_points", [])}
                est = [nm for nm, _p, _k, _s, e in t.get("socket_points", []) if e]
                rec["err"] = {"hip_L": round((sk["hip_L"] - REF["L"]["hip"]).length * 1000, 1), "hip_R": round((sk["hip_R"] - REF["R"]["hip"]).length * 1000, 1),
                              "shoulder_L": round((sk["shoulder_L"] - REF["L"]["shoulder"]).length * 1000, 1), "shoulder_R": round((sk["shoulder_R"] - REF["R"]["shoulder"]).length * 1000, 1),
                              "neck": round((sk["neck"] - REF["neck"]).length * 1000, 1)}
                rec["estimated"] = est
            sp.append(rec)


def med(xs):
    xs = sorted(x for x in xs if x is not None)
    return round(xs[len(xs) // 2], 1) if xs else None


ok = [r for r in sp if r["kind"] == "ok"]
res["spine"] = dict(n=len(sp), found=len(ok), median_err={k: med([r["err"][k] for r in ok]) for k in ("hip_L", "hip_R", "shoulder_L", "shoulder_R", "neck")},
                    max_err={k: max([r["err"][k] for r in ok] or [None]) for k in ("hip_L", "hip_R", "shoulder_L", "shoulder_R", "neck")},
                    refusals=sorted(set(r["reason"] for r in sp if r["kind"] != "ok")), drops=sp)


# ---------------------------------------------------------------- 2./3. leg grid
def leg_grid(tag):
    out = []
    for s, sg in (("L", 1.0), ("R", -1.0)):
        R = REF[s]
        aims = {"thigh": R["hip"].lerp(R["knee"], 0.5), "shin": R["knee"].lerp(R["ankle"], 0.5), "foot": R["ankle"].lerp(R["toe"], 0.4) + Vector((0, 0, 0.02))}
        for an, aim in aims.items():
            for vn in ("front", "left35" if s == "L" else "right35", "side"):
                st, ms = drop_at("leg", aim, view_dir(vn, sg))
                rec = dict(side=s, aim=an, view=vn, kind=st.get("kind"), reason=st.get("reason", "")[:70], ms=round(ms, 1),
                           socket=(st["sockets"][st["socket_index"]]["bone"] if st.get("socket_index") is not None else None))
                if st.get("kind") == "ok":
                    hip, knee, ankle = jpos(st, "hip"), jpos(st, "knee"), jpos(st, "ankle")
                    other = REF["R" if s == "L" else "L"]
                    rec["err"] = dict(hip=round((hip - R["hip"]).length * 1000, 1), knee=round((knee - R["knee"]).length * 1000, 1), ankle=round((ankle - R["ankle"]).length * 1000, 1))
                    rec["wrong_side"] = (hip - other["hip"]).length < (hip - R["hip"]).length
                    rec["between_legs"] = abs(knee.x - mid_x) < 0.35 * half and abs(ankle.x - mid_x) < 0.35 * half
                    rec["is_arm"] = hip.z > REF["L"]["shoulder"].z - 0.15
                out.append(rec)
    okk = [r for r in out if r["kind"] == "ok"]
    summ = dict(n=len(out), found=len(okk), wrong_side=sum(r["wrong_side"] for r in okk), between_legs=sum(r["between_legs"] for r in okk), arm_instead=sum(r["is_arm"] for r in okk),
                median_err={k: med([r["err"][k] for r in okk]) for k in ("hip", "knee", "ankle")},
                by_aim={an: dict(n=sum(1 for r in out if r["aim"] == an), found=sum(1 for r in okk if r["aim"] == an),
                                 between_legs=sum(1 for r in okk if r["aim"] == an and r["between_legs"]),
                                 knee_med=med([r["err"]["knee"] for r in okk if r["aim"] == an])) for an in ("thigh", "shin", "foot")},
                refusals=sorted(set(r["reason"] for r in out if r["kind"] != "ok")))
    res["leg_" + tag] = dict(summary=summ, drops=out)


leg_grid("no_spine")
# ---------------------------------------------------------------- 4. arm grid (no rig yet)
ar = []
for s, sg in (("L", 1.0), ("R", -1.0)):
    R = REF[s]
    for an, aim in (("upper_arm", R["shoulder"].lerp(R["elbow"], 0.5)), ("forearm", R["elbow"].lerp(R["wrist"], 0.5))):
        for vn in ("front", "left35" if s == "L" else "right35", "side"):
            st, ms = drop_at("arm", aim, view_dir(vn, sg))
            rec = dict(side=s, aim=an, view=vn, kind=st.get("kind"), reason=st.get("reason", "")[:70], ms=round(ms, 1))
            if st.get("kind") == "ok":
                rec["err"] = dict(shoulder=round((jpos(st, "shoulder") - R["shoulder"]).length * 1000, 1), elbow=round((jpos(st, "elbow") - R["elbow"]).length * 1000, 1),
                                  wrist=round((jpos(st, "wrist") - R["wrist"]).length * 1000, 1))
            ar.append(rec)
oka = [r for r in ar if r["kind"] == "ok"]
res["arm"] = dict(n=len(ar), found=len(oka), median_err={k: med([r["err"][k] for r in oka]) for k in ("shoulder", "elbow", "wrist")},
                  refusals=sorted(set(r["reason"] for r in ar if r["kind"] != "ok")), drops=ar)
# ---------------------------------------------------------------- build the spine (front chest aim), then the leg grid again
st, ms = drop_at("spine", REF["pelvis"].lerp(REF["neck"], 0.6), view_dir("front"))
built = None
if st.get("kind") == "ok":
    prev = bpy.context.view_layer.objects.active
    rep = drop.build_from_state(bpy.context, st, DEF["spine"])
    built = rep["armature"]
    drop._caches.clear()
    dg = bpy.context.evaluated_depsgraph_get()
res["spine_built"] = built
if built:
    leg_grid("with_spine")
json.dump(res, open(OUT, "w"), indent=1, default=str)
print("GRID", SUBJ, "local_diff", local_diff)
print("SPINE", json.dumps({k: res["spine"][k] for k in ("n", "found", "median_err", "max_err", "refusals")}))
for tag in ("leg_no_spine", "leg_with_spine"):
    if tag in res:
        print(tag.upper(), json.dumps(res[tag]["summary"]))
print("ARM", json.dumps({k: res["arm"][k] for k in ("n", "found", "median_err", "refusals")}))
