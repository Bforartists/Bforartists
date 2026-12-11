"""V61w (item 3): what happens when the animator keys a bone in normal mode while an UP-TO-DATE BAKE is on (Blender's NLA key remap): numbers, no pass / fail. -- <out> env P61_SCENE"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv, scn61
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; KIND = os.environ.get("P61_SCENE", "steps")
G = scn61.open_scene(KIND, OUT); C, R, S, E, LAY, V60 = G["C"], G["R"], G["S"], G["E"], G["LAY"], G["V60"]
import puppet_v61_live as LIVE
rv.autokey(False)
def pose(t): rv.at(int(math.floor(t)), t - math.floor(t)); R.rebind(); P, D = R.joint_world(); return np.array([R.to_world(p) for p in P])
c0 = E.holding()[0]; j = rv.jidx(c0["jn"]); fm = (c0["a"] + c0["e"]) // 2
chain = V60.chain_controls(C, c0["jn"], R.plan(C.mode))
LIVE.bake_blocking(C); fr_all = list(range(rv.sc().frame_start, rv.sc().frame_end + 1)); P_before = {f: pose(f) for f in fr_all}; P_baked = pose(fm); plant = pose(c0["a"])[j].copy()
rv.at(fm)
for b in chain: rv.key_bone(b, fm)       # keyed as shown, while the layer is on
bpy.context.view_layer.update(); LIVE.sync(C); P_after = pose(fm)
rv.log("REMAP", KIND, "state", LIVE.S["state"], "pose at the keyed frame: baked display vs Live after the key (max joint mm)", round(float(np.linalg.norm(P_after - P_baked, axis=1).max()) * 1e3, 3), "hold error after", round(rv.mm(P_after[j], plant), 4))
free = [f for f in fr_all if not any(c['a'] - 1 <= f <= c['e'] + 1 for c in E.holding())]; P_o = {f: round(float(np.linalg.norm(pose(f) - P_before[f], axis=1).max()) * 1e3, 2) for f in fr_all}
rv.log('REMAP_ALL', KIND, 'change per frame (mm) after keying the held chain as shown with the bake on:', P_o, 'free frames max', max([P_o[f] for f in free] or [0]))
LIVE.remove_bake(C)
rv.dumpj("remap_%s.json" % KIND, dict(pose_diff_mm=round(float(np.linalg.norm(P_after - P_baked, axis=1).max()) * 1e3, 3)))
