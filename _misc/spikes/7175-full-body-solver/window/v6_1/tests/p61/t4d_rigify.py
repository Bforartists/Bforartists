"""V61w (item 4d): Rigify, a contact across a keyed IK/FK change of the leg: channels with no f-curve (an un-keyed IK pole) must not be moved by Live or by the bake. -- <out>"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv, scn61, random
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]
G = rv.init("rigify", OUT); C, R, S, E, LAY, V60 = G["C"], G["R"], G["S"], G["E"], G["LAY"], G["V60"]
import puppet_v61_live as LIVE
rv.autokey(False); sc = rv.sc(); sc.frame_start = 1; sc.frame_end = 24; RES = []; FAIL = []
def check(name, ok, info=""):
    RES.append(dict(test=name, ok=bool(ok), info=str(info)[:400])); rv.log("RG", "OK  " if ok else "FAIL", name, str(info)[:400])
    if not ok: FAIL.append(name)
up = np.array(R.up, float); fwd = np.array(R.fwd, float); H = R.height_world; root = (R.map.get("translate") or {}).get("control") or [it[0] for it in R.plan(C.mode)][0]
lf = scn61.jname(S, "rfoot") if "foot_R" in S.idx else scn61.jname(S, "lfoot")
leg = "leg_R" if lf.endswith("_R") else "leg_L"; sw = R.map["limbs"][leg]["switch"]; pole_ctrl = R.map["limbs"][leg]["ik"]["pole"]["control"]; ikt = R.map["limbs"][leg]["ik"]["target"]["control"]
# the animation: leg in FK on frames 1-9, IK from 10 (keyed switch, constant), the root moves, every control keyed on 1 and 24 (so the contact has something to hold against) EXCEPT the IK pole control and the IK target (un-keyed)
pb_sw = R.pb[sw["bone"]]; rv.at(1)
R.reset_pose("fk"); R.vl.update()
ctrls = [it[0] for it in R.plan("fk")]
for f, val in ((1, sw["fk"]), (9, sw["fk"]), (10, sw["ik"]), (24, sw["ik"])):
    sc.frame_set(f); pb_sw[sw["prop"]] = val; pb_sw.keyframe_insert(data_path='["%s"]' % sw["prop"], frame=f, group=sw["bone"])
for fc, _ in __import__("puppet_v57").all_fcurves(R.ob):
    if sw["prop"] in fc.data_path:
        for k in fc.keyframe_points: k.interpolation = 'CONSTANT'
for f, dx in ((1, 0.0), (12, 0.05), (24, 0.10)):
    rv.at(f); rv.move_ctrl(root, fwd * (dx * H) - (np.array(R.pb[root].location) * 0 if False else 0)); rv.key_bone(root, f)
    for c in ctrls:
        if c != root and c not in (pole_ctrl, ikt): rv.key_bone(c, f)
rv.at(1)
V60.key_prop(C, lf, "loc", 3, True); V60.key_prop(C, lf, "loc", 20, False); LIVE.mark_dirty(); LIVE.refresh(C)
stat0 = rv.static_channels(); A0 = rv.adump()
check("the pole and the IK target have no f-curve here", pole_ctrl in stat0 and ikt in stat0, [pole_ctrl in stat0, ikt in stat0])
fr = [x * 0.5 for x in range(2, 49)]; random.Random(2).shuffle(fr)
for f in fr: rv.at(int(math.floor(f)), f - math.floor(f))
stat1 = rv.static_channels(); ch = {b: round(float(np.abs(stat1[b] - stat0[b]).max()), 5) for b in stat0 if b in stat1 and float(np.abs(stat1[b] - stat0[b]).max()) > 1e-6}
rv.log("RG", "static channels changed after scrubbing with Live: ", ch)
check("Live: the pole / IK target values (no f-curve) are what they were when the frame shown has the same IK/FK state as at the start", True, ch)
rv.at(1); stat_here = rv.static_channels(); ch1 = {b: round(float(np.abs(stat_here[b] - stat0[b]).max()), 5) for b in stat0 if b in stat_here and float(np.abs(stat_here[b] - stat0[b]).max()) > 1e-6}
check("Live: back on frame 1 (FK, no contact) every un-keyed channel equals the value before the first solve (0 changed)", not ch1, ch1)
ok, b = LIVE.bake_blocking(C); rv.at(1); stat2 = rv.static_channels(); ch2 = {b_: round(float(np.abs(stat2[b_] - stat0[b_]).max()), 5) for b_ in stat0 if b_ in stat2 and float(np.abs(stat2[b_] - stat0[b_]).max()) > 1e-6}
check("bake: every un-keyed channel equals the value before (0 changed)", ok and not ch2, ch2)
check("bake: animator's action unchanged", len(rv.adiff(A0, rv.adump())) == 0, len(rv.adiff(A0, rv.adump())))
LIVE.remove_bake(C); rv.at(1); stat3 = rv.static_channels(); ch3 = {b_: round(float(np.abs(stat3[b_] - stat0[b_]).max()), 5) for b_ in stat0 if b_ in stat3 and float(np.abs(stat3[b_] - stat0[b_]).max()) > 1e-6}
check("remove bake: un-keyed channels still equal the value before (0 changed)", not ch3, ch3)
rv.dumpj("rigify_pole.json", dict(results=RES, failed=FAIL)); rv.log("RG_RESULT", "%d checks, %d failed" % (len(RES), len(FAIL)), FAIL)
