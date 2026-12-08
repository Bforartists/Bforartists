import bpy, math, json, time, sys, os, hashlib
from mathutils import Vector, Quaternion, Euler, Matrix

def enable_addon():
    import addon_utils
    addon_utils.enable("bl_ext.user_default.mixamo_rig", default_set=True, persistent=False)

def get_rig():
    return [o for o in bpy.data.objects if o.type == "ARMATURE" and o.name.startswith("MX RIG")][0]

def bound_mesh(rig):
    return [o for o in bpy.data.objects if o.type == "MESH" and o.find_armature() == rig and o.parent_type != 'BONE']

def activate(rig):
    try:
        if bpy.context.object and bpy.context.object.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
    except Exception: pass
    for o in bpy.context.view_layer.objects: o.select_set(False)
    rig.select_set(True); bpy.context.view_layer.objects.active = rig

def deform_names(rig):
    return [b.name for b in rig.data.bones if b.use_deform]

def apply_control(rig, spec, f):
    pb = rig.pose.bones[spec["bone"]]; ax = "XYZ".index(spec["axis"])
    if spec["channel"] == "rotation":
        a = math.radians(spec["amount"]) * f
        if pb.rotation_mode == 'QUATERNION':
            v = [0, 0, 0]; v[ax] = 1; pb.rotation_quaternion = Quaternion(v, a)
        else:
            e = [0, 0, 0]; e[ax] = a; pb.rotation_euler = e
    else:
        l = [0, 0, 0]; l[ax] = spec["amount"] * f; pb.location = l

def key_control(rig, spec, frame):
    pb = rig.pose.bones[spec["bone"]]
    prop = ("rotation_quaternion" if pb.rotation_mode == 'QUATERNION' else "rotation_euler") if spec["channel"] == "rotation" else "location"
    pb.keyframe_insert(data_path=prop, frame=frame, group=pb.name)

