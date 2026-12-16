# SPDX-License-Identifier: GPL-2.0-or-later
"""N6 / N7 (round 4): the whole character by dropping parts. A bare body: drag Spine to the torso (sockets appear at the shoulders, hips and neck), drag Arm to each shoulder
ring, drag Leg to each hip ring. One armature, five parts, the mesh deforms when each control is posed. -- <backend> <tag> <subject light|apose>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
from mathutils import Vector
from bfa_rigging import drop
from m2_common import validate

SUBJ = L.ARGS[2] if len(L.ARGS) > 2 else "light"
NAMES = {"light": ("BIPED Light", "ref_light.json"), "apose": ("GEO-body_female_stylized", "ref_body_female_stylized.json")}


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    name, refn = NAMES[SUBJ]
    body = bpy.data.objects[name]
    ref = json.load(open(os.path.join(L.W, "blend", refn)))
    J = {s: {k: body.matrix_world @ Vector(v) for k, v in ref[s].items() if v} for s in "LR"}
    L.set_selected([body])
    yield from L.frame_on([body], 'FRONT', height_px=430)
    chest = (J["L"]["shoulder"] + J["R"]["shoulder"]) / 2 - Vector((0, 0, 0.18))
    pchest = L.view_to_window(chest)
    L.OUT["chest_px"] = pchest
    p_ready = L.screenshot("00_ready")
    steps = []

    def finish_step(label, expect_part):
        yield from []

    # ---------------------------------------------------------------- the spine
    yield from L.drag_part("spine", pchest)
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
    yield L.sleep(0.5)
    st = L.state(); t = st.get("tube") or {}
    p_mid = L.screenshot("01_spine_mid_drag")
    L.OUT["spine_state"] = dict(kind=st.get("kind"), reason=st.get("reason"), length=round(t.get("length", 0.0), 2), sockets=[(n, [round(c, 3) for c in p], e) for n, p, _k, _s, e in t.get("socket_points", [])])
    L.check("spine: a trunk is found under the cursor", st.get("kind") == "ok" and t.get("finder") == "trunk", kind=st.get("kind"), reason=st.get("reason"))
    g0, g1 = L.green_count(p_ready), L.green_count(p_mid)
    L.check("spine: the trunk is painted green (mid-drag screenshot)", g1 - g0 > 300, green_ready=g0, green_mid=g1)
    ring = lambda path: L.colour_count(path, (140, 217, 255), (140, 150, 860, 670), tol=30)
    L.check("spine: the planned socket rings are drawn (light blue ring pixels)", ring(p_mid) - ring(p_ready) > 20, ring_ready=ring(p_ready), ring_mid=ring(p_mid))
    yield from L.release_and_wait()
    rig = bpy.data.objects.get(body.name + " Rig")
    L.check("spine: the armature was built", rig is not None)
    L.screenshot("02_spine_built")
    if rig is None:
        return
    socks = {s["bone"]: s for s in drop.find_sockets(bpy.context.scene, "limb_root,leg_root,head_root")}
    L.OUT["sockets_after_spine"] = {k: [round(c, 3) for c in s["pos"]] for k, s in socks.items()}
    L.check("spine: five sockets exist (shoulders, hips, neck)", len(socks) == 5, sockets=sorted(socks))
    # ---------------------------------------------------------------- arms and legs
    for part, variant, kind, sock_fmt in (("arm", "arm", "Arm", "SOCK-shoulder.%s"), ("leg", "leg", "Leg", "SOCK-hip.%s")):
        for side in "LR":
            sb = sock_fmt % side
            s = socks[sb]
            px = L.view_to_window(s["pos"])
            yield from L.drag_part(part, px)
            yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
            yield L.sleep(0.5)
            st = L.state(); t = st.get("tube") or {}
            lab = "%s.%s" % (part, side)
            L.OUT["state_" + lab] = dict(kind=st.get("kind"), reason=st.get("reason"), socket=(st["sockets"][st["socket_index"]]["label"] if st.get("socket_index") is not None else None),
                                         finder=t.get("finder"), mesh_found=(t.get("obj") is not None), length=round(t.get("length", 0.0), 2), seed_reason=st.get("socket_seed_reason"))
            pm = L.screenshot("%s_mid_%s" % ({"arm.L": "03", "arm.R": "04", "leg.L": "05", "leg.R": "06"}[lab], lab.replace(".", "_")))
            L.check("%s: the hot socket is %s and the part is built from the mesh under it" % (lab, sb), st.get("kind") == "ok" and st.get("socket_index") is not None
                    and st["sockets"][st["socket_index"]]["bone"] == sb and t.get("obj") is not None, **L.OUT["state_" + lab])
            yield from L.release_and_wait()
            L.screenshot("%s_built_%s" % ({"arm.L": "03", "arm.R": "04", "leg.L": "05", "leg.R": "06"}[lab], lab.replace(".", "_")) + "b")
    # ---------------------------------------------------------------- the result
    rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    L.check("one armature", len(rigs) == 1, armatures=[o.name for o in rigs])
    v = validate(rig)
    L.OUT["validate"] = dict(parts=v["parts"], errors=v["errors"], controls=v["controls"], bones=len(rig.data.bones))
    L.check("five parts: spine, two arms, two legs", sorted(v["parts"]) == ["Arm.L", "Arm.R", "Leg.L", "Leg.R", "Spine"], parts=v["parts"])
    L.check("the rig description is valid (no errors)", not v["errors"], errors=v["errors"])
    probes = {}
    for side in "LR":
        probes["ik_hand." + side] = L.pose_probe(body, rig, "ik_hand." + side, ["DEF-upper_arm." + side, "DEF-forearm." + side, "DEF-hand." + side], move=Vector((0.0, -0.15, 0.15)))
        probes["ik_foot." + side] = L.pose_probe(body, rig, "ik_foot." + side, ["DEF-thigh." + side, "DEF-shin." + side, "DEF-foot." + side], move=Vector((0.0, -0.15, 0.12)))
    probes["spine_1"] = L.pose_probe(body, rig, "spine_1", ["spine_1", "spine_2", "spine_chest"], rot=(0.35, 0.0, 0.0), near=0.12, far=0.5, legs_below_z=0.7)
    L.OUT["pose_probes"] = probes
    for k, p in probes.items():
        if k == "spine_1":
            L.check("pose spine_1: vertices near it follow, the legs (below z 0.7) move at most 60 mm (the hip region)", p["near_followed_over_5mm"] >= 0.9 * p["near_vertices"] and p["legs_max_mm"] <= 60.0, **p)
        else:
            L.check("pose %s: near vertices follow (at least 80 percent), vertices 30 cm away move at most 20 mm" % k, p["near_vertices"] > 0 and p["near_followed_over_5mm"] >= 0.8 * p["near_vertices"] and p["far_max_mm"] <= 20.0, **p)
    # tearing (review round 4): edges stretched over 2x / 4x after each pose
    def mv_(bn, v):
        def f(pb):
            pb[bn].location = Vector(pb[bn].location) + (pb[bn].matrix.to_3x3().inverted() @ rig.matrix_world.to_3x3().inverted() @ v)
        return f
    def rot_(bn, e):
        def f(pb):
            pb[bn].rotation_mode = 'XYZ'; pb[bn].rotation_euler = e
        return f
    tears = [L.tear_probe(body, rig, "hand L forward+up", mv_("ik_hand.L", Vector((0.0, -0.30, 0.35)))), L.tear_probe(body, rig, "foot R lifted", mv_("ik_foot.R", Vector((0.0, -0.25, 0.25)))),
             L.tear_probe(body, rig, "foot L forward", mv_("ik_foot.L", Vector((0.0, -0.10, 0.0)))), L.tear_probe(body, rig, "chest turned", rot_("spine_chest", (0.0, 0.0, 0.3))),
             L.tear_probe(body, rig, "hips turned", rot_("spine_hips", (0.0, 0.0, 0.25)))]
    L.OUT["tears"] = tears
    worst4 = max(t["edges_over_4x"] for t in tears)
    L.check("posing tears nothing badly: edges over 4x at most %d, largest stretch %.1fx" % (20 if SUBJ == "apose" else 0, max(t["max_stretch"] for t in tears)), worst4 <= (20 if SUBJ == "apose" else 0) and max(t["max_stretch"] for t in tears) < 8.0, tears=tears)
    # a picture of the posed character
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
    pb["ik_hand.L"].location = Vector(pb["ik_hand.L"].location) + (pb["ik_hand.L"].matrix.to_3x3().inverted() @ rig.matrix_world.to_3x3().inverted() @ Vector((0.0, -0.25, 0.2)))
    pb["ik_foot.R"].location = Vector(pb["ik_foot.R"].location) + (pb["ik_foot.R"].matrix.to_3x3().inverted() @ rig.matrix_world.to_3x3().inverted() @ Vector((0.0, -0.2, 0.2)))
    pb["spine_1"].rotation_mode = 'XYZ'; pb["spine_1"].rotation_euler = (0.3, 0.0, 0.2)
    bpy.context.view_layer.update()
    yield L.sleep(0.8)
    L.screenshot("07_posed")
    # close-ups of the posed character: shoulders and head, hips and knees, feet (the places that tore)
    for nm, tgt in (("08_posed_head_shoulders", Vector((0, 0, 1.0))), ("09_posed_hips_knees", Vector((0, 0, 0.45))), ("10_posed_feet", Vector((0, 0, 0.12)))):
        wc = body.matrix_world @ Vector((0, 0, 0)) + Vector((0, 0, {"08_posed_head_shoulders": 1.4, "09_posed_hips_knees": 0.65, "10_posed_feet": 0.15}[nm]))
        rv_ = L.region(L.area3d()[1], 'WINDOW').data
        rv_.view_location = wc
        rv_.view_distance = {"08_posed_head_shoulders": 0.9, "09_posed_hips_knees": 1.2, "10_posed_feet": 0.7}[nm]
        for rr in L.area3d()[1].regions:
            rr.tag_redraw()
        yield L.sleep(0.7)
        L.screenshot(nm)
    for b in pb:
        b.location = (0, 0, 0); b.rotation_euler = (0, 0, 0)
    bpy.ops.object.mode_set(mode='OBJECT')
    out = os.path.join(L.W, "tmp", "live_flow_%s_%s.blend" % (SUBJ, L.BACKEND))
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True, copy=True)
    L.OUT["saved"] = out
    L.check("no draw handler left", not drop._session_handles)


L.run(test, limit=175.0)
