"""Shared helpers for the Quick Bendy Bone tests (headless, no GPU).
Purpose: build the test rigs, load the add-on from the work folder, evaluate the deformed mesh, measure cross-sections.
Used by make_fixtures.py and t*.py. Run only through run_bfa.sh (see the work folder)."""
import os, sys, json, math
import numpy as np
import bpy
from mathutils import Vector, Matrix

WORK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLEND = os.path.join(WORK, "blend")
RESULTS = os.path.join(WORK, "results")


def load_addon():
    if WORK not in sys.path:
        sys.path.insert(0, WORK)
    import bfa_quick_bendy as qb
    return qb


def args():
    a = sys.argv
    return a[a.index("--") + 1:] if "--" in a else []


def save_json(name, data):
    os.makedirs(RESULTS, exist_ok=True)
    with open(os.path.join(RESULTS, name), "w") as f:
        json.dump(data, f, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))


# ------------------------------------------------------------ building
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def path_points(kind, length=3.0, n=200):
    """sample points of a centre path: 'straight' along Z, 's' an S curve in the XZ plane"""
    pts = []
    for i in range(n + 1):
        t = i / n
        z = t * length
        x = 0.0 if kind == 'straight' else 0.35 * math.sin(2 * math.pi * t)
        pts.append(Vector((x, 0.0, z)))
    return pts


def resample(points, count):
    """points along a polyline at equal arclength: count+1 points"""
    cum = [0.0]
    for a, b in zip(points[:-1], points[1:]):
        cum.append(cum[-1] + (b - a).length)
    tot = cum[-1]
    out, j = [], 0
    for i in range(count + 1):
        s = tot * i / count
        while j < len(points) - 2 and cum[j + 1] < s:
            j += 1
        f = (s - cum[j]) / max(cum[j + 1] - cum[j], 1e-12)
        out.append(points[j].lerp(points[j + 1], min(max(f, 0), 1)))
    return out


