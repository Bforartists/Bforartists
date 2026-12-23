# #7179 final check: shared helpers. Own code of the final reviewer. Must never save over a rig file.
import bpy, sys, os, math
from mathutils import Matrix, Vector, Quaternion
A = sys.argv[sys.argv.index("--") + 1:]
sys.path.insert(0, A[0])
import rig_guess, bfa_rig_ops as O


def rig_of():
    c = [o for o in bpy.data.objects if o.type == 'ARMATURE' and "META" not in o.name[:5]]
    return max(c, key=lambda o: len(o.data.bones))


def up(r):
    r.update_tag(); bpy.context.view_layer.update()


def fr(x):
    bpy.context.scene.frame_set(int(math.floor(x)), subframe=x - math.floor(x))


def start(path):
    bpy.ops.wm.open_mainfile(filepath=path, use_scripts=False)
    r = rig_of()
    bpy.context.view_layer.objects.active = r
    r.hide_set(False); r.select_set(True)
    for o in bpy.data.objects:
        if o.type == 'MESH':
            for m in o.modifiers: m.show_viewport = False
    bpy.ops.object.mode_set(mode='POSE')
    return r


def rp(p):
    return {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(p.rotation_mode, "rotation_euler")


def snap(r):
    return {p.name: (p.head.copy(), p.tail.copy(), p.matrix.to_quaternion()) for p in r.pose.bones if p.bone.use_deform}


def film(r, frames):
    back, out = bpy.context.scene.frame_current, {}
    for x in frames:
        fr(x); out[x] = snap(r)
    fr(back)
    return out


def gap(a, b):
    mm = deg = 0.0
    for n, (h, t, q) in a.items():
        h2, t2, q2 = b[n]
        mm = max(mm, (h - h2).length * 1000, (t - t2).length * 1000)
        w = q.rotation_difference(q2).angle
        deg = max(deg, math.degrees(min(w, 2 * math.pi - w)))
    return mm, deg


def gaps(a, b, pick):
    g = [gap(a[x], b[x]) for x in a if pick(x)]
    return [round(max(v[i] for v in g), 4) for i in (0, 1)] if g else None


def curves(r):
    ad = r.animation_data
    if not ad or not ad.action: return {}
    return {(f.data_path, f.array_index): [(round(k.co.x, 4), round(k.co.y, 5), k.interpolation) for k in f.keyframe_points]
            for l in ad.action.layers for s in l.strips for cb in s.channelbags for f in cb.fcurves}


def spin(r, name, axis, deg):
    p = r.pose.bones[name]; up(r)
    M = p.matrix.copy(); h = M.translation.copy()
    O.set_matrix(r, p, Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-h) @ M)


KEYS = ((3, 15, (0.3, 1, 0), 20, 'BEZIER'), (17, -25, (1, 0.2, 0.4), 55, 'ELASTIC'), (29, 30, (0, 0.5, 1), 35, 'LINEAR'), (44, -10, (1, 0, 1), 65, 'BEZIER'))


def animate(r, l):
    """my own FK poses: a free axis swing of the upper bone, hinge bend of the middle one, a small end turn"""
    pb = r.pose.bones
    sb = pb[l["switch_bone"]]; sp = l["switch_prop"]
    sb[sp] = type(sb[sp])(l["fk_value"]); up(r)
    fk = [n for n in l["fk_controls"] if n]
    c = l["solver_chain"]; B = r.data.bones
    j = [B[c[0]].head_local, B[c[1]].head_local, B[c[-1]].tail_local]
    hinge = (j[1] - j[0]).cross(j[2] - j[1]).normalized()
    for f, a, ax, bend, ip in KEYS:
        for n in fk: pb[n].matrix_basis = Matrix()
        spin(r, fk[0], Vector(ax).normalized(), a)
        R = pb[fk[0]].matrix.to_3x3() @ B[fk[0]].matrix_local.to_3x3().inverted()
        spin(r, fk[1], (R @ hinge).normalized(), bend)
        if len(fk) > 2: spin(r, fk[2], (R @ hinge).normalized(), 12 if f % 2 else -12)
        for n in fk:
            p = pb[n]; p.location = (0, 0, 0); p.scale = (1, 1, 1)
            p.keyframe_insert(rp(p), frame=f, group=n)
    for l_ in r.animation_data.action.layers:
        for s in l_.strips:
            for cb in s.channelbags:
                for fc in cb.fcurves:
                    for k in fc.keyframe_points:
                        for f, *_, ip in KEYS:
                            if abs(k.co.x - f) < .01: k.interpolation = ip
    fr(3)


def switch(mode, keying='AUTO', **kw):
    O.LAST.clear()
    try:
        return list(bpy.ops.bfa_rig.switch_ikfk('EXEC_DEFAULT', True, mode=mode, keying=keying, **kw))[0]
    except RuntimeError as e:
        return "ERROR " + str(e).strip()
