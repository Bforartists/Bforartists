"""Review 2 helpers (headless, no GPU). Loads the add-on from the folder given in the environment variable QB_DIR
(the folder that CONTAINS bfa_quick_bendy: the builder's work folder or review2/code_patched), opens the fixtures
of review2/rerun/blend (rebuilt there by the re-run of run_all.sh), evaluates meshes. Results go to review2/results."""
import os, sys, json, math
import numpy as np
import bpy
from mathutils import Vector, Matrix, Quaternion, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
R2 = os.path.dirname(HERE)
BLEND = os.path.join(R2, "rerun", "blend")
RESULTS = os.path.join(R2, "results")
QB_DIR = os.environ.get("QB_DIR", os.path.dirname(R2))
TAG = os.environ.get("QB_TAG", "builder")


def load_addon():
    sys.path.insert(0, QB_DIR)
    import bfa_quick_bendy as qb
    assert os.path.dirname(os.path.dirname(os.path.abspath(qb.__file__))) == os.path.abspath(QB_DIR), qb.__file__
    qb.register()
    return qb


def save(name, data):
    os.makedirs(RESULTS, exist_ok=True)
    p = os.path.join(RESULTS, "%s_%s.json" % (name, TAG))
    with open(p, "w") as f:
        json.dump(data, f, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
    print("wrote", p)


def open_fix(name):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, name + ".blend"))
    return bpy.data.objects["Rig"]


def to_mode(ob, mode):
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    if ob.mode != mode:
        bpy.ops.object.mode_set(mode=mode)


def meshes(arm):
    return sorted([o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == arm for m in o.modifiers)], key=lambda o: o.name)


def eval_verts(obs):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for ob in obs:
        eo = ob.evaluated_get(dg)
        me = eo.to_mesh()
        a = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', a)
        eo.to_mesh_clear()
        out.append((np.array(ob.matrix_world) [:3, :3] @ a.reshape(-1, 3).T).T + np.array(ob.matrix_world)[:3, 3])
    return np.concatenate(out)


def orig_verts(obs):
    out = []
    for ob in obs:
        a = np.empty(len(ob.data.vertices) * 3); ob.data.vertices.foreach_get('co', a)
        out.append((np.array(ob.matrix_world)[:3, :3] @ a.reshape(-1, 3).T).T + np.array(ob.matrix_world)[:3, 3])
    return np.concatenate(out)


def select_edit(arm, names, active=None):
    to_mode(arm, 'EDIT')
    for eb in arm.data.edit_bones:
        s = eb.name in names
        eb.select = eb.select_head = eb.select_tail = s
    if active:
        arm.data.edit_bones.active = arm.data.edit_bones[active]


def select_pose(arm, names, active=None):
    to_mode(arm, 'POSE')
    for pb in arm.pose.bones:
        pb.select = pb.name in names
    if active:
        arm.data.bones.active = arm.data.bones[active]


def push(msg="r2"):
    bpy.ops.ed.undo_push(message=msg)


def op(**kw):
    """the operator as the interface calls it: one undo push. Returns the result set as a string or the error text."""
    try:
        return str(bpy.ops.armature.bfa_quick_bendy_bone('EXEC_DEFAULT', True, **kw))
    except RuntimeError as e:
        return "RuntimeError: " + str(e).strip().replace("\n", " ")[:200]


def op_remove():
    try:
        return str(bpy.ops.armature.bfa_quick_bendy_remove('EXEC_DEFAULT', True))
    except RuntimeError as e:
        return "RuntimeError: " + str(e).strip().replace("\n", " ")[:200]


def bone_names(arm):
    if arm.mode == 'EDIT':
        return sorted(eb.name for eb in arm.data.edit_bones)
    return sorted(b.name for b in arm.data.bones)


def frame(f):
    i = math.floor(f)
    bpy.context.scene.frame_set(int(i), subframe=float(f - i))
    bpy.context.view_layer.update()


def fcurves(arm):
    ad = arm.animation_data
    act = ad.action if ad else None
    if act is None:
        return []
    if hasattr(act, "fcurves"):
        return list(act.fcurves)
    from bpy_extras import anim_utils
    cb = anim_utils.action_get_channelbag_for_slot(act, ad.action_slot)
    return list(cb.fcurves) if cb else []


def make_tube(name, pts, radius, rings, sides=8):
    """tube around a polyline (equal arclength rings)."""
    cum = [0.0]
    for a, b in zip(pts[:-1], pts[1:]):
        cum.append(cum[-1] + (b - a).length)
    tot = cum[-1]
    cl, j = [], 0
    for i in range(rings):
        s = tot * i / (rings - 1)
        while j < len(pts) - 2 and cum[j + 1] < s:
            j += 1
        f = (s - cum[j]) / max(cum[j + 1] - cum[j], 1e-12)
        cl.append(pts[j].lerp(pts[j + 1], min(max(f, 0), 1)))
    verts, faces = [], []
    for i, c in enumerate(cl):
        a = cl[max(i - 1, 0)]; b = cl[min(i + 1, len(cl) - 1)]
        t = (b - a).normalized()
        up = Vector((0, 1, 0)) if abs(t.y) < 0.9 else Vector((1, 0, 0))
        u = t.cross(up).normalized(); v = t.cross(u).normalized()
        for k in range(sides):
            ang = 2 * math.pi * k / sides
            verts.append(c + (u * math.cos(ang) + v * math.sin(ang)) * radius)
    for i in range(rings - 1):
        for k in range(sides):
            a = i * sides + k; b = i * sides + (k + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob["rings"] = rings; ob["sides"] = sides
    return ob


def build_chain_rig(points, prefix="Chain", radius=0.08, rings=80):
    """empty scene, a connected chain through `points`, a tube bound with automatic weights. Returns (arm, tube, names)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    arm_d = bpy.data.armatures.new("Rig")
    arm = bpy.data.objects.new("Rig", arm_d)
    bpy.context.scene.collection.objects.link(arm)
    to_mode(arm, 'EDIT')
    names, prev = [], None
    for i in range(len(points) - 1):
        eb = arm_d.edit_bones.new("%s.%03d" % (prefix, i + 1))
        eb.head = points[i]; eb.tail = points[i + 1]; eb.roll = 0.0
        if prev is not None:
            eb.parent = prev; eb.use_connect = True
        prev = eb; names.append(eb.name)
    to_mode(arm, 'OBJECT')
    tube = make_tube("Tube", points, radius, rings)
    bpy.ops.object.select_all(action='DESELECT')
    tube.select_set(True); arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    with bpy.context.temp_override(selected_objects=[tube, arm], active_object=arm, object=arm):
        r = bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    assert 'FINISHED' in r and tube.vertex_groups, "auto weights failed"
    return arm, tube, names
