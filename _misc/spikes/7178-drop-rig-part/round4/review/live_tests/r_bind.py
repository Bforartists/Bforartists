# SPDX-License-Identifier: GPL-2.0-or-later
"""Review R-BIND: the bind from the proxy against the automatic bind, side by side in one window. A copy of the target mesh stands next to it; the same Arm
(found from the same aim through the add-on's own make_state) is built on each, one with drop.FORCE_BIND = "auto", one with "proxy"; both IK hands are moved
the same way; front and side screenshots of both, and the per-vertex difference of the two posed meshes (mm). -- <backend> <tag> <subject female|sculpt3k>"""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import rv_boot as RV
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
import numpy as np
from mathutils import Vector
from bfa_rigging import drop

SUBJ = L.ARGS[2] if len(L.ARGS) > 2 else "female"
NAME = {"female": "GEO-body_female_stylized", "sculpt3k": "Mirrored skin modifier mesh__0.001"}[SUBJ]


def test():
    wm = bpy.context.window_manager
    wm.bfa_rig_kit = True
    if SUBJ == "sculpt3k":
        wm.bfa_rig_max_radius = 0.3
        bpy.data.objects["Mirrored skin modifier mesh.001__0.001"].hide_set(True)
    a = bpy.data.objects[NAME]
    b = a.copy(); b.data = a.data.copy(); b.name = NAME + " PROXYBIND"
    a.users_collection[0].objects.link(b)
    off = Vector((a.dimensions.x * 1.3 + 0.1, 0, 0))
    b.location = a.location + off
    L.deselect_all()
    bpy.context.view_layer.update()
    yield L.sleep(0.8)
    defn = drop.read_definition_from_file(os.path.join(L.W, "bfa_rigging", "parts.blend"), "Part Arm")
    if SUBJ == "female":
        aim_local = None
        seeds = None
    out = {}
    for obj, mode in ((a, "auto"), (b, "proxy")):
        drop.FORCE_BIND = mode
        if SUBJ == "female":
            # the left upper arm of the A-posed body: the Rigify reference of round 3 (shoulder to elbow midpoint), in the object's frame
            ref = json.load(open(os.path.join(L.W, "blend", "ref_body_female_stylized.json")))
            p = obj.matrix_world @ ((Vector(ref["L"]["shoulder"]) + Vector(ref["L"]["elbow"])) / 2)
        else:
            p = L.arm_seeds(obj, fracs=(0.3,))[0]
        d = Vector((0, 1, 0))
        dg = bpy.context.evaluated_depsgraph_get()
        st = drop.make_state(dg, bpy.context.scene, defn, "arm", p - d * 3.0, d, max_radius=wm.bfa_rig_max_radius)
        t0 = time.perf_counter()
        rep = drop.build_from_state(bpy.context, st, defn)
        out[mode] = dict(kind=st.get("kind"), ms=round((time.perf_counter() - t0) * 1000, 1), bind=(rep.get("bind") or {}).get("mode"), armature=rep["armature"])
        drop._caches.clear()
    drop.FORCE_BIND = None
    L.OUT["builds"] = out
    rigs = [bpy.data.objects[out[m]["armature"]] for m in ("auto", "proxy")]
    for r in rigs:
        r.show_in_front = False
    # the same IK move on both
    for r, obj in zip(rigs, (a, b)):
        bpy.context.view_layer.objects.active = r
        bpy.ops.object.mode_set(mode='POSE')
        pb = r.pose.bones["ik_hand.L"]
        sh = r.matrix_world @ r.data.bones["DEF-upper_arm.L"].head_local
        hd = r.matrix_world @ pb.bone.head_local
        mv = (sh - hd) * 0.4 + Vector((0, -0.35, 0.15)) * (hd - sh).length
        pb.location = pb.matrix.to_3x3().inverted() @ r.matrix_world.to_3x3().inverted() @ mv
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.view_layer.update()
    yield L.sleep(0.6)
    dg = bpy.context.evaluated_depsgraph_get()
    cs = []
    for obj in (a, b):
        ev = obj.evaluated_get(dg); me = ev.to_mesh()
        c = np.array([tuple(obj.matrix_world @ v.co) for v in me.vertices]); ev.to_mesh_clear()
        cs.append(c)
    dd = np.linalg.norm((cs[1] - np.array(tuple(off))) - cs[0], axis=1) * 1000
    L.OUT["posed_difference_mm"] = dict(max=round(float(dd.max()), 1), p99=round(float(np.percentile(dd, 99)), 1), median=round(float(np.median(dd)), 2),
                                        over_10mm=int((dd > 10).sum()), vertices=len(dd))
    L.log("BIND", json.dumps(out), json.dumps(L.OUT["posed_difference_mm"]))
    yield from L.frame_on([a, b], 'FRONT', height_px=500, centre_px=(500, 400))
    L.screenshot("01_posed_front_left_auto_right_proxy")
    if SUBJ == "female":
        yield from L.frame_on([a, b], 'FRONT', height_px=1300, centre_px=(500, 400), focus=(a.matrix_world.translation + b.matrix_world.translation) / 2 + Vector((0, 0, 1.2)))
        L.screenshot("02_posed_shoulders_closeup")
    yield from L.frame_on([a], 'RIGHT', height_px=500, centre_px=(500, 400))
    L.screenshot("03_auto_side")
    yield from L.frame_on([b], 'RIGHT', height_px=500, centre_px=(500, 400))
    L.screenshot("04_proxy_side")
    out_f = os.path.join(os.path.dirname(L.W), "tmp", "r_bind_%s_%s.blend" % (SUBJ, L.BACKEND))
    bpy.ops.wm.save_as_mainfile(filepath=out_f, compress=True, copy=True)


L.run(test, limit=170.0)