def make_tube(name, pts, radius, rings, sides=8):
    """tube mesh around the polyline `pts`: `rings` cross-section rings, `sides` vertices each. Object props record the layout."""
    cl = resample(pts, rings - 1)
    verts, faces = [], []
    t_prev = None
    up = Vector((0, 1, 0))
    for i, c in enumerate(cl):
        a = cl[max(i - 1, 0)]; b = cl[min(i + 1, len(cl) - 1)]
        t = (b - a).normalized()
        u = t.cross(up)
        if u.length < 1e-6:
            u = t.cross(Vector((1, 0, 0)))
        u.normalize()
        v = t.cross(u).normalized()
        for j in range(sides):
            ang = 2 * math.pi * j / sides
            verts.append(c + (u * math.cos(ang) + v * math.sin(ang)) * radius)
    for i in range(rings - 1):
        for j in range(sides):
            a = i * sides + j; b = i * sides + (j + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob["rings"] = rings
    ob["sides"] = sides
    return ob


def make_armature(name, chains, mirror=False):
    """chains: list of (names, points) where points has len(names)+1; names[i] spans points[i]..points[i+1].
    Each chain's bones are connected; an optional 3rd item gives the parent bone of the first bone
    and a 4th item the connected-to-parent flag."""
    arm = bpy.data.armatures.new(name)
    ob = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for ch in chains:
        names, pts = ch[0], ch[1]
        parent = ch[2] if len(ch) > 2 else None
        conn = ch[3] if len(ch) > 3 else False
        prev = None
        for i, n in enumerate(names):
            eb = arm.edit_bones.new(n)
            eb.head = pts[i]; eb.tail = pts[i + 1]
            eb.roll = 0.0
            if prev is not None:
                eb.parent = prev; eb.use_connect = True
            elif parent:
                eb.parent = arm.edit_bones[parent]; eb.use_connect = conn
            prev = eb
    arm.use_mirror_x = mirror
    bpy.ops.object.mode_set(mode='OBJECT')
    return ob


def bind_auto(arm_ob, mesh_obs):
    """automatic weights (bone heat). Raises when it fails."""
    for m in mesh_obs:
        bpy.ops.object.select_all(action='DESELECT')
        m.select_set(True)
        arm_ob.select_set(True)
        bpy.context.view_layer.objects.active = arm_ob
        with bpy.context.temp_override(selected_objects=[m, arm_ob], active_object=arm_ob, object=arm_ob):
            r = bpy.ops.object.parent_set(type='ARMATURE_AUTO')
        if 'FINISHED' not in r or not m.vertex_groups:
            raise RuntimeError("auto weights failed for " + m.name)


# ------------------------------------------------------------ evaluating
def eval_verts(ob):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    eo = ob.evaluated_get(dg)
    me = eo.to_mesh()
    a = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get('co', a)
    eo.to_mesh_clear()
    return a.reshape(-1, 3)


def orig_verts(ob):
    a = np.empty(len(ob.data.vertices) * 3)
    ob.data.vertices.foreach_get('co', a)
    return a.reshape(-1, 3)


def ring_angles(V, rings, sides):
    """For a tube: angle (degrees) between the planes of neighbouring rings, from each ring's normal (SVD of the ring vertices).
    Returns the array of angles (rings-1 values)."""
    R = V.reshape(rings, sides, 3)
    normals = []
    for r in R:
        c = r.mean(0)
        u, s, vt = np.linalg.svd(r - c)
        normals.append(vt[2])
    out = []
    for a, b in zip(normals[:-1], normals[1:]):
        cosang = abs(float(np.dot(a, b)))
        out.append(math.degrees(math.acos(min(1.0, cosang))))
    return np.array(out)


def ring_centres(V, rings, sides):
    return V.reshape(rings, sides, 3).mean(1)


def select_edit(arm_ob, names, active=None):
    bpy.context.view_layer.objects.active = arm_ob
    arm_ob.select_set(True)
    if arm_ob.mode != 'EDIT':
        bpy.ops.object.mode_set(mode='EDIT')
    for eb in arm_ob.data.edit_bones:
        s = eb.name in names
        eb.select = eb.select_head = eb.select_tail = s
    if active:
        arm_ob.data.edit_bones.active = arm_ob.data.edit_bones[active]


def to_mode(ob, mode):
    bpy.context.view_layer.objects.active = ob
    if ob.mode != mode:
        bpy.ops.object.mode_set(mode=mode)


def dump_state(arm_ob, mesh_obs):
    """A full comparable dump: bones (head, tail, roll, parent, flags, bbone settings, collections, constraints),
    vertex group names + all weights, bone collections, objects and shape data."""
    to_mode(arm_ob, 'OBJECT')
    d = {"bones": {}, "colls": {}, "meshes": {}}
    arm = arm_ob.data
    for b in arm.bones:
        pb = arm_ob.pose.bones[b.name]
        d["bones"][b.name] = dict(
            head=[round(x, 6) for x in b.head_local], tail=[round(x, 6) for x in b.tail_local],
            parent=b.parent.name if b.parent else None, connect=b.use_connect, deform=b.use_deform,
            seg=b.bbone_segments, ein=round(b.bbone_easein, 6), eout=round(b.bbone_easeout, 6),
            hs=b.bbone_handle_type_start, he=b.bbone_handle_type_end,
            chs=b.bbone_custom_handle_start.name if b.bbone_custom_handle_start else None,
            che=b.bbone_custom_handle_end.name if b.bbone_custom_handle_end else None,
            colls=sorted(c.name for c in b.collections),
            cons=[(c.type, c.name, c.subtarget) for c in pb.constraints],
            shape=pb.custom_shape.name if pb.custom_shape else None)
    d["colls"] = {c.name: sorted(b.name for b in c.bones) for c in arm.collections_all}
    for m in mesh_obs:
        vg = {g.index: g.name for g in m.vertex_groups}
        w = {}
        for v in m.data.vertices:
            for g in v.groups:
                w.setdefault(vg[g.group], {})[v.index] = round(g.weight, 6)
        d["meshes"][m.name] = dict(groups=[g.name for g in m.vertex_groups], weights=w)
    d["objects"] = sorted(o.name for o in bpy.data.objects)
    d["display"] = arm.display_type
    return d


# ------------------------------------------------------------ bending poses (T2, T3, T7, Q2)
def bend_plain(arm_ob, names, theta, axis=Vector((0, 1, 0))):
    """Pose the plain chain as a discrete arc: bone i is turned by theta*(i+1)/n about the world `axis` (armature space).
    Returns (joint_positions[n+1], joint_rotations[n+1]) of the posed chain (rotation 3x3 matrices; interior joints blend both bones)."""
    to_mode(arm_ob, 'POSE')
    n = len(names)
    from mathutils import Quaternion
    rest = [arm_ob.data.bones[nm] for nm in names]
    pos = [rest[0].head_local.copy()]
    rots = []
    for i, nm in enumerate(names):
        R = Matrix.Rotation(theta * (i + 1) / n, 3, axis)
        M3 = R @ rest[i].matrix_local.to_3x3()
        M = Matrix.Translation(pos[-1]).to_4x4() @ M3.to_4x4()
        pb = arm_ob.pose.bones[nm]
        pb.matrix = M
        bpy.context.view_layer.update()
        rots.append(R)
        pos.append(pos[-1] + (M3 @ Vector((0, rest[i].length, 0))))
    joint_rot = [rots[0]]
    for k in range(1, n):
        joint_rot.append(rots[k - 1].to_quaternion().slerp(rots[k].to_quaternion(), 0.5).to_matrix())
    joint_rot.append(rots[-1])
    return pos, joint_rot


def pose_controls(arm_ob, ctrl_names, joint_idx, pos, joint_rot):
    """Put the controls at the plain chain's posed joints: control j goes to joint joint_idx[j] (position and turn)."""
    to_mode(arm_ob, 'POSE')
    for cn, k in zip(ctrl_names, joint_idx):
        pb = arm_ob.pose.bones[cn]
        rest3 = pb.bone.matrix_local.to_3x3()
        M = Matrix.Translation(pos[k]).to_4x4() @ (joint_rot[k] @ rest3).to_4x4()
        pb.matrix = M
        bpy.context.view_layer.update()


def reset_pose(arm_ob):
    to_mode(arm_ob, 'POSE')
    for pb in arm_ob.pose.bones:
        pb.location = (0, 0, 0)
        pb.rotation_mode = 'QUATERNION'
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.scale = (1, 1, 1)
    bpy.context.view_layer.update()


def convert(arm_ob, names=None, **kw):
    """select `names` (default all bones) in Edit Mode and run the operator with undo pushing; leaves Object Mode."""
    to_mode(arm_ob, 'EDIT')
    allnames = {b.name for b in arm_ob.data.edit_bones}
    select_edit(arm_ob, set(names) if names else allnames)
    r = bpy.ops.armature.bfa_quick_bendy_bone('EXEC_DEFAULT', True, **kw)
    to_mode(arm_ob, 'OBJECT')
    return r
