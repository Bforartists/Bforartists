# SPDX-License-Identifier: GPL-2.0-or-later
"""D (headless, #7382 fix round): where the time goes when a rig builds. Arm, Leg and Spine on the light biped and on the densest full body, the Arm on the densest mesh (a
sculpted arm) and a wizard-saved 48-bone leg on the light biped; each dropped in Armature Edit Mode through the release path, 5 runs, the file opened again and every cache
cleared before each run, median per stage (time.perf_counter). Stage times are exclusive (a mode switch inside another stage counts as mode switch only). Measurement only:
the add-on is not changed; the stages are marked from outside by wrapping its functions."""
import sys, os, json, time, statistics, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *
import numpy as np
import bpy
import w_rigs
from bfa_rigging import drop, build, refit, entry, attach, contract, limb, wizard as Z, partedit as P

RUNS = 5
T = collections.defaultdict(float)
STACK = []
FLAG = dict(builder=False, bones_done=False)


def enter(name):
    now = time.perf_counter()
    if STACK:
        T[STACK[-1][0]] += now - STACK[-1][1]
    STACK.append([name, now])


def leave():
    now = time.perf_counter()
    name, t = STACK.pop()
    T[name] += now - t
    if STACK:
        STACK[-1][1] = now


def change(name):
    """the current stage goes on under another name"""
    now = time.perf_counter()
    T[STACK[-1][0]] += now - STACK[-1][1]
    STACK[-1] = [name, now]


def wrap(mod, fn, stage):
    real = getattr(mod, fn)

    def f(*a, **k):
        enter(stage)
        try:
            return real(*a, **k)
        finally:
            leave()
    setattr(mod, fn, f)


class Proxy:
    def __init__(self, real, **over):
        self._real = real
        self.__dict__.update(over)

    def __getattr__(self, n):
        return getattr(self._real, n)


def mode_set(*a, **k):
    if STACK and STACK[-1][0] == "create bones":
        change("pose, constraints, drivers")
    enter("mode switches")
    try:
        return bpy.ops.object.mode_set(*a, **k)
    finally:
        leave()
        if FLAG["builder"] and not FLAG["bones_done"] and k.get("mode") == 'EDIT':
            FLAG["bones_done"] = True
            change("create bones")


PB = Proxy(bpy, ops=Proxy(bpy.ops, object=Proxy(bpy.ops.object, mode_set=mode_set)))
for m in (drop, build, refit, entry, attach):
    m.bpy = PB


def builder(mod, fn):
    real = getattr(mod, fn)

    def f(*a, **k):
        FLAG.update(builder=True, bones_done=False)
        enter("fit")          # until the first switch to Edit Mode: the object, the fit of every bone
        try:
            return real(*a, **k)
        finally:
            leave()
            FLAG["builder"] = False
    setattr(mod, fn, f)


real_wd = build.write_description


def write_description(*a, **k):
    if STACK and STACK[-1][0] == "pose, constraints, drivers":
        change("rig description, other")
    return real_wd(*a, **k)


build.write_description = write_description
builder(build, "build_part")
builder(refit, "build_armature_part")
wrap(drop, "get_cache", "read mesh")
wrap(drop, "make_state", "find limb")
wrap(drop, "prepare_build", "bind preparation")
wrap(build, "fit_poles", "fit")
wrap(refit, "fit_poles", "fit")
for fn in ("bind_mesh", "bind_via_proxy", "finalize_weights"):
    wrap(build, fn, "mesh binding, weights")
wrap(attach, "set_envelopes", "rig description, other")

STAGES = ["read asset file", "read mesh", "find limb", "bind preparation", "fit", "create bones", "pose, constraints, drivers", "mode switches", "mesh binding, weights",
          "rig description, other", "first evaluation", "undo push"]
ASSET_FILE = os.path.join(W, "bfa_rigging", "parts.blend")


def make_wizard_leg():
    """a wizard-saved asset: the 48-bone leg cut from Rigify, answered with its true joints, saved to a folder of its own"""
    rig, truth, tpl, n = w_rigs.open_rig("leg")
    Z.begin(bpy.context, rig)
    Z.set_template(tpl, n)
    for i, t in enumerate(truth):
        o = Z.places()
        Z.set_joint(i, *o[min(range(len(o)), key=lambda q: (o[q][2] - Vector(t)).length)][:2])
    Z.WZ["step"] = Z.steps().index("name")
    Z.WZ["name"] = "Wizard Leg"
    ok, msgs = Z.save(bpy.context)
    assert ok, msgs
    out = os.path.join(W, "tmp", "d_lib")
    bpy.context.window_manager.bfa_rig_library_folder = out
    ok, path = P.save_to_library(bpy.context, overwrite=True)
    assert ok, path
    if P.PE.get("active"):
        P.end_session(quiet=True)
    return path, "Wizard Leg"


