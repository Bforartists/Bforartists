"""Shared helpers for the 7180 retarget / path comparison. Run inside Bforartists or Blender (headless)."""
import bpy, math, json, os, time, sys
from mathutils import Vector, Matrix

ROOT = r"D:\bfa_spikes_work\7180-addon-comparison"
M2M = r"C:\3D_Stuff\bfa_spikes\7181-mesh2motion\decoded\human\animations"
M2M_MODEL = r"C:\3D_Stuff\bfa_spikes\7181-mesh2motion\decoded\human\model.glb"
MIX = r"D:\LIBRARY\RIGS\Mixamo"
BODYMECH = r"D:\LIBRARY\RIGS\Body Mechanics Rigs CC0.blend"

def _ext(d, ua, fa, th, sh):
    for sd in 'LR':
        d['ua'+sd] = ua[sd]; d['fa'+sd] = fa[sd]; d['th'+sd] = th[sd]; d['sh'+sd] = sh[sd]
    return d
MARK = {
 'mixamo': dict(hips='mixamorig:Hips', head='mixamorig:Head', handL='mixamorig:LeftHand', handR='mixamorig:RightHand', footL='mixamorig:LeftFoot', footR='mixamorig:RightFoot'),
 'm2m':    dict(hips='pelvis', head='head', handL='hand_l', handR='hand_r', footL='foot_l', footR='foot_r'),
 'rigify': dict(hips='DEF-spine', head='DEF-spine.006', handL='DEF-hand.L', handR='DEF-hand.R', footL='DEF-foot.L', footR='DEF-foot.R'),
}

_ext(MARK['mixamo'], dict(L='mixamorig:LeftArm',R='mixamorig:RightArm'), dict(L='mixamorig:LeftForeArm',R='mixamorig:RightForeArm'), dict(L='mixamorig:LeftUpLeg',R='mixamorig:RightUpLeg'), dict(L='mixamorig:LeftLeg',R='mixamorig:RightLeg'))
_ext(MARK['m2m'], dict(L='upperarm_l',R='upperarm_r'), dict(L='lowerarm_l',R='lowerarm_r'), dict(L='thigh_l',R='thigh_r'), dict(L='calf_l',R='calf_r'))
_ext(MARK['rigify'], dict(L='DEF-upper_arm.L',R='DEF-upper_arm.R'), dict(L='DEF-forearm.L',R='DEF-forearm.R'), dict(L='DEF-thigh.L',R='DEF-thigh.R'), dict(L='DEF-shin.L',R='DEF-shin.R'))

MARK['bc'] = dict(hips='hips', head='head', handL='hand.def-L', handR='hand.def-R', footL='foot.def-L', footR='foot.def-R')
_ext(MARK['bc'], dict(L='upperarm.def-L',R='upperarm.def-R'), dict(L='forearm.def-L',R='forearm.def-R'), dict(L='thigh.def-L',R='thigh.def-R'), dict(L='shin.def-L',R='shin.def-R'))

def _m(o, fam):
    m = MARK[fam]
    if fam == 'mixamo':
        pre = next((b.name.split(':')[0] for b in o.data.bones if b.name.endswith(':Hips')), 'mixamorig')
        if pre != 'mixamorig':
            m = {k: v.replace('mixamorig:', pre + ':') for k, v in m.items()}
    return m

def reset():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    for a in list(bpy.data.actions): bpy.data.actions.remove(a)

def arms():
    return [o for o in bpy.data.objects if o.type == 'ARMATURE']

def import_any(path):
    before = set(bpy.data.objects)
    if path.lower().endswith('.fbx'): bpy.ops.import_scene.fbx(filepath=path)
    else: bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before]

def delete_objs(objs):
    for o in objs:
        bpy.data.objects.remove(o, do_unlink=True)

def make_rigify():
    import addon_utils
    addon_utils.enable('rigify', default_set=True, persistent=False)
    bpy.ops.object.armature_human_metarig_add()
    meta = bpy.data.objects['metarig']
    bpy.context.view_layer.objects.active = meta
    meta.select_set(True)
    bpy.ops.pose.rigify_generate()
    rig = bpy.data.objects['rig']
    bpy.data.objects.remove(meta)
    return rig

def load_source(key):
    """returns (armature object, family). Strips meshes."""
    path = {'mixamo_walk': MIX + r"\Animations\F_Walking.fbx", 'mixamo_run': MIX + r"\Animations\F_Fast Run.fbx",
            'm2m_walk': M2M + r"\walk.glb", 'm2m_run': M2M + r"\run-female.glb"}[key]
    objs = import_any(path)
    a = [o for o in objs if o.type == 'ARMATURE'][0]
    delete_objs([o for o in objs if o.type != 'ARMATURE'])
    a.name = 'SRC_' + key
    return a, ('mixamo' if key.startswith('mixamo') else 'm2m')

