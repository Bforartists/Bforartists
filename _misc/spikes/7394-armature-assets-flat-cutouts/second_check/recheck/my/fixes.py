# SPDX-License-Identifier: GPL-2.0-or-later
"""The fixes, one by one, on this check's own characters.  RC_CHARS, RV_ADDON set; run.sh - my/fixes.py"""
import os, sys
ME = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(ME)
exec(open(os.path.join(R, "holdout", "measure_rc.py")).read().split("\nrows = []\nfor case in CASES")[0].replace("TAG = ARGS[0]", "TAG=''").replace("ARGS[1]", "'x'"))
from bfa_rigging import adjust_ui as AU
OUT = os.path.join(R, "results"); os.makedirs(os.path.join(OUT, "posed"), exist_ok=True)
def P(*a): print("RES", *a, flush=True)
def load(case):
    open_blend(os.path.join(CHARS, case + ".blend")); return json.load(open(os.path.join(CHARS, case + ".json")))
def spot(T, limb):
    Gi = Matrix(T["G"]).inverted(); polys = {n: (np.array(p, float), d) for n, (p, d) in T["polys"].items()}
    if limb == "spine":
        q = polys[T["torso"]][0]; c = [q.min(0) + (q.max(0) - q.min(0)) * np.array((fx, fz)) for fz in (.5, .7, .3) for fx in (.5, .35, .65)]
        return next(p for p in c if front_piece(polys, p) == T["torso"])
    v = [np.array(((Gi @ Vector(x))[0], (Gi @ Vector(x))[2])) for x in T["joints"][limb].values()]
    c = [a + (b - a) * f for a, b in zip(v, v[1:]) for f in (.5, .3, .7)]
    return next(p for p in c if front_piece(polys, p) in T["own"][limb])
def kind(l): return "spine" if l == "spine" else l[:3]
def go(T, limb, click=(), replace=True, off=(0, 0)):
    p = spot(T, limb); st = drop_at(kind(limb), (p[0] + off[0], p[1] + off[1]), T)
    if st.get("flat") is None: P("  refused", limb, st.get("flat_refused") or st.get("reason")); return None, None
    A.begin_drop(bpy.context, st, defn(PART[kind(limb)])); G = Matrix(T["G"]); n = Vector(T["normal"])
    for name in click:
        q = np.array(T["polys"][name][0]).mean(0); P("  click", name, "->", FU.click(bpy.context, G @ Vector((q[0], 0, q[1])) + n * 20, -n))
    A.ADJ["replace_parents"] = replace
    try: text = A.apply_session(bpy.context); rep = A.ADJ["last_report"]
    finally: A.end_session(bpy.context, quiet=True)
    return rep, text
def armas(): return [o for o in bpy.context.scene.objects if o.type == 'ARMATURE']
def centre(): return {k: v.mean(0) for k, v in points().items()}

P("--- whole characters")
for case in ("k01_knight", "k02_dog", "k03_child", "k04_monster"):
    T = load(case); b = points()
    for limb in ["spine"] + list(T["joints"]):
        try: rep, text = go(T, limb)
        except Exception as ex: P("  ERROR", case, limb, repr(ex)[:150]); A.end_session(quiet=True); continue
    a = points(); mv = max(float(np.linalg.norm(a[k][:, None] - b[k][None], axis=2).min(1).max()) for k in b if len(a[k]) == len(b[k]))
    P(case, "armatures", len(armas()), [c.name for r in armas() for c in r.data.collections_all if "." in c.name or c.name == "Spine"], "rest move mm %.5f" % (mv * 1000))
    rig = armas()[0]
    P("   limbs hang from", {pb.name: pb.parent.name for pb in rig.pose.bones if pb.parent and pb.name.startswith(("SOCK", "fk_upper", "fk_thigh", "limb_root", "leg_root"))})
    loose = [o.name for o in bpy.context.scene.objects if o.type == 'MESH' and not FU.kit_rigs(o)]; P("   pieces without the armature", loose)
    for nm, ax in (("fk_upper_arm.L", 1), ("fk_thigh.L", 1), ("fk_thigh.Front.L", 1)):
        if nm in rig.pose.bones: set_ik(rig, 0.0); turn(rig, nm, 25, T["normal"])
    ch = next((n for n in ("spine_chest", "chest", "ctrl_chest", "chest_ctrl") if n in rig.pose.bones), None)
    if ch: turn(rig, ch, 15, T["normal"])
    c1 = centre(); P("   chest turned 15 degrees: moved mm", {n: round(float(np.linalg.norm(c1[n] - b[n].mean(0))) * 1000) for n in T["head"]}) if ch else None
    bpy.context.view_layer.update(); np.savez(os.path.join(OUT, "posed", case + ".npz"), **points())
    json.dump({p.name: [x for r in rig.matrix_world @ p.matrix for x in r] for p in rig.pose.bones}, open(os.path.join(OUT, "posed", case + ".json"), "w"))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "posed", case + ".blend"), copy=True); P("   posed, chest control", ch)

