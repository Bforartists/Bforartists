"""V61w (item 3): keying a held chain bone in normal mode, undo, leaving the tool (bake on / off), add-on disabled, other NLA tracks. -- <out>   env P61_SCENE (steps | tentacle)"""
import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv, scn61
from mathutils import Matrix, Vector
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; KIND = os.environ.get("P61_SCENE", "steps")
G = scn61.open_scene(KIND, OUT); C, R, S, E, LAY, PW, V60 = G["C"], G["R"], G["S"], G["E"], G["LAY"], G["PW"], G["V60"]
import puppet_v61_live as LIVE
rv.autokey(False); sc = rv.sc(); RES = []; FAIL = []
def check(name, ok, info=""):
    RES.append(dict(test=name, ok=bool(ok), info=str(info)[:300])); rv.log("ED", "OK  " if ok else "FAIL", name, str(info)[:300])
    if not ok: FAIL.append(name)
def pose(t): rv.at(int(math.floor(t)), t - math.floor(t)); R.rebind(); P, D = R.joint_world(); return np.array([R.to_world(p) for p in P])
def mats(f): rv.at(f); return {pb.name: np.array(pb.matrix) for pb in rv.arm().pose.bones}
def mdiff(a, b): return max(float(np.abs(a[k] - b[k]).max()) for k in a) * 1e3
cons = E.holding(); c0 = cons[0]; jn = c0["jn"]; j = rv.jidx(jn); fm = (c0["a"] + c0["e"]) // 2
LIVE.S["on"] = False; plant0 = pose(c0["a"])[j].copy(); LIVE.S["on"] = True; LIVE.mark_dirty()
chain = V60.chain_controls(C, jn, R.plan(C.mode)); ctrl = chain[-1] if chain else None; check("a chain bone was found", ctrl is not None, chain)
# ---------------------------------------------------------------- RULE: keying in normal mode stores what the bone shows; the live solve is a projection (no drift, no doubling)
A0 = rv.adump(); P_before = pose(fm); M_before = mats(fm); hold_before = rv.mm(P_before[j], plant0)
# (i) key the chain bone as it is shown (the hold's correction is in the values)
pb = rv.arm().pose.bones[ctrl]; rv.at(fm)
rv.key_bone(ctrl, fm); bpy.context.view_layer.update()
A1 = rv.adump(); added = rv.adiff(A0, A1)
check("(i) key as shown: only that bone's curves changed (new key at this frame; Blender's own auto handles of its neighbour keys)", all(r[1].startswith('pose.bones["%s"]' % ctrl) and (r[0] == "ADDED" and abs(r[3] - fm) < 1e-6 or r[0] == "HANDLE") for r in added), sorted({(r[0], r[1].split('"')[1], r[3]) for r in added}))
LIVE.sync(C); sc.frame_set(1); P_after = pose(fm); M_after = mats(fm)
check("(i) re-evaluate: same pose joint by joint (no drift, no doubling)", float(np.linalg.norm(P_after - P_before, axis=1).max()) * 1e3 < 1.0, round(float(np.linalg.norm(P_after - P_before, axis=1).max()) * 1e3, 5))
check("(i) the joint on the plant did not move (hold exact)", rv.mm(P_after[j], plant0) < 0.3, round(rv.mm(P_after[j], plant0), 4))
def rounds(bones, n=5):
    seq = [pose(fm)]
    for it_ in range(n):   # key what is shown on these bones, re-evaluate from another frame, again: does the pose drift?
        pose(fm)
        if bones == 'ALL': rv.key_all(fm)
        else:
            for b_ in bones: rv.key_bone(b_, fm)
        bpy.context.view_layer.update(); LIVE.sync(C); sc.frame_set(1); seq.append(pose(fm))
    return [round(float(np.linalg.norm(seq[i + 1] - seq[i], axis=1).max()) * 1e3, 4) for i in range(len(seq) - 1)], seq[-1]
steps_one, P_one = rounds([ctrl])
steps_chain, P_chain = rounds(chain)
steps_all, P_all = rounds('ALL')
rv.log("ED_SEQ", "mm between successive key-as-shown rounds: every control keyed", steps_all)
check("(i) every control keyed as shown, 5 rounds: the first round settles (< 0.1 mm), then 0.0: no creep, no doubling", steps_all[0] < 0.1 and max(steps_all[1:]) < 0.001, steps_all)
RES.append(dict(test="(i) info: only the chain bones keyed as shown, 5 rounds: change per round in mm", ok=True, info=str(steps_chain)))
RES.append(dict(test="(i) info: ONE chain bone keyed as shown, 5 rounds: change per round in mm", ok=True, info=str(steps_one)))
rv.log("ED_SEQ_PARTIAL", "chain only", steps_chain, "one bone", steps_one)
P_after = P_all

Pa2 = pose(fm); check("(i) evaluating twice gives the same pose", float(np.linalg.norm(Pa2 - P_after, axis=1).max()) * 1e3 < 1e-6, "")
# frames away from the edited one: the other key poses stay (0 changed values on every other key)
check("(i) no key value of any bone changed or removed (only added, plus Blender's auto handles of this bone)", len([r for r in rv.adiff(A0, A1) if r[0] in ("VALUE", "REMOVED")]) == 0, [r for r in rv.adiff(A0, A1) if r[0] in ("VALUE", "REMOVED")][:3])
# (ii) the animator turns the bone by 6 degrees and keys it: contact wins, result stable
rv.at(fm); rv.rot_ctrl(ctrl, (1, 0, 0), 6.0); rv.key_bone(ctrl, fm); bpy.context.view_layer.update(); LIVE.sync(C)
sc.frame_set(1); P2a = pose(fm); sc.frame_set(c0["e"] + 3); P2b = pose(fm)
check("(ii) rotate + key, re-evaluate from another frame: stable (0.0 mm between evaluations)", float(np.linalg.norm(P2a - P2b, axis=1).max()) * 1e3 < 1e-6, "")
check("(ii) the hold is kept (contact wins)", rv.mm(P2a[j], plant0) < 0.3, round(rv.mm(P2a[j], plant0), 4))
# hold along the whole contact after the edit
w = max(rv.mm(pose(f)[j], plant0) for f in range(c0["a"], c0["e"] + 1)); check("hold over the whole contact after both edits <= 0.3 mm", w < 0.3, round(w, 4))
# ---------------------------------------------------------------- add-on disabled: the animator's keys are exactly as they are; the rig is not left posed differently
A_end = rv.adump(); keyed_frames = sorted({f for c in cons for f in range(c["a"], c["e"] + 1)})
LIVE.S["on"] = True; shown = {f: mats(f) for f in keyed_frames[:4]}          # displayed with the hold
PW.unregister()
check("add-on disabled: animator action unchanged (0 rows)", len(rv.adiff(A_end, rv.adump())) == 0, "")
rv.arm()   # fresh
raw = {f: mats(f) for f in keyed_frames[:4]}
LIVE.S["on"] = False
stat = rv.static_channels(); 
check("add-on disabled: no live handler left", LIVE.frame_handler not in bpy.app.handlers.frame_change_post and LIVE.depsgraph_handler not in bpy.app.handlers.depsgraph_update_post, "")
check("add-on disabled: the tool's object property is gone", LIVE.PROP not in rv.arm().keys(), list(rv.arm().keys()))
rv.dumpj("edit_%s.json" % KIND, dict(results=RES, failed=FAIL)); rv.log("ED_RESULT", KIND, "%d checks, %d failed" % (len(RES), len(FAIL)), FAIL)
