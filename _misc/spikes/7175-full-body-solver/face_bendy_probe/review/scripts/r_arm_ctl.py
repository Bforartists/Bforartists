"""REVIEW (own code): the Stretch To bendy arm through its CONTROL bones (shoulder_ctl, elbow_ctl, wrist_ctl: siblings under 'root', placed by location).
bforartists -b bendy_arm.blend --python r_arm_ctl.py -- <out.json> <locpatch 0|1>
The map (review/patch/bendy_arm_controls.json) puts the joints on the deform bones' ends and writes: shoulder_ctl by the kit's own 'translate' entry; elbow_ctl and wrist_ctl by
"x_loc" (location per joint), which only the in-memory review prototype (locpatch=1) writes. locpatch=0 = what the kit v6.6 can do with this map."""
import sys, os
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/face_bendy_probe/scripts"))
import numpy as np, bpy, json, traceback
import fb, bm
from fb import C, pp
OUT, LOCP = sys.argv[sys.argv.index("--") + 1:][:2]; LOCP = LOCP == "1"
MAP = (__import__("os").environ.get("PUPPET_WORK", ".") + "/face_bendy_probe/review/patch/bendy_arm_controls.json")
src = json.load(open((__import__("os").environ.get("PUPPET_WORK", ".") + "/face_bendy_probe/maps/bendy_arm.json")))
m = dict(format=2, engine="plain", subject="bendy_arm_controls", armature="BENDY ARM", meshes=["BENDY ARM mesh"],
         note="REVIEW: control-level map for the Stretch To bendy arm. Joints on the deform bones' ends; shoulder_ctl written by 'translate'; elbow_ctl / wrist_ctl listed in x_loc (location per joint, not read by the kit v6.6).",
         joints={"upper": dict(parent=None, bone="upper", end="head", kind="ball"), "fore": dict(parent="upper", bone="fore", end="head", kind="ball"), "fore.tip": dict(parent="fore", bone="fore", end="tail", kind="tip")},
         frame=src["frame"], size=dict(root="upper", ground=["fore.tip"], ratio=0.925, normalise=dict(height_m=1.75, accept=[0.0, 1e9]), scale_m=0.406),
         fk={}, limbs={}, pins=dict(default=[], parts={"joint:upper": ["upper"], "joint:fore": ["fore"], "end:fore.tip": ["fore.tip"]}, orient=[]), solver={}, scenarios={}, roles={},
         translate=dict(control="shoulder_ctl", anchor="upper"), x_loc={"fore": "elbow_ctl", "fore.tip": "wrist_ctl"}, mesh_follow={"upper": "upper", "fore": "fore"})
os.makedirs(os.path.dirname(MAP), exist_ok=True); json.dump(m, open(MAP, "w"), indent=1)
if LOCP:
    _plan = pp.Rig.plan
    def plan(self, mode):
        items = _plan(self, mode); xl = self.map.get("x_loc", {})
        items = [it for it in items if not (it[1] == "rot" and it[2] in xl)] + [(c, "translate", j, 1.0) for j, c in xl.items()]
        items.sort(key=lambda it: self.depth[it[0]]); return items
    pp.Rig.plan = plan
arm = bpy.data.objects["BENDY ARM"]; mesh = bpy.data.objects["BENDY ARM mesh"]
R = fb.start(m, "armctl"); S = R.S; RES = dict(locpatch=LOCP, joints=list(S.names), written=[(c, k, j) for c, k, j, g in R.plan("keep")])
import check_map; RES["override_scan"] = check_map.override_scan(R)
def blen():
    dg = bpy.context.evaluated_depsgraph_get(); ae = arm.evaluated_get(dg); return {b: round(ae.pose.bones[b].length, 4) for b in ("upper", "fore")}
RES["len_rest"] = blen()
def pin(jn): C.toggle(jn, "PIN_LOC", C.get_pose()[0])
def jcase(name, jn, off, pins=()):
    try:
        fb.reset(); [pin(p) for p in pins]; r = fb.drag_joint(jn, off, n=20)
        RES[name] = dict(miss_mm=round(r["miss_mm"], 2), solver_miss_mm=round(r["solver_miss_mm"], 2), moved_mm=round(r["moved_mm"], 1), asked_mm=round(r["target_offset_mm"], 1), moves=fb.joint_moves(r),
                         pins={p: round(float(np.linalg.norm(r["state1"]["P"][S.idx[p]] - r["state0"]["P"][S.idx[p]]) * 1e3), 2) for p in pins}, len_after=blen(), step_ms=[round(r["step_ms_med"], 1), round(r["step_ms_max"], 1)])
    except Exception as e: traceback.print_exc(); RES[name] = dict(error=repr(e))
    print(name, RES[name], flush=True)
def scase(name, bone, off, pins=()):
    try:
        fb.reset(); [pin(p) for p in pins]; v = bm.pick_vertex(mesh, arm, bone, 0.5); r = bm.skin_drag(v, mesh, off, n=20)
        if not r.get("hit_ok"): RES[name] = dict(hit_ok=False); return
        RES[name] = dict(joint=r["joint"], plan=r["plan"], miss_mm=round(r["miss_mm"], 2), mesh_moved_mm=round(r["mesh_moved_mm"], 1), asked_mm=round(r["asked_mm"], 1), moves=fb.joint_moves(r), len_after=blen(),
                         pins={p: round(float(np.linalg.norm(r["state1"]["P"][S.idx[p]] - r["state0"]["P"][S.idx[p]]) * 1e3), 2) for p in pins})
    except Exception as e: traceback.print_exc(); RES[name] = dict(error=repr(e))
    print(name, RES[name], flush=True)
jcase("fore_tip_up_200", "fore.tip", (-0.1, 0, 0.2)); jcase("elbow_up_100", "fore", (-0.05, 0, 0.1)); jcase("fore_tip_up_200_pinupper", "fore.tip", (-0.1, 0, 0.2), pins=("upper",))
jcase("fore_tip_up_200_pin_shoulder_elbow", "fore.tip", (-0.05, 0, 0.15), pins=("upper", "fore"))
scase("skin_fore_mid_up_150", "fore", (-0.05, 0, 0.15)); scase("skin_upper_mid_up_150_pinupper", "upper", (-0.03, 0, 0.1), pins=("upper",))
fb.jd(OUT, RES); print("DONE")
