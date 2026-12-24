# SPDX-License-Identifier: GPL-2.0-or-later
"""P4 (live): the six-bone tail (made in Part Edit, a Damped Track and an IK constraint) dropped on a tapered curved tube mesh (made here: no arm of the test files bends like a tail).
Chain finder at the proportions the tail was made with; Build; the controls pose the tube.  -- <backend> <tag>"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import live_p as LP
import bpy, bmesh
from mathutils import Vector
from bfa_rigging import drop, adjust as A, partedit as P, contract as C


def make_tube():
    me = bpy.data.meshes.new("TubeMesh")
    bm = bmesh.new()
    n_ring, n_seg = 14, 44
    rings = []
    for i in range(n_seg + 1):
        t = i / n_seg
        a = 1.2 * t
        c = Vector((0.75 * math.sin(a), 0.0, 1.3 - 0.75 * (1 - math.cos(a))))
        tg = Vector((math.cos(a), 0.0, -math.sin(a)))
        r = 0.065 - 0.04 * t
        side = Vector((0, 1, 0))
        up = tg.cross(side).normalized()
        rings.append([bm.verts.new(c + (side * math.cos(2 * math.pi * k / n_ring) + up * math.sin(2 * math.pi * k / n_ring)) * r) for k in range(n_ring)])
    for i in range(n_seg):
        for k in range(n_ring):
            bm.faces.new((rings[i][k], rings[i][(k + 1) % n_ring], rings[i + 1][(k + 1) % n_ring], rings[i + 1][k]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("Tube", me)
    bpy.context.scene.collection.objects.link(o)
    return o


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    LP.register_user_library()
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    tube = make_tube()
    yield L.sleep(1.0)
    L.set_selected([tube])
    yield from LP.frame_points([Vector(c) for c in [(0, 0, 1.3), (0.7, 0, 0.9), (0.0, 0, 0.5), (0.7, 0, 1.4)]], 420, (470, 420), rot=(math.radians(90), 0, 0))
    mid = tube.matrix_world @ Vector((0.75 * math.sin(0.55), 0.0, 1.3 - 0.75 * (1 - math.cos(0.55))))
    ok = yield from LP.drag_named_part("Tail six", L.view_to_window(mid))
    L.check("the Tail six tile was dragged from the shelf", ok, tile=L.OUT.get("tile_index"))
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 4.0)
    yield L.sleep(0.6)
    st = L.state()
    g = st.get("guess") or {}
    L.OUT["mid_drag"] = dict(kind=st.get("kind"), guess=g.get("kind"), text=g.get("text"), needs_adjust=st.get("needs_adjust"), reason=st.get("reason"))
    L.screenshot("01_mid_drag")
    L.check("mid-drag: a part with a chain finder found the tube", st.get("kind") == "ok", **L.OUT["mid_drag"])
    yield from L.release_and_wait()
    yield L.sleep(1.0)
    how = yield from LP.build_released("p4")
    L.OUT["how"] = how
    yield L.sleep(0.8)
    L.screenshot("02_built")
    rig = next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
    L.check("tail built", rig is not None and rig.data.get("bfa_rigging_kit") == 1, how=how)
    pc = next(c for c in rig.data.collections_all if c.get("bfa_rigging_builder") == "armature")
    nm = json.loads(pc["bfa_rigging_namemap"])
    chain = [nm["tail_%d" % i] for i in range(1, 7)]
    # joints on the tube: distance of the six bone heads and the tip to the tube's centre line
    def axis(t):
        a = 1.2 * t
        return Vector((0.75 * math.sin(a), 0.0, 1.3 - 0.75 * (1 - math.cos(a))))
    pts = [axis(i / 200.0) for i in range(201)]
    d = []
    for n in chain:
        h = rig.matrix_world @ Vector(rig.data.bones[n].head_local)
        d.append(min((h - p).length for p in pts))
    tip = rig.matrix_world @ Vector(rig.data.bones[chain[-1]].tail_local)
    d.append(min((tip - p).length for p in pts))
    L.OUT["joint_to_axis_mm"] = [round(x * 1000, 1) for x in d]
    L.check("joints 2 to 7 lie on the tube (within 25 mm of its centre line; the root joint is where the shape guess put it: reported)", max(d[1:]) < 0.025, mm=L.OUT["joint_to_axis_mm"])
    anchors = json.loads(pc["bfa_rigging_anchors"])
    ids = json.loads(pc["bfa_rigging_fit"])["joints"]
    bj = [(j, Vector(rig.data.bones[nm[b]].head_local if e == "head" else rig.data.bones[nm[b]].tail_local)) for j, b, e in
          [("tail_base", "tail_1", "head")] + [("tail_%d" % i, "tail_%d" % i, "tail") for i in range(1, 7)]]
    e_anchor = max((v_ - Vector(anchors[ids[k]])).length for k, (j, v_) in enumerate(bj))
    L.check("the built bones sit on the adjusted anchors (mm)", e_anchor < 0.001, mm=round(e_anchor * 1000, 4))
    lens = [rig.data.bones[n].length for n in chain]
    L.OUT["bone_lengths_cm"] = [round(x * 100, 1) for x in lens]
    L.check("the bones keep the proportions the tail was made with (all about equal)", max(lens) / min(lens) < 1.6, cm=L.OUT["bone_lengths_cm"])
    # pose: the IK control swings the tail
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    ctl = rig.pose.bones[nm["tail_ctl"]]
    t0 = Vector(rig.matrix_world @ rig.pose.bones[chain[-1]].tail)
    ctl.location = Vector((0.0, 0.0, 0.0)) + ctl.matrix.to_3x3().inverted() @ rig.matrix_world.to_3x3().inverted() @ Vector((0.25, 0.0, 0.15))
    rig.update_tag(); bpy.context.view_layer.update()
    t1 = Vector(rig.matrix_world @ rig.pose.bones[chain[-1]].tail)
    L.check("the IK control swings the tail's tip", (t1 - t0).length > 0.1, moved_mm=round((t1 - t0).length * 1000, 1))
    L.screenshot("03_posed")
    skinned = any(m.type == 'ARMATURE' and m.object == rig for m in tube.modifiers)
    L.OUT["skinned"] = skinned
    if skinned:
        c1 = L.mesh_coords(tube)
        ctl.location = (0, 0, 0)
        rig.update_tag(); bpy.context.view_layer.update()
        c0 = L.mesh_coords(tube)
        far = max((a - b).length for a, b in zip(c0, c1))
        L.check("the skinned tube follows the pose", far > 0.05, max_move_mm=round(far * 1000, 1))
    else:
        ctl.location = (0, 0, 0)
    bpy.ops.object.mode_set(mode='OBJECT')

L.run(test, limit=170.0)
