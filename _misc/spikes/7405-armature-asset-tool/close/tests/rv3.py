# SPDX-License-Identifier: GPL-2.0-or-later
"""Review 3: undo and redo: ordinary Edit Mode edits before and after Build, Remove, Mirror, an unrelated object changed before, undo from Object Mode, a large scene."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_common import *


def st(tag=""):
    r = next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
    cube = bpy.data.objects.get("Other")
    n = None if r is None else (len(r.data.edit_bones) if r.mode == 'EDIT' else len(r.data.bones))
    out = dict(mode=bpy.context.mode, bones=n, assets=None if r is None else [c.name for c in A.asset_colls(r)], groups=len(body_obj().vertex_groups), other=cube and round(cube.location.x, 2), colls=None if r is None else len(r.data.collections_all), wait=len(A.pending()), resume=r is not None and tool.RESUME in r)
    L.log("STATE", tag, out)
    return out


def z(shift=False):
    yield from E.key('Z', 800, 300, ctrl=True, shift=shift)
    yield L.sleep(0.9)


def test():
    yield from start(mirror_x=True)
    P = pts(body_obj())
    with over():
        me = bpy.data.meshes.new("Other"); o = bpy.data.objects.new("Other", me); bpy.context.scene.collection.objects.link(o); o.location.x = 7.0
        bpy.ops.ed.undo_push(message="other")
    # an ordinary edit: a second bone
    with over():
        bpy.ops.armature.bone_primitive_add('EXEC_DEFAULT', True, name="hand_made")
    yield L.sleep(0.5)
    s0 = st("one ordinary edit")
    yield from drop_tile("leg", rpos(P["leg"]))
    yield from E.key('RET', 800, 300); yield L.sleep(2.0)
    yield from back()
    s1 = st("built")
    L.check("built pair", s1["assets"] and len(s1["assets"]) == 2, **s1)
    # ordinary edits after
    with over():
        bpy.ops.armature.bone_primitive_add('EXEC_DEFAULT', True, name="after_build")
    yield L.sleep(0.6)
    s2 = st("edit after build")
    L.screenshot("built_edit")
    seq = [s2]
    for i in range(4):
        yield from z(); seq.append(st("undo %d" % (i + 1)))
    L.check("undo 1 takes only the ordinary edit", seq[1]["bones"] == s1["bones"] and seq[1]["assets"] == s1["assets"])
    L.check("undo 2 takes the whole build", seq[2]["assets"] == [] and seq[2]["bones"] == s0["bones"] and seq[2]["groups"] == s0["groups"] and seq[2]["other"] == 7.0, **seq[2])
    L.log("BONES per undo", [s["bones"] for s in seq], "steps where nothing changes", [i for i in range(1, len(seq)) if seq[i]["bones"] == seq[i - 1]["bones"] and seq[i]["other"] == seq[i - 1]["other"]])
    for i in range(5):
        yield from z(True); s = st("redo %d" % (i + 1))
    L.check("redo back to the end", s["bones"] == s2["bones"] and s["assets"] == s2["assets"] and s["groups"] == s2["groups"] and s["mode"] == 'EDIT_ARMATURE', **s)
    # Remove and undo
    yield from back()          # BFA #7405: redo of a Build picks Tweak
    p = next((q for q in A.parts() if q["kind"] == "built"), None)
    A.select(p["uid"]); yield L.sleep(0.4)
    yield from E.key('X', 800, 300); yield L.sleep(1.5)
    r = st("removed")
    L.check("X removes both sides", r["assets"] == [] and r["groups"] == s0["groups"], names=[g.name for o in bpy.data.objects if o.type == "MESH" for g in o.vertex_groups], **r)
    yield from z(); r = st("undo remove")
    L.check("one undo brings both back", r["assets"] == s1["assets"] and r["groups"] == s1["groups"], **r)
    # undo while in Object Mode
    mode('OBJECT')
    with over():
        bpy.data.objects["Other"].location.x = 9.0
        bpy.ops.ed.undo_push(message="moved other")
    yield L.sleep(0.5)
    yield from z(); r = st("object mode undo 1")
    yield from z(); r = st("object mode undo 2")
    yield from z(); r = st("object mode undo 3")
    L.log("MODE after undo from object mode", r["mode"])
    # many fast undo and redo
    for i in range(12):
        L.send('Z', 'PRESS', 800, 300, ctrl=True, shift=i % 4 > 1); yield L.sleep(0.03)
        L.send('Z', 'RELEASE', 800, 300, ctrl=True, shift=i % 4 > 1); yield L.sleep(0.03)
    yield L.sleep(1.5)
    r = st("after fast undo/redo")
    L.check("alive after fast undo and redo", True)
    # large scene
    if bpy.context.mode != 'EDIT_ARMATURE':
        rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
        bpy.context.view_layer.objects.active = rig; rig.select_set(True); mode('EDIT')
    yield L.sleep(0.6)
    from time import perf_counter as pc
    def step():
        t = pc()
        with over():
            tool.file_step(bpy.context, "probe", lambda: None)
        return round(pc() - t, 3)
    small = step()
    mode('OBJECT')
    N = 1000
    g = np.stack(np.meshgrid(np.arange(N), np.arange(N)), -1).reshape(-1, 2).astype(np.float32)
    me = bpy.data.meshes.new("big"); me.vertices.add(N * N)
    me.vertices.foreach_set("co", np.c_[g * 0.001 + 20, np.zeros(N * N, np.float32)].ravel().astype(np.float32))
    for i in range(4):
        bpy.context.scene.collection.objects.link(bpy.data.objects.new("big%d" % i, me.copy()))
    with over():
        bpy.ops.ed.undo_push(message="big")
    mode('EDIT'); yield L.sleep(0.5)
    big, big2 = step(), step()
    L.log("TIME two whole-file steps: small scene %.3f s, scene with 4 M vertices %.3f s, again %.3f s" % (small, big, big2))
    L.check("time", big2 < 5)


L.run(test)
