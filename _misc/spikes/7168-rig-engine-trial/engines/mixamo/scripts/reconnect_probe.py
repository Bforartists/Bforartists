import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mxlib import *
out = sys.argv[sys.argv.index("--")+1]
CFG = json.load(open("<work>/engines/mixamo/configs/mixamo__biped_light.json"))
enable_addon(); rig = get_rig(); activate(rig); DEF = deform_names(rig)
def cons(rig):
    d = {}
    for pb in rig.pose.bones:
        for i, c in enumerate(pb.constraints):
            e = {"type": c.type, "name": c.name, "influence": c.influence, "mute": c.mute}
            for k in ("subtarget", "pole_subtarget", "target_space", "owner_space", "chain_count", "pole_angle", "iterations", "use_stretch", "head_tail", "use_x","use_y","use_z", "mix_mode", "mix_mode_rot", "track_axis", "lock_axis", "euler_order"):
                if hasattr(c, k):
                    v = getattr(c, k); e[k] = v if isinstance(v,(int,float,str,bool,type(None))) else str(v)
            if c.type == "CHILD_OF": e["inv"] = [round(x,4) for r in c.inverse_matrix for x in r]
            d[pb.name + "#" + str(i)] = e
    return d
# pose without action: IK rest and an IK-pose
def posed(rig, kind):
    zero_pose(rig)
    if kind == "ik":
        for s in CFG["variants"][0]["controls"]: apply_control(rig, s, 1.0)
    elif kind == "fk":
        for n in SWITCH_BONES: rig.pose.bones[n]["ik_fk_switch"] = 1.0
        for s in CFG["variants"][1]["controls"]: apply_control(rig, s, 1.0)
    bpy.context.view_layer.update()
    return {n: [list(r) for r in (rig.matrix_world @ rig.pose.bones[n].matrix)] for n in DEF}
R = {}
before = {k: posed(rig, k) for k in ("rest", "ik", "fk")}; c0 = cons(rig); zero_pose(rig)
for n in SWITCH_BONES: rig.pose.bones[n]["ik_fk_switch"] = 0.0
bpy.ops.mr.reconnect_rig('EXEC_DEFAULT')
c1 = cons(rig)
after = {k: posed(rig, k) for k in ("rest", "ik", "fk")}
for k in before:
    d = {}
    for n in DEF:
        A = Matrix(before[k][n]); B = Matrix(after[k][n]); d[n] = round((A.translation - B.translation).length*1000, 2)
    R["pose_"+k+"_max_mm"] = max(d.values()); R["pose_"+k+"_worst"] = sorted(d.items(), key=lambda x: -x[1])[:5]
chg = []
for key in set(c0) | set(c1):
    a, b = c0.get(key), c1.get(key)
    if a != b:
        chg.append({"key": key, "before": a, "after": b if a is None or b is None else {k: v for k, v in b.items() if a.get(k) != v}, "beforediff": None if a is None or b is None else {k: a.get(k) for k in b if a.get(k) != b.get(k)}})
R["constraint_changes"] = len(chg); R["constraint_change_sample"] = chg[:12]
json.dump(R, open(out, "w"), indent=1, default=str)
print("DONE")
