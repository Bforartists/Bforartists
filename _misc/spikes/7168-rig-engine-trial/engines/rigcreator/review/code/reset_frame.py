# Does Reset Armature's Stretch To rest_length depend on the frame (pose) it is pressed at?
# Keys the IK pose (reset_wrap's key_pose), presses at frame 1 and, from the restored state, at frame 21.
# args: <config_on.json> <out.json>
import bpy, sys, json, math
src = open(__file__.replace("reset_frame.py", "reset_wrap.py")).read()
src = src[:src.index("driven = {fc.data_path")]
exec(compile(src, "reset_wrap_head", "exec"))
out_path = sys.argv[sys.argv.index("--") + 1:][1]
def rl():
    return {'%s/%s' % (pb.name, c.name): c.rest_length for pb in rig.pose.bones for c in pb.constraints if c.type == 'STRETCH_TO'}
def dd2(a, b):
    mm = 0; deg = 0; worst = None
    for f in FR:
        for n in a[f]:
            d = (a[f][n].translation - b[f][n].translation).length * 1000
            if d > mm: mm, worst = d, (f, n)
            ang = math.degrees(a[f][n].to_quaternion().rotation_difference(b[f][n].to_quaternion()).angle); deg = max(deg, min(ang, 360 - ang))
    return round(mm, 3), round(deg, 3), worst
res = {}
select_rig(); sc.frame_start = 1; sc.frame_end = 21
key_pose(); m0 = deform(); r0 = rl()
res["stretch_to_constraints"] = len(r0)
res["zero_rest_length_in_file"] = sum(1 for v in r0.values() if v == 0)
for fr in (1, 21, 11):
    for k, v in r0.items():
        b, c = k.split("/"); rig.pose.bones[b].constraints[c].rest_length = v
    sc.frame_set(fr); press(); r1 = rl()
    ch = sorted(((k, r0[k], r1[k]) for k in r0 if r0[k] != r1[k]), key=lambda x: -abs(x[2] - x[1]))
    res["press_at_frame_%d" % fr] = {"changed": len(ch), "deform_vs_before": dd2(m0, deform()),
                                     "largest_changes_mm": [(k, round(a * 1000, 3), round(b * 1000, 3)) for k, a, b in ch[:8]]}
json.dump(res, open(out_path, "w"), indent=1, default=str)
for k, v in res.items(): print(k, v)
