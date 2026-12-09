import bpy, math, time
from mathutils import Quaternion, Vector

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 100

def new_empty(name="Obj"):
    o = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    return o

def new_armature(name="Rig", nbones=1, chain=True):
    arm = bpy.data.armatures.new(name)
    ao = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(ao)
    bpy.context.view_layer.objects.active = ao
    ao.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    prev = None
    for i in range(nbones):
        b = arm.edit_bones.new("b%d" % i)
        if chain:
            b.head = (0, 0, i * 0.1); b.tail = (0, 0, i * 0.1 + 0.1)
            if prev: b.parent = prev
            prev = b
        else:
            b.head = (i * 0.1, 0, 0); b.tail = (i * 0.1, 0, 0.1)
    bpy.ops.object.mode_set(mode='OBJECT')
    return ao

def make_action(name, target, curves, id_type='OBJECT'):
    """curves: {(data_path, index): value | [(frame,value),...]}"""
    act = bpy.data.actions.new(name)
    slot = act.slots.new(id_type=id_type, name=target.name)
    layer = act.layers.new("Layer")
    strip = layer.strips.new(type='KEYFRAME')
    cb = strip.channelbag(slot, ensure=True)
    for (path, idx), v in curves.items():
        fc = cb.fcurves.new(path, index=idx)
        kps = v if isinstance(v, list) else [(1, v), (100, v)]
        for f, val in kps:
            kp = fc.keyframe_points.insert(f, val); kp.interpolation = 'LINEAR'
    return act, slot

def add_strip(ad, act, slot=None, start=1, blend='REPLACE', influence=1.0, name=None, track=None, extrapolation=None):
    tr = track or ad.nla_tracks.new()
    st = tr.strips.new(name or act.name, start, act)
    if slot is not None and st.action_slot != slot:
        st.action_slot = slot
    st.blend_type = blend
    if influence != 1.0: set_influence(st, influence)
    if extrapolation: st.extrapolation = extrapolation
    return tr, st

def ev(frame=10):
    bpy.context.scene.frame_set(int(frame))
    bpy.context.view_layer.update()

def close(a, b, tol=1e-4):
    return all(abs(x - y) <= tol for x, y in zip(a, b))

def verdict(label, measured, predicted, tol=1e-4):
    m = list(measured); p = list(predicted)
    ok = close(m, p, tol)
    print("%s %s | measured=%s predicted=%s" % ("PASS" if ok else "FAIL", label,
          [round(x, 5) for x in m], [round(x, 5) for x in p]))
    return ok

def attempt(label, fn):
    try:
        r = fn(); print("PASS", label, "->", r); return r
    except Exception as e:
        print("REFUSED/FAIL", label, "|", repr(str(e)).strip())
        return None

def set_influence(st, v):
    """strip.influence alone is overwritten at eval unless use_animated_influence is on (anim_sys.cc:753)."""
    if not st.use_animated_influence:
        st.influence = v
        st.use_animated_influence = True
    fc = [f for f in st.fcurves if f.data_path == "influence"][0]
    for kp in fc.keyframe_points:
        kp.co[1] = v
        kp.handle_left[1] = v; kp.handle_right[1] = v
    fc.update()
    st.influence = v
