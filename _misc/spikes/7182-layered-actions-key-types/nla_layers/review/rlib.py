"""Review helpers (independent of the spike's lib.py where it matters)."""
import bpy, math
import builtins, functools
builtins.print = functools.partial(builtins.print, flush=True)
from mathutils import Quaternion, Vector, Euler, Matrix

HERE = __import__("os").path.dirname(__import__("os").path.abspath(__file__))


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.frame_start, s.frame_end = 1, 50


def ev(f):
    bpy.context.scene.frame_set(int(f))
    bpy.context.view_layer.update()


def area_of(kind, ui_type=None):
    win = bpy.context.window_manager.windows[0]
    area = win.screen.areas[0]
    area.type = kind
    if ui_type:
        area.ui_type = ui_type
    region = [r for r in area.regions if r.type == 'WINDOW'][0]
    return win, area, region


def ctx(kind, obj, ui_type=None, **kw):
    win, area, region = area_of(kind, ui_type)
    return bpy.context.temp_override(window=win, area=area, region=region, active_object=obj, object=obj,
                                     selected_objects=[obj], selected_editable_objects=[obj], **kw)


def make_rig(name="Rig"):
    """4-bone chain with bent rest pose, mixed rotation modes."""
    arm = bpy.data.armatures.new(name)
    ob = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    spec = [("root", (0, 0, 0), (0, 0, 1), None),
            ("spine", (0, 0, 1), (0.3, 0.2, 2), "root"),
            ("arm", (0.3, 0.2, 2), (1.2, 0.1, 2.3), "spine"),
            ("hand", (1.2, 0.1, 2.3), (1.6, -0.3, 2.2), "arm")]
    for n, h, t, p in spec:
        b = arm.edit_bones.new(n)
        b.head, b.tail = h, t
        if p:
            b.parent = arm.edit_bones[p]
            b.use_connect = False
    bpy.ops.object.mode_set(mode='OBJECT')
    ob.pose.bones["root"].rotation_mode = 'XYZ'
    ob.pose.bones["spine"].rotation_mode = 'QUATERNION'
    ob.pose.bones["arm"].rotation_mode = 'XYZ'
    ob.pose.bones["hand"].rotation_mode = 'QUATERNION'
    return ob


def rot_attr(pb):
    return "rotation_quaternion" if pb.rotation_mode == 'QUATERNION' else "rotation_euler"


def new_action(name, ob, curves):
    """curves {(path, idx): [(frame, value), ...]} ; BEZIER default interpolation."""
    act = bpy.data.actions.new(name)
    slot = act.slots.new(id_type='OBJECT', name=ob.name)
    strip = act.layers.new("Layer").strips.new(type='KEYFRAME')
    cb = strip.channelbag(slot, ensure=True)
    for (p, i), keys in curves.items():
        fc = cb.fcurves.new(p, index=i)
        for f, v in keys:
            fc.keyframe_points.insert(f, v)
    return act, slot


def bone_curves(bone, attr, keys):
    """keys [(frame, tuple)]"""
    n = len(keys[0][1])
    return {('pose.bones["%s"].%s' % (bone, attr), i): [(f, v[i]) for f, v in keys] for i in range(n)}


def add_track(ad, act, slot, name, blend='COMBINE', influence=None, start=1):
    tr = ad.nla_tracks.new()
    tr.name = name
    st = tr.strips.new(name, start, act)
    if st.action_slot != slot:
        st.action_slot = slot
    st.blend_type = blend
    st.extrapolation = 'HOLD'
    if influence is not None:
        st.influence = influence
        st.use_animated_influence = True   # creates F-curve with one key holding the value
    return tr, st


def select_strip(ad, tr, st):
    for t in ad.nla_tracks:
        t.select = False
        for s in t.strips:
            s.select = False
    ad.nla_tracks.active = tr
    tr.select = True
    st.select = True


def channels(ob):
    out = {}
    for pb in ob.pose.bones:
        out[pb.name] = (tuple(pb.location), tuple(getattr(pb, rot_attr(pb))), tuple(pb.scale))
    return out


def mats(ob):
    return {pb.name: pb.matrix.copy() for pb in ob.pose.bones}


def rot_err_deg(a, b):
    if len(a) == 4:
        d = abs(Quaternion(a).normalized().dot(Quaternion(b).normalized()))
        return math.degrees(2 * math.acos(min(1.0, d)))
    qa = Euler(a).to_quaternion(); qb = Euler(b).to_quaternion()
    return math.degrees(2 * math.acos(min(1.0, abs(qa.dot(qb)))))


def max_err(ch_a, ch_b, bones=None):
    worst = 0.0
    for n in (bones or ch_a):
        la, ra, sa = ch_a[n]; lb, rb, sb = ch_b[n]
        worst = max(worst, max(abs(x - y) for x, y in zip(la, lb)), max(abs(x - y) for x, y in zip(sa, sb)),
                    rot_err_deg(ra, rb) / 57.3)
    return worst


def mat_err(ma, mb):
    return max(max(abs(x - y) for ra, rb in zip(ma[n], mb[n]) for x, y in zip(ra, rb)) for n in ma)


def ref_mats(ob, chans):
    """Matrices of a static copy of the rig posed with the given local channels."""
    ref = ob.copy()
    ref.animation_data_clear()
    bpy.context.scene.collection.objects.link(ref)
    for n, (l, r, s) in chans.items():
        pb = ref.pose.bones[n]
        pb.location = l; setattr(pb, rot_attr(pb), r); pb.scale = s
    bpy.context.view_layer.update()
    m = mats(ref)
    bpy.data.objects.remove(ref)
    return m


def show(label, ok, extra=""):
    print("%s %s %s" % ("PASS" if ok else "FAIL", label, extra))
    return ok
