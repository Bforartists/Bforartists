# Rebuild protocol (review instruction 7) for Rig Creator. Run with the add-on enabled (--addons).
# args: <kind: chain|template> <config.json> <out.json> <variant>
import bpy, sys, json, math, time, os, copy
from mathutils import Quaternion, Vector, Matrix

args = sys.argv[sys.argv.index("--") + 1:]
KIND, CFG, OUT, VARIANT = args[:4]
WORK = os.path.dirname(OUT) + "/../work/rebuild_" + os.path.basename(OUT).replace(".json", "")
os.makedirs(WORK, exist_ok=True)
cfg = json.load(open(CFG))
rig = bpy.data.objects[cfg["armature"]]
var = next(v for v in cfg["variants"] if v["name"] == VARIANT)
res = {"kind": KIND, "file": bpy.data.filepath, "variant": VARIANT}

def v3d():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D':
                return dict(window=w, area=a, region=next(r for r in a.regions if r.type == 'WINDOW'), space_data=a.spaces.active)
    return {}

def axis_i(a): return {"X": 0, "Y": 1, "Z": 2}[a]

def set_ctrl(spec, factor):
    pb = rig.pose.bones[spec["bone"]]; ax = axis_i(spec["axis"])
    if spec["channel"] == "location":
        l = [0, 0, 0]; l[ax] = spec["amount"] * factor; pb.location = [pb.location[i] if i != ax else l[ax] for i in range(3)]
    elif spec["channel"] == "rotation":
        ang = math.radians(spec["amount"]) * factor; v = [0, 0, 0]; v[ax] = 1
        if pb.rotation_mode == 'QUATERNION': pb.rotation_quaternion = Quaternion(v, ang)
        else:
            e = list(pb.rotation_euler); e[ax] = ang; pb.rotation_euler = e

def key_ctrl(spec, frame):
    pb = rig.pose.bones[spec["bone"]]
    prop = {"location": "location"}.get(spec["channel"], "rotation_quaternion" if pb.rotation_mode == 'QUATERNION' else "rotation_euler")
    pb.keyframe_insert(data_path=prop, frame=frame, group=pb.name)

def clear_pose():
    for pb in rig.pose.bones:
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)

GRP = 'RGC_Armature_GrupsProps[0].'
SW = ["arm_ik_fk_L", "arm_ik_fk_R", "leg_ik_fk_L", "leg_ik_fk_R", "arm_rot_L", "leg_rot_L"] if KIND == "template" else []

def deform_names(): return [b.name for b in rig.data.bones if b.use_deform]

def mats(names, frames):
    out = {}
    for f in frames:
        bpy.context.scene.frame_set(f)
        ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
        out[f] = {n: (ev.matrix_world @ ev.pose.bones[n].matrix).copy() for n in names if n in ev.pose.bones}
    return out

def diff(a, b):
    mt = 0.0; mr = 0.0; n = 0; missing = 0
    for f in a:
        for k, m in a[f].items():
            if k not in b[f]: missing += 1; continue
            m2 = b[f][k]; mt = max(mt, (m.translation - m2.translation).length * 1000)
            q = m.to_quaternion().rotation_difference(m2.to_quaternion()).angle; mr = max(mr, math.degrees(min(q, 2 * math.pi - q))); n += 1
    return {"max_mm": round(mt, 3), "max_deg": round(mr, 3), "compared": n, "missing": missing}

def mesh_objs(): return [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)]

def mesh_eval(frame):
    bpy.context.scene.frame_set(frame); dg = bpy.context.evaluated_depsgraph_get(); out = {}
    for o in mesh_objs():
        e = o.evaluated_get(dg); me = e.to_mesh(); out[o.name] = [v.co.copy() for v in me.vertices]; e.to_mesh_clear()
    return out

def mesh_diff(a, b):
    m = 0.0
    for k in a: m = max([m] + [(x - y).length * 1000 for x, y in zip(a[k], b[k])])
    return round(m, 3)

def weights():
    out = {}
    for o in mesh_objs():
        names = {g.index: g.name for g in o.vertex_groups}
        out[o.name] = [{names[g.group]: round(g.weight, 5) for g in v.groups} for v in o.data.vertices]
    return out

def weights_diff(a, b):
    changed = 0; total = 0
    for k in a:
        for x, y in zip(a[k], b[k]):
            total += 1
            if x.keys() != y.keys() or any(abs(x[n] - y[n]) > 1e-4 for n in x): changed += 1
    return {"vertices": total, "vertices_with_changed_weights": changed}