P("--- head pieces clicked out of the spine")
T = load("k01_knight"); rep, text = go(T, "spine", click=("plume", "visor", "torso", "plume"))
P("  attached", sorted(rep["flat_attach"]["pieces"]) if isinstance(rep["flat_attach"]["pieces"], (list, dict)) else rep["flat_attach"], "|", text, "| without", [o.name for o in bpy.context.scene.objects if o.type == 'MESH' and not FU.kit_rigs(o) and o.name in T["head"]])

P("--- first limb, no spine"); T = load("k02_dog"); rep, text = go(T, "leg.FN"); P("  ", text); rep, text = go(T, "leg.HN"); P("  ", text)
rep, text = go(T, "spine"); P("  ", text, [c.name for r in armas() for c in r.data.collections_all if "." in c.name], "roots", {pb.name: pb.parent.name for pb in armas()[0].pose.bones if pb.parent and pb.name.startswith("fk_thigh")})

P("--- two children holding hands")
T = load("k03_child"); G0 = Matrix(T["G"]); obs = [o for o in bpy.context.scene.objects if o.type == 'MESH']; dx = 1.14
for o in obs:
    c = o.copy(); c.data = o.data.copy(); bpy.context.scene.collection.objects.link(c); c.name = "B_" + o.name; c.matrix_world = Matrix.Translation((dx * .5, 0, 0)) @ o.matrix_world
bpy.context.view_layer.update(); flat.clear()
rigs = {"A": set(), "B": set()}
for limb in ["arm.L", "spine", "arm.R", "leg.L", "leg.R"]:
    for who, off in (("A", 0.0), ("B", dx)):
        try:
            rep, text = go(T, limb, off=(off, 0)); rigs[who].add(rep["armature"])
        except Exception as ex: P("  ERROR", who, limb, repr(ex)[:160]); A.end_session(quiet=True)
P("  armatures", len(armas()), rigs, "A pieces on", sorted({r.name for o in obs for r in FU.kit_rigs(o)}), "B pieces on", sorted({r.name for o in bpy.context.scene.objects if o.name.startswith("B_") for r in FU.kit_rigs(o)}))

P("--- Keep")
T = load("k01_knight"); e = bpy.data.objects.new("Old", None); bpy.context.scene.collection.objects.link(e)
for n in ("L_upper", "L_lower", "L_gaunt"):
    o = bpy.data.objects[n]; m = o.matrix_world.copy(); o.parent = e; o.matrix_world = m
bpy.context.view_layer.update(); p = spot(T, "arm.L"); st = drop_at("arm", p, T); A.begin_drop(bpy.context, st, defn("Part Arm"))
P("  question:", AU.parent_line(), "| n", len(FU.parent_questions())); r = bpy.ops.bfa_rig.adjust_apply(parents='ASK'); P("  Build ->", r, "asking", A.ADJ.get("ask_parent"), "armatures", len(armas()))
r = bpy.ops.bfa_rig.adjust_apply(parents='KEEP'); P("  Keep ->", r, "parents", [bpy.data.objects[n].parent.name for n in ("L_upper", "L_lower", "L_gaunt")])

P("--- saved while adjusting")
T = load("k01_knight"); base = {o.name: (o.parent, [x for r in o.matrix_world for x in r], len(o.modifiers)) for o in bpy.data.objects}; nd = {k: len(getattr(bpy.data, k)) for k in ("objects", "meshes", "armatures", "collections", "texts", "scenes")}
F1 = os.path.join(OUT, "mid.blend"); A.begin_drop(bpy.context, drop_at("arm", spot(T, "arm.L"), T), defn("Part Arm")); FU.click(bpy.context, Vector((.45, -20, .85)), Vector((0, 1, 0)))
P("  active", A.active()); bpy.ops.wm.save_as_mainfile(filepath=F1); P("  after the save still adjusting", A.active()); bpy.ops.wm.open_mainfile(filepath=F1)
now = {o.name: (o.parent, [x for r in o.matrix_world for x in r], len(o.modifiers)) for o in bpy.data.objects}
P("  reopened: active", A.active(), "ADJ", dict(A.ADJ), "objects same", now == base, "data counts same", nd == {k: len(getattr(bpy.data, k)) for k in nd}, "props on scene", [k for k in bpy.context.scene.keys() if "bfa" in k])
A.begin_drop(bpy.context, drop_at("arm", spot(T, "arm.L"), T), defn("Part Arm"))
try: bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "does_not_exist.blend"))
except Exception as ex: pass
P("  opening a missing file while adjusting: still adjusting", A.active())
bpy.ops.wm.read_factory_settings(use_empty=True); P("  New File: active", A.active())

P("--- on and off")
H = lambda: {k: [getattr(f, "__name__", "?") for f in getattr(bpy.app.handlers, k) if getattr(f, "__module__", "").startswith("bfa_rigging")] for k in dir(bpy.app.handlers) if isinstance(getattr(bpy.app.handlers, k), list)}
bfa_rigging.unregister(); N = lambda: {n for n in dir(bpy.types) if "bfa_rig" in n.lower()} | {n for n in dir(bpy.types.WindowManager) if n.startswith("bfa_rig")}
for i in range(2):
    bfa_rigging.register(); on = len(N()); hn = sum(len(v) for v in H().values()); bfa_rigging.unregister(); P("  round", i, "on", on, "handlers", hn, "off", len(N()), "handlers left", {k: v for k, v in H().items() if v})
