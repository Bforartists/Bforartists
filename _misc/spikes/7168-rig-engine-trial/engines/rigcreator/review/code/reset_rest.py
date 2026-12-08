# Rest fidelity of the template after Reset Armature: posed press (as a user on frame 21) vs a wrapper that presses
# with the action unassigned and the stored pose. Optional 10 % edit of base_leg_L.001 first.
# args: <config_on.json> <out.json> <posed|wrapper|none> <edit|noedit>
import bpy, sys, json, math
src = open(__file__.replace("reset_rest.py", "reset_wrap.py")).read()
src = src[:src.index("driven = {fc.data_path")]
exec(compile(src, "reset_wrap_head", "exec"))
a = sys.argv[sys.argv.index("--") + 1:]; out_path, how, edit = a[1], a[2], a[3]
stored = {pb.name: (pb.location.copy(), pb.rotation_quaternion.copy(), pb.rotation_euler.copy(), pb.scale.copy()) for pb in rig.pose.bones}
def to_stored():
    for pb in rig.pose.bones:
        l, q, e, s = stored[pb.name]; pb.location = l; pb.rotation_quaternion = q; pb.rotation_euler = e; pb.scale = s
def rest_fidelity():
    act = rig.animation_data.action; rig.animation_data.action = None; to_stored(); vl.update()
    ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get()); mm = 0; sc_err = 0; worst = None
    for b in rig.data.bones:
        if not b.use_deform: continue
        m = ev.pose.bones[b.name].matrix
        d = (m.translation - b.matrix_local.translation).length * 1000
        if d > mm: mm, worst = d, b.name
        sc_err = max(sc_err, abs(m.to_scale().y - 1.0))
    rig.animation_data.action = act; vl.update()
    return round(mm, 3), round(sc_err, 5), worst
res = {"how": how, "edit": edit}
select_rig(); sc.frame_start = 1; sc.frame_end = 21
key_pose(); res["file_rest_fidelity_mm_scale"] = rest_fidelity()
if edit == "edit":
    select_rig(); bpy.ops.object.mode_set(mode='EDIT'); eb = rig.data.edit_bones; b = eb["base_leg_L.001"]
    d = (b.tail - b.head) * 0.1
    for c in b.children_recursive:
        if not c.use_connect: c.head = c.head + d
        c.tail = c.tail + d
    b.tail = b.tail + d
    bpy.ops.object.mode_set(mode='OBJECT')
sc.frame_set(21)
if how == "posed":
    press()
elif how == "wrapper":
    act = rig.animation_data.action; rig.animation_data.action = None; to_stored(); vl.update()
    press(); rig.animation_data.action = act
res["after_press_rest_fidelity_mm_scale"] = rest_fidelity()
res["action_assigned"] = rig.animation_data.action is not None
json.dump(res, open(out_path, "w"), indent=1)
print("RES", res)