def all_fcurves(act):
    if hasattr(act, "fcurves"): return list(act.fcurves)
    out = []
    for l in act.layers:
        for st in l.strips:
            for cb in st.channelbags: out += list(cb.fcurves)
    return out

def anim_state():
    ad = rig.animation_data; act = ad.action if ad else None
    st = {"animation_data": bool(ad), "action_assigned": bool(act), "action_name": act.name if act else None, "action_users": act.users if act else None, "fake_user": act.use_fake_user if act else None,
          "actions_in_file": [(a.name, a.users, a.use_fake_user) for a in bpy.data.actions]}
    if act:
        n_ok = 0; n = 0
        for fc in all_fcurves(act):
            n += 1
            try: rig.path_resolve(fc.data_path); n_ok += 1
            except Exception: pass
        st["fcurves"] = n; st["fcurves_resolving"] = n_ok
    st["switch_values"] = {k: round(float(getattr(rig.RGC_Armature_GrupsProps[0], k)), 3) for k in SW} if SW else None
    return st

FR = (1, 11, 21)

def pose_and_key(keys_switch):
    clear_pose()
    for s in var["controls"]: set_ctrl(s, 0.0)
    for s in var["controls"]: key_ctrl(s, 1)
    for s in var["controls"]: set_ctrl(s, 1.0)
    for s in var["controls"]: key_ctrl(s, 21)
    if SW:
        for k in SW:
            isb = k.split("_")[1] == "rot"
            setattr(rig.RGC_Armature_GrupsProps[0], k, (True if keys_switch else False) if isb else (1.0 if keys_switch else 0.5))
            if keys_switch:
                rig.keyframe_insert(data_path=GRP + k, frame=1); rig.keyframe_insert(data_path=GRP + k, frame=21)
    bpy.context.scene.frame_set(1)

# ---- the engine operations -----------------------------------------------------------------
CHAIN = ["thigh.L", "shin.L", "foot.L"]
def to_mode(m):
    if bpy.context.mode != m: bpy.ops.object.mode_set(mode=m)

def select_only_rig():
    vl = bpy.context.view_layer
    for o in vl.objects: o.select_set(False)
    rig.select_set(True); vl.objects.active = rig

def op_chain(clean):
    """The engine's own operator for chains: rgc.generatorsbones type=Ik on the selected deform bones.
    clean=True first removes what an earlier run generated (the user's manual step; the operator has no 'redo')."""
    select_only_rig(); to_mode('OBJECT'); to_mode('EDIT'); eb = rig.data.edit_bones
    removed = []
    if clean:
        gen = [b.name for b in eb if not b.use_deform and (b.name.startswith("ik_thigh.L") or b.name.startswith("cont_ik_thigh.L"))]
        for n in gen: eb.remove(eb[n]); removed.append(n)
        to_mode('OBJECT')
        for n in CHAIN:
            pb = rig.pose.bones[n]
            for c in list(pb.constraints): pb.constraints.remove(c)
        to_mode('EDIT'); eb = rig.data.edit_bones
    for b in eb: b.select = b.select_head = b.select_tail = False
    for n in CHAIN: eb[n].select = eb[n].select_head = eb[n].select_tail = True
    eb.active = eb[CHAIN[0]]
    with bpy.context.temp_override(**v3d()): r = bpy.ops.rgc.generatorsbones(type="Ik")
    to_mode('OBJECT')
    return {"result": list(r), "removed_by_user_step": removed}

def op_template():
    select_only_rig(); to_mode('OBJECT')
    with bpy.context.temp_override(**v3d()): r = bpy.ops.rgc.rstarmature(type="RESET_ALL")
    to_mode('OBJECT')
    return {"result": list(r)}

def press(clean=True):
    return op_chain(clean) if KIND == "chain" else op_template()

def lengthen(factor=1.1):
    """lengthen one source bone by 10 % (chain: thigh.L deform bone; template: base_leg_L.001 reference bone); everything below follows"""
    name = "thigh.L" if KIND == "chain" else "base_leg_L.001"
    select_only_rig(); to_mode('OBJECT'); to_mode('EDIT'); eb = rig.data.edit_bones
    b = eb[name]; delta = (b.tail - b.head) * (factor - 1.0); old = b.length
    desc = [c for c in b.children_recursive]
    b.tail = b.tail + delta
    for c in desc:
        c.head = c.head + delta if not c.use_connect else c.head; c.tail = c.tail + delta
    new = b.length
    to_mode('OBJECT')
    return {"bone": name, "length_before_m": round(old, 4), "length_after_m": round(new, 4), "descendants_moved": len(desc)}