def load_target(key):
    """returns (armature object, family). Must be called with the right file state."""
    if key == 'rigify':
        r = make_rigify(); r.name = 'TGT_rigify'; return r, 'rigify'
    if key == 'jack':
        for o in list(bpy.data.objects):
            if o.name not in ('Jack Controls', 'Jack'):
                bpy.data.objects.remove(o, do_unlink=True)
        o = bpy.data.objects['Jack Controls']; o.name = 'TGT_jack'; return o, 'rigify'
    if key == 'ch29':
        objs = import_any(MIX + r"\Ch29_nonPBR.fbx")
        a = [o for o in objs if o.type == 'ARMATURE'][0]
        if a.animation_data: a.animation_data.action = None
        a.name = 'TGT_ch29'; return a, 'mixamo'
    if key == 'bcrig':
        sys.path.insert(0, ROOT + "/addons/pr7088_boneforge_parent")
        from boneforge.autorig import rig_build
        arm = bpy.data.armatures.new("TGT_bcrig"); ob = bpy.data.objects.new("TGT_bcrig", arm); bpy.context.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob; ob.select_set(True)
        rig_build.build_control_rig(ob)
        return ob, 'bc'
    if key == 'm2mhuman':
        objs = import_any(M2M_MODEL)
        a = [o for o in objs if o.type == 'ARMATURE'][0]
        a.name = 'TGT_m2mhuman'; return a, 'm2m'
    raise KeyError(key)

def open_target_file(key):
    if key == 'jack':
        bpy.ops.wm.open_mainfile(filepath=BODYMECH, load_ui=False)
    else:
        reset()

def action_of(o):
    ad = o.animation_data
    return ad.action if ad else None

def frame_range_of(act):
    r = act.frame_range
    return int(round(r[0])), int(round(r[1]))

def wpos(o, name):
    pb = o.pose.bones[name]
    return o.matrix_world @ pb.head

def heading_basis(o, fam, rest=True):
    """rest-pose basis (right-handed, z up): x = lateral (R->L foot), y = facing."""
    m = _m(o, fam)
    ob = o.data.bones
    mw = o.matrix_world
    fl = mw @ ob[m['footL']].head_local; fr = mw @ ob[m['footR']].head_local
    lat = Vector((fl.x - fr.x, fl.y - fr.y, 0)).normalized()
    face = Vector((0, 0, 1)).cross(lat) * -1  # y = z x x ... keep right-handed: x=lat, z=up, y=z cross x
    face = Vector((0, 0, 1)).cross(lat)
    return Matrix((lat, face, Vector((0, 0, 1)))).transposed()  # columns: lat, face, up

def rest_size(o, fam):
    m = _m(o, fam); ob = o.data.bones; mw = o.matrix_world
    hip = mw @ ob[m['hips']].head_local
    head = mw @ ob[m['head']].tail_local
    foot = min((mw @ ob[m['footL']].head_local).z, (mw @ ob[m['footR']].head_local).z)
    return dict(height=head.z - foot, leg=hip.z - foot, hips_z=hip.z)

def rest_pos(o, fam):
    m = _m(o, fam); mw = o.matrix_world
    return {k: list(mw @ o.data.bones[n].head_local) for k, n in m.items()}

def sample(o, fam, f0, f1):
    """world positions of markers for frames f0..f1 (needs object evaluated: frame_set)."""
    sc = bpy.context.scene
    m = _m(o, fam)
    out = {k: [] for k in m}
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        for k, n in m.items():
            out[k].append(list(wpos(o, n)))
    return out

def count_keys(act):
    """fcurves/keys of an action, working with layered actions (no action.fcurves)."""
    n = 0; k = 0
    try:
        for layer in act.layers:
            for strip in layer.strips:
                for cb in strip.channelbags:
                    for fc in cb.fcurves:
                        n += 1; k += len(fc.keyframe_points)
    except AttributeError:
        for fc in act.fcurves:
            n += 1; k += len(fc.keyframe_points)
    return n, k

