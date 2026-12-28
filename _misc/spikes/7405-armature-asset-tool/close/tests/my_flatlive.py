# SPDX-License-Identifier: GPL-2.0-or-later
"""Review, point 13 in a window: a flat character, X-Axis Mirror, only an arm and a leg dragged from the shelf (no spine), Build by the guide's button: what is said, what follows."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_boot
import live_lib as L, live_e as E, live_t_common as T
import bpy, numpy as np
from mathutils import Vector
from bfa_rigging import adjust as A, tool, overlay
def pts():
    dg = bpy.context.evaluated_depsgraph_get(); out = {}
    for o in bpy.context.scene.objects:
        if o.type == 'MESH':
            e = o.evaluated_get(dg); mw = np.array(e.matrix_world); v = np.array([tuple(x.co) for x in e.data.vertices]); out[o.name] = v @ mw[:3, :3].T + mw[:3, 3]
    return out
def test():
    yield L.sleep(1.0); yield from E.escape_splash()
    J = json.load(open(os.path.join(L.W, "blend", "simple", "flat_image.json")))["joints"]
    ms = [o for o in bpy.context.scene.objects if o.type == 'MESH']; L.area3d()[1].spaces.active.shading.type = 'MATERIAL'
    yield from L.frame_on(ms, height_px=430, centre_px=(520, 460))
    with L.override(): bpy.ops.bfa_rig.armature_assets_add()
    bpy.context.edit_object.data.use_mirror_x = True; yield L.sleep(1.2)
    def mid(limb): v = [Vector(x) for x in J[limb].values()]; return T.rpos(v[0].lerp(v[1], 0.6))
    yield from T.drop_tile("arm", mid("arm.R")); yield from T.drop_tile("leg", mid("leg.R")); yield L.sleep(0.6)
    h = T.hint_now(); L.screenshot("before"); L.check("13 before Build the guide names what stays loose", "Loose" in h["next"], parts=[p["label"] for p in A.parts()], next=h["next"])
    cap = []; import builtins; old = builtins.print; builtins.print = lambda *a, **k: (cap.append(" ".join(map(str, a))), old(*a, **k))
    yield from E.click(T.button_at("Build 4"), settle=3.0); builtins.print = old
    said = [c for c in cap if "BFA_RIG built" in c]; L.screenshot("after"); L.check("13 the report names it too", any("oose" in c for c in said), said=said, mode=bpy.context.mode)
    with L.override(): bpy.ops.object.mode_set(mode='POSE')          # BFA #7405: Build stays in Edit Mode; posing is how what follows is measured
    yield L.sleep(0.8)
    rig = bpy.context.object; base = pts(); moved = {}
    for pb in rig.pose.bones:
        m = pb.matrix_basis.copy(); pb.location = (0.07, 0.07, 0.07); bpy.context.view_layer.update(); now = pts()
        for k in base:
            if np.abs(now[k] - base[k]).max() > 0.004: moved[k] = 1
        pb.matrix_basis = m
    bpy.context.view_layer.update(); L.check("13 exactly torso and head stay", sorted(set(base) - set(moved)) == ["head", "torso"], loose=sorted(set(base) - set(moved)), follow=len(moved))
L.run(test)