def zero_pose(rig):
    for pb in rig.pose.bones:
        pb.location = (0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.scale = (1, 1, 1)

SWITCH_BONES = ["Ctrl_Hand_IK_Left", "Ctrl_Hand_IK_Right", "Ctrl_Foot_IK_Left", "Ctrl_Foot_IK_Right"]

def make_action(rig, cfg, key_switch, frames=(1, 11, 21), only=None):
    """key both variants' controls at 0, 0.5, 1 of the amount; the switches go IK (0) -> FK (1) by frame 21 when key_switch,
    otherwise they are only set to 1 (FK) and not keyed"""
    zero_pose(rig)
    specs = [s for i, v in enumerate(cfg["variants"]) if only is None or i == only for s in v["controls"]]
    for fr, fac in zip(frames, (0.0, 0.5, 1.0)):
        for s in specs: apply_control(rig, s, fac)
        for n in SWITCH_BONES:
            val = 0.0 if only == 0 else ((0.0 if fr < frames[-1] else 1.0) if key_switch else 1.0)
            rig.pose.bones[n]["ik_fk_switch"] = val
        bpy.context.view_layer.update()
        for s in specs: key_control(rig, s, fr)
        if key_switch and only != 0:
            for n in SWITCH_BONES: rig.pose.bones[n].keyframe_insert(data_path='["ik_fk_switch"]', frame=fr, group=n)
    return rig.animation_data.action

def record(rig, names, frames=(1, 11, 21)):
    sc = bpy.context.scene; out = {}
    for fr in frames:
        sc.frame_set(fr); bpy.context.view_layer.update()
        out[fr] = {n: [list(r) for r in (rig.matrix_world @ rig.pose.bones[n].matrix)] for n in names if n in rig.pose.bones}
    return out

def diff(a, b, names=None):
    """max translation (mm), max rotation (deg) between two records over common bones/frames"""
    mt = mr = 0.0; miss = set()
    for fr in a:
        for n in a[fr]:
            if names and n not in names: continue
            if n not in b.get(fr, {}): miss.add(n); continue
            A = Matrix(a[fr][n]); B = Matrix(b[fr][n])
            mt = max(mt, (A.translation - B.translation).length * 1000)
            q = (A.to_quaternion().inverted() @ B.to_quaternion()); mr = max(mr, math.degrees(q.angle if q.angle < math.pi else 2*math.pi - q.angle))
    return {"max_translation_mm": round(mt, 3), "max_rotation_deg": round(mr, 3), "missing": sorted(miss)}

def action_state(rig, act_name=None):
    ad = rig.animation_data
    d = {"animation_data": ad is not None, "action": (ad.action.name if ad and ad.action else None)}
    acts = {}
    for a in bpy.data.actions:
        acts[a.name] = {"users": a.users, "fake_user": a.use_fake_user, "fcurves": len(list(_fcurves(a)))}
    d["actions"] = acts
    return d

def _fcurves(a):
    try: return list(a.fcurves)
    except Exception: pass
    out = []
    for layer in a.layers:
        for strip in layer.strips:
            for cb in strip.channelbags: out += list(cb.fcurves)
    return out

def assign_action(rig, act):
    ad = rig.animation_data or rig.animation_data_create()
    ad.action = act
    try:
        if act.slots and ad.action_slot is None: ad.action_slot = act.slots[0]
    except Exception as e: pass
    return ad.action is act

def resolves(rig, act):
    ok = bad = 0
    for fc in _fcurves(act):
        try: rig.path_resolve(fc.data_path); ok += 1
        except Exception: bad += 1
    return ok, bad

def rig_summary(rig):
    pb = rig.pose.bones
    return {"bones": len(rig.data.bones), "deform": len(deform_names(rig)), "constraints": sum(len(b.constraints) for b in pb),
            "drivers": len(rig.animation_data.drivers) if rig.animation_data else 0,
            "objects": len(bpy.data.objects), "shapes": len([o for o in bpy.data.objects if o.name.startswith("cs_")]),
            "switch": {n: (pb[n]["ik_fk_switch"] if n in pb and "ik_fk_switch" in pb[n].keys() else None) for n in SWITCH_BONES},
            "mr_control_rig": "mr_control_rig" in rig.data.keys()}

def bone_geometry(rig):
    return {b.name: [tuple(b.head_local), tuple(b.tail_local), b.matrix_local.to_3x3().to_euler()[:]] for b in rig.data.bones}

def geom_diff(a, b, only=None):
    mx = 0.0; roll = 0.0; names_a = set(a) if only is None else set(only); names_b = set(b)
    for n in names_a & names_b:
        mx = max(mx, (Vector(a[n][0]) - Vector(b[n][0])).length, (Vector(a[n][1]) - Vector(b[n][1])).length)
    return {"only_in_first": sorted(names_a - names_b), "only_in_second": sorted(set(names_b) - names_a) if only is None else None, "max_head_tail_mm": round(mx * 1000, 4)}

def mesh_rest_coords(rig):
    """evaluated vertex coordinates of the bound meshes at the current pose, Armature modifier only"""
    res = {}
    for m in bound_mesh(rig):
        keep = [(md, md.show_viewport) for md in m.modifiers if md.type != 'ARMATURE']
        for md, _ in keep: md.show_viewport = False
        bpy.context.view_layer.update()
        e = m.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = e.to_mesh()
        res[m.name] = [tuple(v.co) for v in me.vertices]; e.to_mesh_clear()
        for md, v in keep: md.show_viewport = v
    bpy.context.view_layer.update()
    return res

def mesh_diff(a, b):
    mx = 0.0
    for k in a:
        if k in b and len(a[k]) == len(b[k]):
            for p, q in zip(a[k], b[k]): mx = max(mx, (Vector(p) - Vector(q)).length)
    return round(mx * 1000, 3)

def weights_hash(rig):
    h = {}
    for m in bound_mesh(rig):
        names = {g.index: g.name for g in m.vertex_groups}
        w = {}
        for v in m.data.vertices:
            for g in v.groups: w[(v.index, names[g.group])] = g.weight
        h[m.name] = w
    return h

def weights_diff(a, b):
    mx = 0.0; ndiff = 0
    for k in a:
        wa, wb = a[k], b.get(k, {})
        for key in set(wa) | set(wb):
            d = abs(wa.get(key, 0.0) - wb.get(key, 0.0)); mx = max(mx, d); ndiff += d > 1e-6
    return {"max_weight_diff": round(mx, 6), "n_entries_changed": ndiff}

def strip_control_rig(rig):
    """emulate 'the plain skeleton before Create Control Rig': keep only the deform bones, no constraints, no drivers, no control props, no widget objects"""
    activate(rig)
    ad = rig.animation_data
    if ad:
        for fc in list(ad.drivers): ad.drivers.remove(fc)
    bpy.ops.object.mode_set(mode='POSE')
    for pb in rig.pose.bones:
        while pb.constraints: pb.constraints.remove(pb.constraints[0])
    bpy.ops.object.mode_set(mode='EDIT')
    eb = rig.data.edit_bones
    for b in list(eb):
        if not b.use_deform: eb.remove(b)
    bpy.ops.object.mode_set(mode='OBJECT')
    for k in ("mr_control_rig",):
        if k in rig.data.keys(): del rig.data[k]
    for c in list(rig.data.collections_all): rig.data.collections.remove(c)
    for o in [o for o in bpy.data.objects if o.name.startswith("cs_")]:
        d = o.data; bpy.data.objects.remove(o)
        if d and d.users == 0: bpy.data.meshes.remove(d)
    zero_pose(rig)
    bpy.context.view_layer.update()

def lengthen(rig, bone_name, factor):
    activate(rig); bpy.ops.object.mode_set(mode='EDIT')
    eb = rig.data.edit_bones; b = eb[bone_name]
    delta = (b.tail - b.head) * (factor - 1.0)
    sub = []
    def walk(x):
        for c in x.children: sub.append(c); walk(c)
    walk(b)
    old = [(c, c.head.copy(), c.tail.copy()) for c in sub]; ot = b.tail.copy()
    b.tail = ot + delta
    for c, h, t in old: c.head = h + delta; c.tail = t + delta
    bpy.ops.object.mode_set(mode='OBJECT')
    return [c.name for c in sub], delta.length

def make_rig(rig, bake_anim=False):
    activate(rig)
    t = time.perf_counter()
    r = bpy.ops.mr.make_rig('EXEC_DEFAULT', bake_anim=bake_anim, ik_arms=True, ik_legs=True)
    return r, (time.perf_counter() - t) * 1000

def save_reload(path, rig_name):
    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
    return path