def clear_caches():
    for n in ("_caches", "_guess_memo", "_defs", "_hl_cache", "_skin_memo"):
        d = getattr(drop, n, None)
        if hasattr(d, "clear"):
            d.clear()


def point_for(subject, body, variant):
    R = refs(subject, body)
    if subject == "female" and variant != "arm":          # its reference file holds the arm joints only: a point on the thigh, and one on the trunk
        return body.matrix_world @ (Vector((0.085, 0.0, 0.62)) if variant == "leg" else Vector((0.0, 0.0, 1.05)))
    if variant == "arm":
        return (R["L"]["shoulder"] + R["L"]["elbow"]) / 2
    if variant == "leg":
        return (R["L"]["hip"] + R["L"]["knee"]) / 2
    pel = (R["L"]["hip"] + R["R"]["hip"]) / 2
    neck = (R["L"]["shoulder"] + R["R"]["shoulder"]) / 2
    return pel * 0.35 + neck * 0.65


def one(blend, subject, objname, variant, asset_path, asset_name):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", blend))
    bpy.context.preferences.edit.use_global_undo = True
    body = bpy.data.objects[objname] if objname else max((o for o in bpy.data.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
    nverts = len(body.data.vertices)
    bpy.ops.bfa_rig.armature_assets_add()
    bpy.ops.ed.undo_push(message="before the drop")
    clear_caches()
    if subject:
        pt = point_for(subject, body, variant)
        view = HV.MatView("front", body.matrix_world @ Vector((0, 0, 0.9)), False)
        allowed = None
    else:
        co = np.array([body.matrix_world @ v.co for v in body.data.vertices])
        u, s, vt = np.linalg.svd(co[::max(1, len(co) // 6000)] - co.mean(0), full_matrices=False)
        order = np.argsort((co - co.mean(0)) @ vt[0])
        pt = Vector(co[order[len(co) // 2]])
        view = HV.MatView("front", pt, True)
        allowed = {body.name}
    o, d = view.ray_at(view.project(pt))
    T.clear()
    t_all = time.perf_counter()
    enter("read asset file")
    defn = drop.read_definition_from_file(asset_path, asset_name)
    leave()
    dg = bpy.context.evaluated_depsgraph_get()
    kw = dict(allowed=allowed) if allowed else dict(sockets=[])
    st = drop.make_state(dg, bpy.context.scene, defn, variant, o, d, **kw)
    assert st["kind"] == "ok", (blend, variant, st.get("reason"))
    st["attach"] = None
    drop.prepare_build(bpy.context, st)
    enter("rig description, other")          # what build_from_state does itself (bookkeeping, envelopes, selection)
    rep = drop.build_from_state(bpy.context, st, defn)
    leave()
    enter("first evaluation")
    bpy.context.view_layer.update()
    leave()
    enter("undo push")
    r = bpy.ops.ed.undo_push(message="drop")
    leave()
    total = time.perf_counter() - t_all
    info = dict(vertices=nverts, bones=len(rep["bones"]), builder=defn.get("builder") or "recipe", needs_adjust=bool(st.get("needs_adjust")),
                bind=(rep.get("bind") or {}).get("mode"), undo=sorted(r), mode=bpy.context.mode)
    return dict(T), total, info


bfa_rigging.register()
wiz = make_wizard_leg()
CASES = []
for blend, subject, obj, label in (("mesh__biped_light.blend", "light", "BIPED Light", "light biped"), ("mesh__body_female_stylized.blend", "female", "GEO-body_female_stylized", "dense body")):
    for v, a in (("arm", "Part Arm"), ("leg", "Part Leg"), ("spine", "Part Spine")):
        CASES.append(("%s, %s" % (v.title(), label), blend, subject, obj, v, ASSET_FILE, a))
CASES.append(("Arm, sculpted arm", "Arm-Sculpt-CC0.blend", None, None, "arm", ASSET_FILE, "Part Arm"))
CASES.append(("Wizard leg, light biped", "mesh__biped_light.blend", "light", "BIPED Light", "leg", wiz[0], wiz[1]))
out = {}
only = args()
for label, *c in CASES:
    if only and label not in only:
        continue
    runs = []
    try:
        for i in range(RUNS):
            runs.append(one(*c))
    except Exception as ex:
        import traceback
        traceback.print_exc()
        print("D FAILED", label, ex)
        continue
    med_ = {s: round(1000 * statistics.median(r[0].get(s, 0.0) for r in runs), 1) for s in STAGES}
    totals = [1000 * r[1] for r in runs]
    out[label] = dict(runs=RUNS, stages_ms=med_, total_ms=round(statistics.median(totals), 1), total_min=round(min(totals), 1), total_max=round(max(totals), 1), **runs[-1][2])
    print("D", label, json.dumps(out[label]))
write_json("d_time%s.json" % ("_rest" if only else ""), out)