def save_reload_check(tag):
    p = WORK + "/%s.blend" % tag
    bpy.ops.wm.save_as_mainfile(filepath=p, copy=True)
    info = {"file_kb": round(os.path.getsize(p) / 1024, 1)}
    return p, info

# ---- run ------------------------------------------------------------------------------------
SRC = res["file"]
def fresh():
    global rig
    bpy.ops.wm.open_mainfile(filepath=SRC); rig = bpy.data.objects[cfg["armature"]]
    if rig.animation_data: rig.animation_data_clear()

def one_pass(keys_switch, edit, clean=True):
    """edit=False: press on the unchanged source. edit=True: lengthen one source bone by 10 % first, then press."""
    global rig
    fresh(); names = deform_names(); R = {}
    pose_and_key(keys_switch); act0 = rig.animation_data.action
    R["pose_keyed"] = anim_state()
    base_m = mats(names, FR); base_mesh = mesh_eval(21); base_w = weights(); before = {b.name for b in rig.data.bones}
    hb = {b.name: (b.head_local.copy(), b.tail_local.copy()) for b in rig.data.bones}
    obj_ptr = rig.as_pointer()
    if edit: R["edit"] = lengthen(1.1)
    t = time.perf_counter(); R["press_info"] = press(clean=clean); R["press_first_ms"] = round((time.perf_counter() - t) * 1000, 1)
    rig = bpy.data.objects[cfg["armature"]]
    after = {b.name for b in rig.data.bones}
    R["same_object"] = rig.as_pointer() == obj_ptr
    R["bones_before"] = len(before); R["bones_after"] = len(after); R["bones_added"] = sorted(after - before)[:12]; R["bones_removed"] = sorted(before - after)[:12]
    R["right_after_press"] = anim_state()
    R["deform_vs_before_as_is"] = diff(base_m, mats(names, FR))
    if not (rig.animation_data and rig.animation_data.action):
        if rig.animation_data is None: rig.animation_data_create()
        rig.animation_data.action = act0; R["reassigned_action_by_hand"] = True
    R["after_reassign"] = anim_state()
    R["deform_vs_before_after_reassign"] = diff(base_m, mats(names, FR))
    R["mesh_frame21_vs_before_mm"] = mesh_diff(base_mesh, mesh_eval(21))
    R["weights_vs_before"] = weights_diff(base_w, weights())
    R["rest_head_tail_moved_bones"] = sum(1 for b in rig.data.bones if b.name in hb and ((b.head_local - hb[b.name][0]).length > 1e-4 or (b.tail_local - hb[b.name][1]).length > 1e-4))
    # (d) save a copy with the file as it is right after the press, reopen it
    p = WORK + "/after_press_%s_%s_%s.blend" % ("edit" if edit else "same", keys_switch, "clean" if clean else "noclean")
    bpy.ops.wm.save_as_mainfile(filepath=p, copy=True)
    return R, p, act0

def reopened(p):
    bpy.ops.wm.open_mainfile(filepath=p)
    rg = bpy.data.objects[cfg["armature"]]
    ad = rg.animation_data
    return {"action_assigned_after_reload": bool(ad and ad.action), "actions_in_saved_copy": [(a.name, a.users) for a in bpy.data.actions]}

def time_presses():
    fresh(); pose_and_key(None if not SW else True); ts = []
    for i in range(3):
        t = time.perf_counter(); press(clean=True); ts.append(round((time.perf_counter() - t) * 1000, 1))
    return ts

passes = {}
for keys_switch in ([True, False] if SW else [None]):
    tag = ("switches_keyed" if keys_switch else "switches_set_not_keyed") if SW else "no_switch_properties"
    for edit in (False, True):
        R, p, act0 = one_pass(keys_switch, edit)
        # the pass as it would be saved by a user who does not re-assign: the copy was written after the re-assignment above,
        # so also write the copy from the state straight after the press
        R["reload_copy_after_my_reassign"] = reopened(p)
        passes[tag + ("__edit10pct" if edit else "__unchanged")] = R
if KIND == "chain":
    R, p, act0 = one_pass(None, False, clean=False); R["reload_copy_after_my_reassign"] = reopened(p); passes["no_switch_properties__unchanged__operator_run_again_without_cleanup"] = R
res["passes"] = passes
# state straight after press, saved WITHOUT re-assigning (what the user's file holds)
fresh(); pose_and_key(True if SW else None); press(clean=True)
p = WORK + "/raw_after_press.blend"; bpy.ops.wm.save_as_mainfile(filepath=p, copy=True); res["saved_straight_after_press"] = reopened(p)
res["press_ms_3_unchanged"] = time_presses()
json.dump(res, open(OUT, "w"), indent=1, default=str)
print("DONE")