def metrics(src_pos, src_size, src_basis, tgt_pos, tgt_size, tgt_basis, src_rest=None, tgt_rest=None):
    """Compare marker tracks. Both are lists per frame (same frame count)."""
    import statistics as st
    nF = len(src_pos['hips'])
    Hs, Ht = src_size['height'], tgt_size['height']
    ratio = Ht / Hs
    def rel(pos, basis, k, i):
        v = Vector(pos[k][i]) - Vector(pos['hips'][i])
        return basis.transposed() @ v
    errs = {}
    for k in ('handL', 'handR', 'footL', 'footR', 'head'):
        e = []
        for i in range(nF):
            a = rel(src_pos, src_basis, k, i) * ratio
            b = rel(tgt_pos, tgt_basis, k, i)
            e.append((a - b).length)
        errs[k] = dict(mean_mm=1000 * st.mean(e), max_mm=1000 * max(e), mean_pct_height=100 * st.mean(e) / Ht)
        if src_rest and tgt_rest:
            rs = src_basis.transposed() @ (Vector(src_rest[k]) - Vector(src_rest['hips']))
            rt = tgt_basis.transposed() @ (Vector(tgt_rest[k]) - Vector(tgt_rest['hips']))
            e2 = []
            for i in range(nF):
                a = (rel(src_pos, src_basis, k, i) - rs) * ratio
                b = rel(tgt_pos, tgt_basis, k, i) - rt
                e2.append((a - b).length)
            errs[k]['posedelta_mean_mm'] = 1000 * st.mean(e2); errs[k]['posedelta_max_mm'] = 1000 * max(e2); errs[k]['posedelta_mean_pct_height'] = 100 * st.mean(e2) / Ht
    # foot sliding while source foot is planted
    slide = {}
    for k in ('footL', 'footR'):
        zs = [p[2] for p in src_pos[k]]
        zmin = min(zs)
        planted = []
        for i in range(1, nF):
            dz = zs[i] - zmin
            dx = Vector(src_pos[k][i][:2]) - Vector(src_pos[k][i - 1][:2])
            if dz < 0.04 * Hs and dx.length < 0.012 * Hs:
                planted.append(i)
        tz = [p[2] for p in tgt_pos[k]]
        # target floor reference: lowest ankle during planted frames, else global min
        tdisp = []; sdisp = []
        for i in planted:
            tdisp.append((Vector(tgt_pos[k][i][:2]) - Vector(tgt_pos[k][i - 1][:2])).length)
            sdisp.append((Vector(src_pos[k][i][:2]) - Vector(src_pos[k][i - 1][:2])).length)
        slide[k] = dict(planted_frames=len(planted),
                        tgt_slide_mm_per_frame=1000 * st.mean(tdisp) if tdisp else None,
                        tgt_slide_pct_height_per_frame=100 * st.mean(tdisp) / Ht if tdisp else None,
                        src_slide_mm_per_frame=1000 * st.mean(sdisp) if sdisp else None,
                        tgt_ankle_z_min_mm=1000 * min(tz), tgt_ankle_z_planted_mean_mm=1000 * st.mean([tz[i] for i in planted]) if planted else None,
                        )
        if src_rest and tgt_rest and planted:
            sz = st.mean([src_pos[k][i][2] for i in planted]) - src_rest[k][2]
            tzp = st.mean([tgt_pos[k][i][2] for i in planted]) - tgt_rest[k][2]
            slide[k]['planted_ankle_height_above_rest_mm_src_scaled'] = 1000 * sz * ratio
            slide[k]['planted_ankle_height_above_rest_mm_tgt'] = 1000 * tzp
            slide[k]['floor_offset_mm'] = 1000 * (tzp - sz * ratio)
    # root travel
    def path(pos):
        return sum((Vector(pos['hips'][i][:2]) - Vector(pos['hips'][i - 1][:2])).length for i in range(1, nF))
    travel = dict(src_m=path(src_pos), tgt_m=path(tgt_pos), expected_tgt_m=path(src_pos) * ratio)
    limbs = {}
    chains = dict(upperarm=('ua','fa'), forearm=('fa','hand'), thigh=('th','sh'), shin=('sh','foot'))
    for nm, (a0, a1) in chains.items():
        for sd in 'LR':
            ka = a0 + sd; kb = a1 + sd
            def dirs(pos, basis):
                return [(basis.transposed() @ (Vector(pos[kb][i]) - Vector(pos[ka][i]))).normalized() for i in range(nF)]
            ds = dirs(src_pos, src_basis); dt = dirs(tgt_pos, tgt_basis)
            raw = [math.degrees(ds[i].angle(dt[i], 0)) for i in range(nF)]
            ent = dict(raw_mean_deg=st.mean(raw), raw_max_deg=max(raw))
            if src_rest and tgt_rest:
                rs = (src_basis.transposed() @ (Vector(src_rest[kb]) - Vector(src_rest[ka]))).normalized()
                rt = (tgt_basis.transposed() @ (Vector(tgt_rest[kb]) - Vector(tgt_rest[ka]))).normalized()
                e = []
                for i in range(nF):
                    qs = rs.rotation_difference(ds[i]); qt = rt.rotation_difference(dt[i])
                    e.append(math.degrees(qs.rotation_difference(qt).angle))
                ent['posedelta_mean_deg'] = st.mean(e); ent['posedelta_max_deg'] = max(e)
            limbs[nm + sd] = ent
    return dict(limb_direction_error=limbs, frames=nF, height_ratio=ratio, end_effector_error=errs, foot_slide=slide, root_travel=travel,
                src_height_m=Hs, tgt_height_m=Ht)

