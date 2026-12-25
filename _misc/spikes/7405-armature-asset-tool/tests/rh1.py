# SPDX-License-Identifier: GPL-2.0-or-later
"""Second check, headless: side names of arms dropped one by one, mirror on bodies at, off, rotated and scaled, picture capture settings, what Remove leaves.  -- (RV_ADDON = add-on)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "t_tool.py")).read().split("@section")[0])
from mathutils import Euler
F = os.path.join(W, "blend", "body3d.blend")


def load(loc=(0, 0, 0), rot=0.0, scale=1.0, shift=0.0):
    A.end_session(quiet=True)
    open_blend(F)
    b = max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
    V = np.array([tuple(b.matrix_world @ v.co) for v in b.data.vertices])
    cx = (V[:, 0].min() + V[:, 0].max()) / 2
    b.data.transform(Matrix.Translation((shift, 0, 0)) @ Matrix.Translation((-cx, 0, 0)) @ b.matrix_world)
    b.matrix_world = Matrix.LocRotScale(Vector(loc), Euler((0, 0, rot)), Vector((scale,) * 3))
    bpy.context.view_layer.update()
    return b


def drop_at(b, kind, sx, shift=0.0):
    """a drop on the limb on side sx, from the front of the body"""
    V = np.array([tuple(v.co) for v in b.data.vertices]); V[:, 0] -= shift
    H = V[:, 2].max() - V[:, 2].min()
    if kind == "arm":
        s = V[np.abs(V[:, 0] - sx * 0.27 * H) < 0.015 * H]; p = Vector((sx * 0.27 * H + shift, 0, float((s[:, 2].min() + s[:, 2].max()) / 2)))
    else:
        p = Vector((sx * 0.06 * H + shift, 0, V[:, 2].min() + 0.3 * H))
    o = b.matrix_world @ (p + Vector((0, -5, 0))); d = (b.matrix_world.to_3x3() @ Vector((0, 1, 0))).normalized()
    rig = bpy.context.edit_object; rig.update_from_editmode()
    dd = defn(PART[kind])
    st = state(dd, kind, o, d, sockets=[s for s in drop.find_sockets(bpy.context.scene, dd["plug"]) if s["armature"] == rig.name])
    if st.get("kind") != "ok":
        return None, st.get("reason")
    st["attach"] = None
    drop.prepare_build(bpy.context, st)
    return A.add_new(bpy.context, st, dd)


for name, kw in (("origin", {}), ("object moved 3 m", dict(loc=(3, 0, 0))), ("mesh off its own origin", dict(shift=3.0)), ("mesh off its own origin, other way", dict(shift=-3.0))):
    for order in ((1, -1), (-1, 1)):
        b = load(**kw); rig = new_armature(); tool.activate(bpy.context); tool.sync(force=True)
        for s in order:
            drop_at(b, "arm", s, kw.get("shift", 0.0))
        lab = [p["label"] for p in A.parts()]
        A.apply(bpy.context)
        cs = sorted(c.name for c in A.asset_colls(bpy.context.edit_object))
        L_ = next((bb for bb in bpy.context.edit_object.data.edit_bones if bb.name.endswith(".L") and bb.use_deform), None)
        c_x = (b.matrix_world @ Vector((kw.get("shift", 0.0), 0, 0))).x
        check("arms one by one, %s, order %s" % (name, order), cs == ["Arm.L", "Arm.R"] and (bpy.context.edit_object.matrix_world @ L_.head).x > c_x, shown=lab, built=cs)
for name, kw in (("at the origin", {}), ("off", dict(loc=(3, 1, 0))), ("rotated 40 deg", dict(loc=(1, 0, 0), rot=0.7)), ("scaled 2.5", dict(scale=2.5)), ("scaled 0.1", dict(scale=0.1))):
    b = load(**kw)
    bpy.context.scene.cursor.location = b.matrix_world.translation
    rig = new_armature(); rig.rotation_euler.z = kw.get("rot", 0.0); bpy.context.view_layer.update()
    rig.data.use_mirror_x = True; tool.activate(bpy.context); tool.sync(force=True)
    p, note = drop_at(b, "arm", 1)
    if p is None:
        check("mirror " + name, False, why=note); continue
    q = mirror.twin_of(p)
    if q is None:
        check("mirror " + name, False, note=note); continue
    A.move_anchor(p["uid"], p["joint_names"][1], p["pos"][p["joint_names"][1]] + Vector((0.01, 0, 0.03)))
    inv = rig.matrix_world.inverted()
    worst = max(((inv @ p["pos"][n]) * Vector((-1, 1, 1)) if False else (Vector((-(inv @ p["pos"][n]).x, (inv @ p["pos"][n]).y, (inv @ p["pos"][n]).z)) - inv @ q["pos"][n])).length for n in p["joint_names"])
    A.apply(bpy.context); r = bpy.context.edit_object
    pairs = [(e, r.data.edit_bones.get(e.name[:-2] + ".R")) for e in r.data.edit_bones if e.name.endswith(".L")]
    off = max((Vector((-e.head.x, e.head.y, e.head.z)) - f.head).length for e, f in pairs if f)
    check("mirror " + name, worst < 1e-5 and off < 1e-3 and all(f for _e, f in pairs), handles=round(worst, 7), bones_m=round(off, 6), colls=[c.name for c in A.asset_colls(r)])
# off the middle: refusal
b = load(loc=(3, 0, 0)); bpy.context.scene.cursor.location = (0, 0, 0); rig = new_armature(); rig.data.use_mirror_x = True; tool.activate(bpy.context); tool.sync(force=True)
p, note = drop_at(b, "arm", 1); print("RES REFUSAL:", note)
# Remove leftovers
b = load(); rig = new_armature(); tool.activate(bpy.context); tool.sync(force=True)
n0 = (len(b.vertex_groups), [m.type for m in b.modifiers], b.parent)
drop_at(b, "arm", 1); A.apply(bpy.context)
p = next(x for x in A.parts() if x["kind"] == "built"); A.select(p["uid"])
mirror.remove_built(bpy.context, bpy.context.edit_object, [p["coll"]])
r = bpy.context.edit_object
print("RES LEFT after remove: groups", [g.name for g in b.vertex_groups], "modifiers", [m.type for m in b.modifiers], "parent", b.parent, "bones", [x.name for x in r.data.edit_bones], "collections", [c.name for c in r.data.collections_all], "before", n0)
# dirty flag
b = load(); rig = new_armature(); tool.activate(bpy.context); tool.sync(force=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(W, "tmp", "dirty.blend"))
drop_at(b, "arm", 1); print("RES DIRTY after save and a drop:", bpy.data.is_dirty, "waiting", len(A.pending()))
# capture with a scene that renders video
im = bpy.context.scene.render.image_settings
try:
    im.media_type = 'VIDEO'
    print("RES VIDEO", im.file_format)
    im.file_format = 'PNG'
    print("RES VIDEO ok to set PNG")
except Exception as ex:
    print("RES VIDEO setting PNG raises:", str(ex)[:120])
