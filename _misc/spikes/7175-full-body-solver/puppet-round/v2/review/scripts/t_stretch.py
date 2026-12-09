"""R4: IK fit error with stretch as found and off (my own joint read), and what switching stretch off through the map field does to
animation the user already has (IK keys made with the rig's own controls)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rvc
from rvc import np, bpy, pp

R = rvc.rig(); S = R.S; ob = R.ob


def joints_mine():
    out = np.zeros((S.N, 3)); Mw = np.array(ob.matrix_world)
    for i, n in enumerate(S.names):
        e = R.map["joints"][n]; pb = ob.pose.bones[e["bone"]]
        out[i] = (Mw[:3, :3] @ np.array(pb.head if e["end"] == "head" else pb.tail) + Mw[:3, 3]) * R.K
    return out


res = {"fit": {}, "anim": {}}
slv = R.make_solver()
for sm in ("found", "off"):
    tok = R.stretch_off() if sm == "off" else None
    worst = []
    for name in ("reach", "crouch", "step", "twist", "knee"):
        for size in (0.25, 0.5, 1.0):
            R.clear_animation(); R.reset_pose("ik")
            sc = R.scenario(name, size); pose = pp.solve_drag(R, slv, sc)[0]
            R.reset_pose("ik"); R.fit(pose, "ik")
            e = float(np.linalg.norm(joints_mine() - pose.P, axis=1).max() * 1e3); worst.append(e)
            res["fit"]["%s|%s|%g" % (sm, name, size)] = e
    print("STRETCH %-5s IK fit error max over 15 drags %.2f mm, median %.2f mm" % (sm, max(worst), float(np.median(worst))), flush=True)
    if tok: R.stretch_restore(tok)

# existing animation made by an animator with the rig's own IK controls (no puppet involved)
sc = bpy.context.scene
R.clear_animation(); R.reset_pose("ik")
keys = {
    1: [],
    10: [("torso", "loc", (0, 0, -0.25)), ("foot_ik.L", "loc", (0, 0.05, 0.12))],                  # crouch, one foot lifted
    20: [("torso", "loc", (0, 0, 0.03)), ("hand_ik.R", "loc", (0.0, -0.25, 0.25))],                  # rise on the toes, hand reaching high
    30: [("torso", "loc", (0, -0.15, -0.12)), ("hand_ik.L", "loc", (0.05, -0.3, -0.35)), ("foot_ik.R", "loc", (0, -0.3, 0.0))],   # lunge
}
CT = ["torso", "foot_ik.L", "foot_ik.R", "hand_ik.L", "hand_ik.R"]
for f, spec in keys.items():
    R.reset_pose(None); rvc.apply_pose(R, spec)
    for c in CT:
        ob.pose.bones[c].keyframe_insert("location", frame=f)
def sample():
    out = []
    for f in range(1, 31):
        sc.frame_set(f); out.append((joints_mine().copy(), rvc.mesh_points(R).copy()))
    return out
a = sample(); tok = R.stretch_off(); b = sample()
for f, ((ja, ma), (jb, mb)) in enumerate(zip(a, b), 1):
    res["anim"][f] = dict(joints_mm=rvc.maxd(ja, jb), mesh_mm=rvc.maxd(ma, mb))
print("ANIM existing IK animation, stretch off vs as found: joints max %.1f mm (frame %d), mesh max %.1f mm; frames changed by more than 1 mm: %d of 30" % (
    max(v["joints_mm"] for v in res["anim"].values()), max(res["anim"], key=lambda k: res["anim"][k]["joints_mm"]),
    max(v["mesh_mm"] for v in res["anim"].values()), sum(1 for v in res["anim"].values() if v["mesh_mm"] > 1.0)), flush=True)
# what the switch-off writes into the rig (persists in the file if not restored)
ch = R.ik_stretch_report()
res["after_off_report"] = ch
print("AFTER OFF use_stretch on any IK constraint: %s; bones with ik_stretch > 0: %d" % (any(c["use_stretch"] for c in ch["chains"]), sum(1 for c in ch["chains"] for _, s in c["chain"] if s > 0)))
R.stretch_restore(tok)
rvc.dump("stretch_r4.json", res)
