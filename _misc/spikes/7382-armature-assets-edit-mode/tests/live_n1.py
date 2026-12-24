# SPDX-License-Identifier: GPL-2.0-or-later
"""N1 (round 4): two meshes side by side (the light biped A, the A-posed female B). One drag from the arm tile: the cursor moves A, B, A, B. After each move the
state's target must be the mesh under the cursor, immediately and one second later, the white highlight must follow (screenshots, brightness of each mesh's box),
and a release over nothing buildable or Esc builds nothing. -- <backend> <tag>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
from mathutils import Vector
from bfa_rigging import drop


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    A, B = bpy.data.objects["BIPED Light"], bpy.data.objects["GEO-body_female_stylized"]
    L.deselect_all()
    yield from L.frame_on([A, B], 'FRONT', height_px=380)
    boxA, boxB = L.box_of([A], pad=-30), L.box_of([B], pad=-30)
    L.OUT["boxes"] = dict(A=boxA, B=boxB)
    pA, pB = L.view_to_window(Vector((-1.0, 0.0, 1.2))), L.view_to_window(Vector((0.7, 0.0, 1.05)))
    L.OUT["aim_px"] = dict(A=pA, B=pB)
    p_ready = L.screenshot("00_ready")
    ready = dict(A=L.white_count(p_ready, boxA), B=L.white_count(p_ready, boxB), lumA=L.mean_lum(p_ready, boxA), lumB=L.mean_lum(p_ready, boxB))
    L.OUT["ready"] = ready
    n_armatures0 = len([o for o in bpy.data.objects if o.type == 'ARMATURE'])
    yield from L.drag_part("arm", pA)
    L.check("drop operator invoked", len(drop.INVOKES) == 1)
    seq = [("A", A, pA), ("B", B, pB), ("A", A, pA), ("B", B, pB)]
    rows = []
    for k, (name, obj, p) in enumerate(seq):
        if k > 0:
            yield from L.mv(p, steps=10, dt=0.05)
        t_imm = L.target_of()                 # right after the last move event (no extra wait)
        yield L.until(lambda: L.target_of() == obj.name, 2.0)
        yield L.sleep(0.6)
        t_after = L.target_of()
        drawn = list(getattr(drop, "DRAW_LOG", [])) if hasattr(drop, "DRAW_LOG") else None
        png = L.screenshot("%02d_on_%s" % (k + 1, name))
        row = dict(step=k + 1, over=name, expected=obj.name, target_immediately=t_imm, target_after_0p6s=t_after, kind=L.state().get("kind"), drawn=drawn,
                   whiteA=L.white_count(png, boxA), whiteB=L.white_count(png, boxB), lumA=round(L.mean_lum(png, boxA), 2), lumB=round(L.mean_lum(png, boxB), 2))
        rows.append(row)
        L.check("step %d over %s: target after 0.6 s is %s" % (k + 1, name, obj.name), t_after == obj.name, target=t_after)
        L.check("step %d over %s: target immediately after the move is %s" % (k + 1, name, obj.name), t_imm == obj.name, target=t_imm)
        mine, other = ("A", "B") if name == "A" else ("B", "A")
        gain_mine = row["lum" + mine] - ready["lum" + mine]
        gain_other = row["lum" + other] - ready["lum" + other]
        L.check("step %d: the white highlight is on %s (box brightness up on it, not on the other)" % (k + 1, name), gain_mine > 2.0 and gain_mine > gain_other + 1.5,
                gain_mine=round(gain_mine, 2), gain_other=round(gain_other, 2))
    L.OUT["rows"] = rows
    L.send('ESC', 'PRESS', *L.CUR[0])
    yield L.sleep(0.8)
    L.check("Esc: nothing built", len([o for o in bpy.data.objects if o.type == 'ARMATURE']) == n_armatures0 and not drop._session_handles, handles=len(drop._session_handles))
    L.screenshot("05_after_esc")


L.run(test)
