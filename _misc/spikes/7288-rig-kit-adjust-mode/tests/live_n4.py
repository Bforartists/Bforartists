# SPDX-License-Identifier: GPL-2.0-or-later
"""N4 (round 4): the booleaned arm (3k vertices, seven shells: arm, hand, thumb and four fingers intersecting): a limb is found from every seed along it, including
the hand end (round 3 refused those), the drop builds, the bones are inside. -- <backend> <tag>"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
from mathutils import Vector
from bfa_rigging import drop
from m2_common import inside, inside_union

NAME = "Mirrored skin modifier mesh__0.001"


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    wm.bfa_rig_max_radius = 0.3
    yield L.sleep(1.0)
    obj = bpy.data.objects[NAME]
    L.deselect_all()
    fr = (0.06, 0.18, 0.3, 0.42, 0.54, 0.66, 0.78, 0.9)
    seeds = L.arm_seeds(obj, fr)
    yield from L.frame_on([obj], 'FRONT', height_px=330, centre_px=(500, 400))
    pts = [L.view_to_window(s) for s in seeds]
    ok_px = [(f, p) for f, p in zip(fr, pts) if p and 150 < p[0] < 850 and 170 < p[1] < 650]
    L.OUT["seed_px"] = ok_px
    L.check("at least 6 of the 8 seeds are inside the viewport", len(ok_px) >= 6, n=len(ok_px))
    p_ready = L.screenshot("00_ready")
    yield from L.drag_part("arm", ok_px[0][1], steps=10)
    rows = []
    for k, (f, p) in enumerate(ok_px):
        if k > 0:
            yield from L.mv(p, steps=5, dt=0.04)
        yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful") and L.target_of() == NAME, 3.0)
        yield L.sleep(0.2)
        st = L.state(); t = st.get("tube") or {}
        rows.append(dict(frac=f, kind=st.get("kind"), reason=st.get("reason"), search_ms=round(t.get("ms", 0.0), 1), length=round(t.get("length", 0.0), 2), patch=t.get("patch_verts"), proxy=t.get("proxy")))
        if k == len(ok_px) // 2:
            L.screenshot("01_mid_drag")
    L.OUT["rows"] = rows
    found = sum(1 for r in rows if r["kind"] == "ok")
    L.check("a limb is found from at least 10 of 12 seeds (here from every seed inside the viewport: %d of %d)" % (found, len(rows)), found >= len(rows) - 0 and found >= 6, found=found, of=len(rows))
    # release at the hand end (the hardest seed)
    yield from L.mv(ok_px[-1][1], steps=5)
    yield L.until(lambda: L.state().get("kind") == "ok", 3.0)
    yield L.sleep(0.2)
    L.screenshot("02_hand_end_before_release")
    L.send('LEFTMOUSE', 'RELEASE', *L.CUR[0])
    from bfa_rigging import adjust as A
    yield L.until(lambda: A.active() or (bool(drop.LAST_BUILT) and drop.LAST_BUILT.get("armature") in bpy.data.objects), 10.0)
    if A.active():
        # BFA #7288: the root of the found limb is far from the hand-end seed (a wrong-limb risk): the adjust mode opens, nothing is built; the test presses Build (the operator)
        L.OUT["adjust_opened_on_release"] = dict(title=A.ADJ.get("title"), guess=A.ADJ.get("guess_text"))
        L.log("ADJUST OPENED ON RELEASE", L.OUT["adjust_opened_on_release"])
        L.screenshot("02a_adjust_opened")
        bpy.ops.bfa_rig.adjust_apply()
        yield L.until(lambda: bool(drop.LAST_BUILT) and drop.LAST_BUILT.get("armature") in bpy.data.objects, 10.0)
    yield L.sleep(1.0)
    L.screenshot("03_after_release")
    rig = bpy.data.objects.get(drop.LAST_BUILT.get("armature", ""))
    L.check("an armature was built from the hand-end seed", rig is not None)
    if rig is not None:
        dg = bpy.context.evaluated_depsgraph_get()
        heads = {n: inside_union(dg, obj, rig.matrix_world @ rig.data.bones[n].head_local) for n in ("DEF-upper_arm.L", "DEF-forearm.L", "DEF-hand.L") if n in rig.data.bones}
        L.OUT["deform_heads_inside"] = heads
        L.check("the shoulder, elbow and wrist heads are inside the mesh", all(heads.values()), inside=heads)
        L.OUT["bones"] = len(rig.data.bones)
    L.check("no draw handler left", not drop._session_handles)


L.run(test)
