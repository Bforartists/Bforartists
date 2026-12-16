# SPDX-License-Identifier: GPL-2.0-or-later
"""Review R-FLOW: the whole-character flow (Spine on the chest, Arm on each shoulder ring, Leg on each hip ring) on a body the builder did not run live
(heavy clothed biped, A-posed male) or did (female, for close-ups). Then a pose: left hand raised forward with IK, right foot lifted (knee bends), the chest
turned. Close-up screenshots of shoulders, hips and knees, front and side; the posed file is saved for headless checks. -- <backend> <tag> <subject>"""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import rv_boot as RV
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
from mathutils import Vector
from bfa_rigging import drop
from m2_common_rv import validate_rv

SUBJ = L.ARGS[2] if len(L.ARGS) > 2 else "heavy"
NAME = {"heavy": "BIPED Heavy", "male": "GEO-body_male_stylized", "female": "GEO-body_female_stylized", "light": "BIPED Light"}[SUBJ]


def wbox(o):
    pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def drop_at(part, p, label):
    yield from L.drag_part(part, p)
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
    yield L.sleep(0.5)
    st = L.state(); t = st.get("tube") or {}
    rec = dict(label=label, kind=st.get("kind"), reason=st.get("reason"), socket=(st["sockets"][st["socket_index"]]["label"] if st.get("socket_index") is not None else None),
               mesh_found=t.get("obj") is not None, length=round(t.get("length", 0.0), 2), seed_reason=st.get("socket_seed_reason"),
               sockets=[(n, [round(c, 3) for c in q], e) for n, q, _k, _s, e in t.get("socket_points", [])])
    L.screenshot("%s_mid" % label)
    yield from L.release_and_wait()
    rec["built"] = drop.LAST_BUILT.get("collection")
    L.OUT.setdefault("drops", []).append(rec)
    L.log("DROP", json.dumps(rec, default=str)[:600])


def test():
    wm = bpy.context.window_manager
    wm.bfa_rig_kit = True
    body = bpy.data.objects[NAME]
    L.deselect_all()
    yield L.sleep(1.0)
    yield from L.frame_on([body], 'FRONT', height_px=450, centre_px=(500, 400))
    lo, hi = wbox(body)
    H = hi.z - lo.z
    cx = (lo.x + hi.x) / 2
    chest = L.view_to_window(Vector((cx, lo.y, lo.z + 0.68 * H)))
    L.screenshot("00_ready")
    yield from drop_at("spine", chest, "01_spine")
    S = {s["bone"]: s for s in drop.find_sockets(bpy.context.scene, "limb_root,leg_root,head_root")}
    L.OUT["sockets"] = {k: [round(c, 3) for c in s["pos"]] for k, s in S.items()}
    for part, fmt in (("arm", "SOCK-shoulder.%s"), ("leg", "SOCK-hip.%s")):
        for side in "LR":
            if fmt % side in S:
                yield from drop_at(part, L.view_to_window(S[fmt % side]["pos"]), "02_%s%s" % (part, side))
    rig = bpy.data.objects.get(NAME + " Rig")
    if rig is None:
        L.check("rig built", False); return
    v = validate_rv(rig)
    L.OUT["validate"] = v
    L.check("five parts and a valid description", sorted(v["parts"]) == ["Arm.L", "Arm.R", "Leg.L", "Leg.R", "Spine"] and not v["errors"], **{k: v[k] for k in ("parts", "errors")})
    L.OUT["objects"] = [(o.name, o.type, o.parent.name if o.parent else None, [m.type for m in o.modifiers]) for o in bpy.data.objects]
    # unposed close-ups
    yield from L.frame_on([body], 'FRONT', height_px=450, centre_px=(500, 400))
    L.screenshot("03_built_front")
    # the pose
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
    sc = H / 1.8

    def move(bn, v):
        p = pb[bn]
        p.location = Vector(p.location) + (p.matrix.to_3x3().inverted() @ rig.matrix_world.to_3x3().inverted() @ (v * sc))
    move("ik_hand.L", Vector((0.0, -0.30, 0.35)))
    move("ik_foot.R", Vector((0.0, -0.25, 0.25)))
    if "spine_1" in pb:
        pb["spine_1"].rotation_mode = 'XYZ'; pb["spine_1"].rotation_euler = (0.25, 0.0, 0.15)
    bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.show_in_front = False                     # look at the mesh, not the bones
    yield L.sleep(0.6)
    yield from L.frame_on([body], 'FRONT', height_px=450, centre_px=(500, 400))
    L.screenshot("04_posed_front")
    yield from L.frame_on([body], 'RIGHT', height_px=450, centre_px=(500, 400))
    L.screenshot("05_posed_side")
    # close-ups: upper body and hips/knees, front
    yield from L.frame_on([body], 'FRONT', height_px=1100, centre_px=(500, 400), focus=Vector((cx, lo.y, lo.z + 0.78 * H)))
    L.screenshot("06_posed_shoulders_closeup")
    yield from L.frame_on([body], 'FRONT', height_px=1100, centre_px=(500, 400), focus=Vector((cx, lo.y, lo.z + 0.40 * H)))
    L.screenshot("07_posed_hips_knees_closeup")
    yield from L.frame_on([body], 'RIGHT', height_px=1100, centre_px=(500, 400), focus=Vector((cx, lo.y, lo.z + 0.40 * H)))
    L.screenshot("08_posed_hips_knees_side")
    out = os.path.join(os.path.dirname(L.W), "tmp", "r_flow_%s_%s.blend" % (SUBJ, L.BACKEND))
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True, copy=True)
    L.OUT["saved"] = os.path.basename(out)
    L.check("no draw handler left", not drop._session_handles)


L.run(test, limit=185.0)
