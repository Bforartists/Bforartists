# SPDX-License-Identifier: GPL-2.0-or-later
"""A5 (live): a mesh that already has weights from another armature (a Rigify test body). Drop Arm on its forearm: the adjust mode opens, skinning is off with the warning, Build makes bones only; the
existing vertex groups, weights and modifiers are identical before and after.  -- <backend> <tag>"""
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
from bfa_rigging import drop, adjust as A

BUILD_BTN = (880, 707)          # #7382: the confirm buttons are in the tool settings bar now
OPTIONS_BTN = (1040, 707)


def click(p, dt=0.7):
    L.send('MOUSEMOVE', 'NOTHING', *p); yield L.sleep(0.3)
    L.send('LEFTMOUSE', 'PRESS', *p); yield L.sleep(0.1)
    L.send('LEFTMOUSE', 'RELEASE', *p); yield L.sleep(dt)


def snap(ob):
    names = [g.name for g in ob.vertex_groups]
    n = len(ob.data.vertices)
    Wm = np.zeros((n, len(names)), np.float32)
    for v in ob.data.vertices:
        for g in v.groups:
            Wm[v.index, g.group] = g.weight
    return names, Wm, [(m.name, m.type, m.object.name if getattr(m, "object", None) else None) for m in ob.modifiers], (ob.parent.name if ob.parent else None, ob.parent_type)


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    body = bpy.data.objects["RGF BIPED Light"]
    ref = json.load(open(os.path.join(L.W, "blend", "ref_light.json")))
    J = {k: body.matrix_world @ Vector(v) for k, v in ref["L"].items() if v}
    L.set_selected([body])
    yield from L.frame_on([body], 'FRONT', height_px=430)
    L.screenshot("00_ready")
    before = snap(body)
    yield from L.drag_part("arm", L.view_to_window((J["elbow"] + J["wrist"]) / 2))
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
    yield L.sleep(0.6)
    st = L.state(); g = st.get("guess") or {}
    L.OUT["mid_drag"] = dict(kind=st.get("kind"), guess=g.get("kind"), text=g.get("text"), needs_adjust=st.get("needs_adjust"))
    L.screenshot("01_mid_drag")
    L.check("mid-drag: the mesh is measured but needs the adjust mode (it has weights from another armature)", st.get("kind") == "ok" and st.get("needs_adjust") and "weights" in g.get("text", ""), **L.OUT["mid_drag"])
    yield from L.release_and_wait()
    yield L.sleep(0.8)
    sk = A.ADJ.get("skin_info") or {}
    L.OUT["skin_info"] = sk
    L.check("adjust opened; skinning is offered, off, with the warning", A.active() and sk.get("offered") and not wm.bfa_rig_adj_skin and "weights" in (sk.get("warning") or ""), skin_info=sk, skin=wm.bfa_rig_adj_skin)
    L.screenshot("02_adjust_open")
    yield from click(OPTIONS_BTN, dt=0.8)
    L.screenshot("03_options_popover_warning")
    L.send('ESC', 'PRESS', 600, 400); yield L.sleep(0.1); L.send('ESC', 'RELEASE', 600, 400); yield L.sleep(0.5)
    yield from click(BUILD_BTN, dt=2.0)
    rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.endswith("Rig") and o.name != "RIG BIPED Light" and "bfa_rigging_kit" in o.data]
    L.check("Build made the kit's bones in a new armature", len(rigs) == 1 and not A.active(), rigs=[o.name for o in rigs])
    after = snap(bpy.data.objects["RGF BIPED Light"])
    same_names = after[0] == before[0]
    diff = float(np.abs(after[1] - before[1]).max()) if after[1].shape == before[1].shape else 99.0
    L.OUT["foreign"] = dict(groups_before=len(before[0]), groups_after=len(after[0]), same_names=same_names, max_weight_difference=diff, modifiers_before=before[2], modifiers_after=after[2], parent_before=before[3], parent_after=after[3])
    L.check("existing vertex groups, weights, modifiers and parent are identical before and after", same_names and diff == 0.0 and after[2] == before[2] and after[3] == before[3], **L.OUT["foreign"])
    L.screenshot("04_built_bones_only")

L.run(test, limit=120.0)
