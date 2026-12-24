# SPDX-License-Identifier: GPL-2.0-or-later
"""L3: drag the part onto a bare mesh (no armature): the patch highlight and ghost bones, release, built bones against the references.
 -- <backend> <tag> <subject light|apose|sculpt> <view front|q34>"""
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

SUBJ = L.ARGS[2] if len(L.ARGS) > 2 else "light"
VIEW = L.ARGS[3] if len(L.ARGS) > 3 else "front"
AIM = L.ARGS[4] if len(L.ARGS) > 4 else "upper_arm"       # upper_arm or hand
NAMES = {"light": ("BIPED Light", "ref_light.json"), "apose": ("GEO-body_female_stylized", "ref_body_female_stylized.json"), "sculpt": ("Mirrored skin modifier mesh__0.001", None), "sculpt198k": ("Mirrored skin modifier mesh.001__0.001", None)}


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    name, refn = NAMES[SUBJ]
    body = bpy.data.objects[name]
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    if SUBJ.startswith("sculpt"):
        wm.bfa_rig_max_radius = 0.3
    # the cursor aims at the left arm's upper arm (the character's left = +X); the sculpt aims at the middle of its arm
    if refn:
        ref = json.load(open(os.path.join(L.W, "blend", refn)))
        J = {k: body.matrix_world @ Vector(v) for k, v in ref["L"].items() if v}
        aim = (J["shoulder"] * 0.5 + J["elbow"] * 0.5) if AIM == "upper_arm" else (J["wrist"] * 0.5 + J["hand_tip"] * 0.5)
    else:
        lo = Vector((1e9,) * 3); hi = Vector((-1e9,) * 3)
        for c in body.bound_box:
            w = body.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, w)); hi = Vector(map(max, hi, w))
        c = (lo + hi) / 2
        aim = min((body.matrix_world @ v.co for v in body.data.vertices), key=lambda w: (w - c).length)      # a surface point near the centre (the centre itself lies in the air beside the arm)
        J = None
    if VIEW == "front":
        yield from L.frame_on([body], 'FRONT', focus=(aim if SUBJ.startswith('sculpt') else None), height_px=(300 if SUBJ.startswith('sculpt') else 430))
    else:        # a 3/4 view: orbit the front view 35 degrees to the left and 15 degrees up
        import math
        from mathutils import Euler, Quaternion
        q = Euler((math.radians(90 - 15), 0, math.radians(35)), 'XYZ').to_quaternion()
        yield from L.frame_on([body], 'FRONT', persp=True, view=q, centre_px=(500, 420), height_px=430)
    p_ready = L.screenshot("00_ready")
    # shoot a ray from the cursor pixel to find a point on the surface near the aim: the pixel of the aim point itself
    pt = L.view_to_window(aim)
    L.OUT["aim_px"] = pt
    L.check("aim inside the viewport", pt is not None and 140 < pt[0] < 850 and 160 < pt[1] < 720, px=pt)
    p0 = L.shelf_item_pos(0)
    n_obj0 = sorted(o.name for o in bpy.context.scene.objects)
    yield from L.drag_to(p0, pt, steps=14)
    L.check("drop operator invoked", len(drop.INVOKES) == 1, invokes=drop.INVOKES)
    st = drop._preview["state"]
    t = st.get("tube") or {}
    L.OUT["state_mid_drag"] = dict(kind=st.get("kind"), reason=st.get("reason"), ms=t.get("ms"), patch=t.get("patch_verts"), length=t.get("length"), root=t.get("root_end"))
    p_mid = L.screenshot("01_mid_drag")
    g0, g1 = L.green_count(p_ready), L.green_count(p_mid)
    L.check("mid-drag screenshot shows the patch highlight and ghost (green pixels)", g1 - g0 > 200, green_ready=g0, green_mid=g1)
    # colour of the patch: pixels that are tinted green in the viewport area
    yield from L.release_at(pt)
    from bfa_rigging import adjust as A
    if A.active():
        # BFA #7288: a drop whose root is far from where the cursor was (the hand aim) is a wrong-limb risk: the adjust mode opens (nothing built yet); the test then presses Build (the operator) and goes on
        L.OUT["adjust_opened_on_release"] = dict(title=A.ADJ.get("title"), guess=A.ADJ.get("guess_text"))
        L.log("ADJUST OPENED ON RELEASE", L.OUT["adjust_opened_on_release"])
        L.screenshot("02a_adjust_opened")
        bpy.ops.bfa_rig.adjust_apply()
        yield L.sleep(1.0)
    yield L.sleep(1.5)
    L.screenshot("02_after_release")
    new = sorted(set(o.name for o in bpy.context.scene.objects) - set(n_obj0))
    L.OUT["new_objects"] = new
    L.check("part asset object not in scene", not [o for o in bpy.context.scene.objects if o.name.startswith("Part")], new=new)
    rig = bpy.data.objects.get(name + " Rig")
    L.check("an armature was built", rig is not None, new=new)
    if rig is not None:
        L.check("the built armature is drawn in front and is the active selected object", rig.show_in_front and bpy.context.view_layer.objects.active == rig and rig.select_get(), show_in_front=rig.show_in_front)
    if rig is not None and J is not None:
        M = rig.matrix_world
        errs = {}
        for k, n in zip(("shoulder", "elbow", "wrist"), ("DEF-upper_arm", "DEF-forearm", "DEF-hand")):
            for suf in (".L", ".R"):
                b = rig.data.bones.get(n + suf)
                if b is not None:
                    errs.setdefault(suf, {})[k] = round((M @ b.head_local - J[k]).length * 1000, 1)
        L.OUT["joint_err_mm"] = errs
    if rig is not None:
        L.OUT["bones"] = len(rig.data.bones)
    L.check("no draw handler left", not drop._session_handles, handles=len(drop._session_handles))


L.run(test)
