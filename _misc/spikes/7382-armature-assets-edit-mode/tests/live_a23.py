# SPDX-License-Identifier: GPL-2.0-or-later
"""A2 / A3 (live): the alien arm (two meshes: the group guess) and the skeleton arm (one open mesh: the shape guess). Drag Arm onto it; the guess is named in the header; release opens the adjust mode;
two handles are moved with the mouse; the options popover shows what skinning defaults to and why; Build (with skinning where it is offered and ticked); posed; edge stretch counted.
-- <backend> <tag> <alien|bones> [skin]"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
import numpy as np
from mathutils import Vector
from bfa_rigging import drop, adjust as A, guess as G, placement
from tcommon import tear_probe

SUBJ = L.ARGS[2] if len(L.ARGS) > 2 else "alien"
SKIN = len(L.ARGS) > 3 and L.ARGS[3] == "skin"
BUILD_BTN = (880, 707)          # #7382: the confirm buttons are in the tool settings bar now
OPTIONS_BTN = (1040, 707)
NAMES = {"alien": ["Volume173_Volume172_0", "Volume173_Volume81_copy000_0"], "bones": ["Object_4"]}[SUBJ]


def click(p, dt=0.7):
    L.send('MOUSEMOVE', 'NOTHING', *p); yield L.sleep(0.3)
    L.send('LEFTMOUSE', 'PRESS', *p); yield L.sleep(0.1)
    L.send('LEFTMOUSE', 'RELEASE', *p); yield L.sleep(dt)


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    meshes = [bpy.data.objects[n] for n in NAMES]
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    yield from L.frame_on(meshes, 'FRONT', height_px=470, centre_px=(520, 390))
    L.screenshot("00_ready")
    dg = bpy.context.evaluated_depsgraph_get()
    Pm = G.world_points(dg, meshes)
    ctr = Vector(Pm.mean(axis=0))
    ext = Vector(Pm.max(axis=0) - Pm.min(axis=0))
    drop_px = None
    for fz in (0.0, 0.1, -0.1, 0.2, -0.2, 0.3, -0.3):
        for fx in (0.0, 0.1, -0.1, 0.2, -0.2):
            pt = ctr + Vector((fx * ext.x * 2, 0, fz * ext.z))
            px = L.view_to_window(pt)
            w, a = L.area3d(); r = L.region(a, 'WINDOW')
            o_, d_ = drop.RegionView(r, r.data).ray_at((px[0] - r.x, px[1] - r.y))
            hs = placement.all_hits(dg, o_, d_, 1e4)
            if hs and hs[0]["obj"] in meshes:
                drop_px = px
                break
        if drop_px:
            break
    L.OUT["drop_px"] = drop_px
    L.check("a point on the target was found for the drop", drop_px is not None)
    yield from L.drag_part("arm", drop_px)
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 5.0)
    yield L.sleep(0.8)
    st = L.state(); g = st.get("guess") or {}
    L.OUT["mid_drag"] = dict(kind=st.get("kind"), guess=g.get("kind"), text=g.get("text"), targets=st.get("targets"), notes={k: v for k, v in (g.get("notes") or {}).items() if k in ("radius_limit", "tried", "root", "bends", "mesh_finder_said", "proxy")})
    L.screenshot("01_mid_drag")
    want = "group" if SUBJ == "alien" else "shape"
    L.check("mid-drag: the guess is the %s guess" % want, st.get("kind") == "ok" and g.get("kind") == want, **L.OUT["mid_drag"])
    yield from L.release_and_wait()
    yield L.sleep(1.0)
    L.check("release opened the adjust mode (nothing built)", A.active() and not [o for o in bpy.data.objects if o.type == 'ARMATURE'], active=A.active(), title=A.ADJ.get("title"), guess=A.ADJ.get("guess_text"))
    sk = A.ADJ.get("skin_info") or {}
    L.OUT["skin_info"] = sk
    L.OUT["options_at_start"] = dict(parent=wm.bfa_rig_adj_parent, skin=wm.bfa_rig_adj_skin)
    L.screenshot("02_adjust_open")
    L.check("skinning is offered but defaults off, with a warning", sk.get("offered") and not wm.bfa_rig_adj_skin and bool(sk.get("warning")), skin_info=sk, skin_default=wm.bfa_rig_adj_skin)
    yield from click(OPTIONS_BTN, dt=0.8)
    L.screenshot("03_options_popover")
    L.send('ESC', 'PRESS', 600, 400); yield L.sleep(0.1); L.send('ESC', 'RELEASE', 600, 400); yield L.sleep(0.5)
    part = A.ADJ["parts"][0]
    # two handles moved with the mouse
    for name, d_px in (("elbow", (12, -14)), ("wrist", (-10, 12))):
        p0 = L.view_to_window(part["pos"][name])
        L.send('MOUSEMOVE', 'NOTHING', p0[0] + 2, p0[1] + 2); yield L.sleep(0.3)
        L.send('MOUSEMOVE', 'NOTHING', *p0); yield L.sleep(0.3)
        L.check("%s handle highlights" % name, A.ADJ.get("hot") is not None, hot=A.ADJ.get("hot"))
        L.send('LEFTMOUSE', 'PRESS', *p0); yield L.sleep(0.2)
        for k in range(1, 7):
            L.send('MOUSEMOVE', 'NOTHING', p0[0] + d_px[0] * k / 6, p0[1] + d_px[1] * k / 6); yield L.sleep(0.07)
        L.send('LEFTMOUSE', 'RELEASE', p0[0] + d_px[0], p0[1] + d_px[1]); yield L.sleep(0.5)
    L.OUT["moved"] = sorted(part["moved"])
    L.check("two handles were moved", set(part["moved"]) >= {"elbow", "wrist"}, moved=sorted(part["moved"]))
    L.screenshot("04_two_handles_moved")
    if SKIN:
        wm.bfa_rig_adj_skin = True
    yield L.sleep(0.3)
    yield from click(BUILD_BTN, dt=4.0)
    rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    L.check("Build made the bones", len(rigs) == 1 and not A.active(), armatures=[o.name for o in rigs])
    rig = rigs[0]
    suf = [n for n in rig.pose.bones.keys() if n.startswith("fk_forearm")][0].replace("fk_forearm", "")
    L.OUT["bind"] = [(m.name, [x.type for x in m.modifiers], len(m.vertex_groups)) for m in meshes]
    L.check("skinning followed the option (%s)" % ("on" if SKIN else "off: bones only"), (len(meshes[0].vertex_groups) > 0) == SKIN, bind=L.OUT["bind"])
    L.screenshot("05_built")
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    rig.pose.bones["ik_hand" + suf]["ik"] = 0.0
    bpy.ops.object.mode_set(mode='OBJECT')
    tears = [tear_probe(meshes, rig, "elbow 0.7", {"fk_forearm" + suf: (0.7, 0, 0)}), tear_probe(meshes, rig, "wrist 0.9", {"fk_hand" + suf: (0.0, 0.9, 0.0)}),
             tear_probe(meshes, rig, "shoulder 0.5", {"fk_upper_arm" + suf: (0.0, 0.0, 0.5)}), tear_probe(meshes, rig, "elbow+wrist", {"fk_forearm" + suf: (0.6, 0, 0.3), "fk_hand" + suf: (0.0, 0.7, 0.0)})]
    L.OUT["tears"] = tears
    L.OUT["tears_summary"] = dict(over2x=sum(t["edges_over_2x"] for t in tears), over4x=sum(t["edges_over_4x"] for t in tears), max_stretch=max(t["max_stretch"] for t in tears), edges=tears[0]["edges"])
    L.log("TEARS", json.dumps(L.OUT["tears_summary"]))
    # a posed picture
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    pbs = rig.pose.bones
    pbs["fk_forearm" + suf].rotation_mode = 'XYZ'; pbs["fk_forearm" + suf].rotation_euler = (0.7, 0, 0)
    pbs["fk_hand" + suf].rotation_mode = 'XYZ'; pbs["fk_hand" + suf].rotation_euler = (0.0, 0.9, 0.0)
    rig.update_tag(); bpy.context.view_layer.update()
    yield L.sleep(1.0)
    L.screenshot("06_posed")
    pbs["fk_forearm" + suf].rotation_euler = (0, 0, 0); pbs["fk_hand" + suf].rotation_euler = (0, 0, 0)
    bpy.ops.object.mode_set(mode='OBJECT')
    with L.override():
        bpy.ops.ed.undo()
    yield L.sleep(1.0)
    meshes = [bpy.data.objects[n] for n in NAMES]          # an undo reloads the data: fetch the objects again
    L.check("one undo removes the rig and gives the meshes their groups and modifiers back", not [o for o in bpy.data.objects if o.type == 'ARMATURE'] and all(len(m.vertex_groups) == 0 and not m.modifiers for m in meshes),
            armatures=[o.name for o in bpy.data.objects if o.type == 'ARMATURE'], groups=[len(m.vertex_groups) for m in meshes])

L.run(test, limit=170.0)