def snapshot_data():
    d = {}
    for attr in ('objects', 'actions', 'armatures', 'meshes', 'texts', 'collections', 'node_groups', 'materials', 'cameras'):
        d[attr] = sorted(x.name for x in getattr(bpy.data, attr))
    return d

def leftovers(tgt, before):
    after = snapshot_data()
    diff = {k: dict(added=sorted(set(after[k]) - set(before[k])), removed=sorted(set(before[k]) - set(after[k]))) for k in after}
    diff = {k: v for k, v in diff.items() if v['added'] or v['removed']}
    sc = bpy.context.scene
    info = dict(datablock_diff=diff,
        scene_custom_props=[k for k in sc.keys() if not k.startswith('_')],
        target_object_custom_props=[k for k in tgt.keys() if not k.startswith('_')],
        target_data_custom_props=[k for k in tgt.data.keys() if not k.startswith('_')],
        target_constraints=sum(len(pb.constraints) for pb in tgt.pose.bones),
        target_drivers=len(tgt.animation_data.drivers) if tgt.animation_data else 0,
        object_constraints=len(tgt.constraints),
        nla_tracks=len(tgt.animation_data.nla_tracks) if tgt.animation_data else 0,
        handlers={n: len(getattr(bpy.app.handlers, n)) for n in dir(bpy.app.handlers) if not n.startswith('_') and isinstance(getattr(bpy.app.handlers, n), list) and len(getattr(bpy.app.handlers, n))},
        )
    act = action_of(tgt)
    if act:
        info['action'] = dict(name=act.name, fcurves_keys=count_keys(act), custom_props=[k for k in act.keys()])
        # interpolation of keys
        try:
            interp = {}
            for layer in act.layers:
                for strip in layer.strips:
                    for cb in strip.channelbags:
                        for fc in cb.fcurves:
                            for kp in fc.keyframe_points: interp[kp.interpolation] = interp.get(kp.interpolation, 0) + 1
            info['action']['interpolation'] = interp
        except Exception: pass
    return info

def dump(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(obj, open(path, 'w'), indent=1, default=str)

def fc_dump(act):
    """{(data_path, index): [(frame, value, hl_x, hl_y, hr_x, hr_y, interp, handle_l_type, handle_r_type), ...]} for layered actions."""
    out = {}
    for layer in act.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                for fc in cb.fcurves:
                    out[(fc.data_path, fc.array_index)] = [(k.co[0], k.co[1], k.handle_left[0], k.handle_left[1], k.handle_right[0], k.handle_right[1], k.interpolation, k.handle_left_type, k.handle_right_type) for k in fc.keyframe_points]
    return out

def fc_diff(a, b, tol=1e-6):
    """summarise differences between two fc_dump results"""
    d = dict(curves_added=[], curves_removed=[], keys_added={}, keys_removed={}, key_value_changed={}, handles_changed={}, interp_changed=0)
    for k in set(a) | set(b):
        if k not in b: d['curves_removed'].append(str(k)); continue
        if k not in a: d['curves_added'].append(str(k)); continue
        fa = {round(x[0], 3): x for x in a[k]}; fb = {round(x[0], 3): x for x in b[k]}
        add = sorted(set(fb) - set(fa)); rem = sorted(set(fa) - set(fb))
        if add: d['keys_added'][str(k)] = add
        if rem: d['keys_removed'][str(k)] = rem
        for fr in set(fa) & set(fb):
            if abs(fa[fr][1] - fb[fr][1]) > tol: d['key_value_changed'].setdefault(str(k), []).append(fr)
            if any(abs(fa[fr][i] - fb[fr][i]) > tol for i in (2, 3, 4, 5)): d['handles_changed'].setdefault(str(k), []).append(fr)
            if fa[fr][6:] != fb[fr][6:]: d['interp_changed'] += 1
    return d
