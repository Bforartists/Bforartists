"""REVIEW (own code): face drags on the generated Rigify human with pins / locks, original vs corrected map, optional in-memory location write (prototype).
bforartists -b rigify_human_face.blend --python r_face.py -- <map.json> <out.json> <locpatch 0|1> [cases comma list]
locpatch=1: Rig.plan also writes, for every entry of the map's "x_loc" {joint: control}, the control's LOCATION by the joint's move (the kit's own 'translate' write kind, used
per joint). This is a REVIEW PROTOTYPE patched in memory, the kit files are not touched; it shows what a per joint location write would give, nothing more."""
import sys, os
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/face_bendy_probe/scripts"))   # the builder's harness (fb, bm), read only
import numpy as np, bpy, json, time, traceback, math
import fb, bm
from fb import C, pp
A = sys.argv[sys.argv.index("--") + 1:]; MAP, OUT, LOCP = A[0], A[1], A[2] == "1"; ONLY = A[3].split(",") if len(A) > 3 and A[3] else None
m = json.load(open(MAP))
if LOCP:
    _plan = pp.Rig.plan
    def plan(self, mode):
        items = _plan(self, mode); xl = self.map.get("x_loc", {})
        items = [it for it in items if not (it[1] == "rot" and it[2] in xl)] + [(c, "translate", j, 1.0) for j, c in xl.items()]
        items.sort(key=lambda it: self.depth[it[0]]); return items
    pp.Rig.plan = plan
arm = bpy.data.objects[m["armature"]]; head = bpy.data.objects["M head"]
R = fb.start(m, "rface"); S = R.S; R.reset_pose("fk"); R.vl.update(); C.init_snap = C.snap_all()
fb.CAPS.update(settle=40, polish=10)
RES = dict(map=MAP, locpatch=LOCP, n_joints=S.N, written=[(c, k, j) for c, k, j, g in R.plan("keep") if j in ("jaw", "jaw_tip", "tongue", "tongue1", "tongue2", "tongue_tip", "lip_L", "lip_L_tip", "brow_L", "brow_L_tip", "ear_L", "ear_L_tip", "eye_L", "eye_L_tip", "eye_L_aim")])
def J(n): return S.idx[n]
def rotdeg(A_, B_):
    Rr = A_.T @ B_; return math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(Rr) - 1) / 2))))
SETS = {
    "free": [],
    "head": [("head", "PIN_LOC"), ("head", "PIN_ROT")],
    "head_neck_chest": [("head", "PIN_LOC"), ("head", "PIN_ROT"), ("neck", "PIN_LOC"), ("neck", "PIN_ROT"), ("spine3", "PIN_LOC"), ("spine3", "PIN_ROT"), ("foot_L", "PIN_LOC"), ("foot_R", "PIN_LOC")],
    "lockstop_head": [("head", "LOCK_STOP")],
    "feet": [("foot_L", "PIN_LOC"), ("foot_R", "PIN_LOC")],
}
def case(name, jn, off, setname, extra=()):
    if ONLY and name.split("@")[0] not in ONLY: return
    try:
        fb.reset(); bpy.context.view_layer.update()
        if jn not in S.idx: RES[name] = dict(skipped="no joint " + jn); return
        msgs = [C.toggle(p, w, C.get_pose()[0]) for p, w in SETS[setname] + list(extra)]
        me0 = bm.evaluated_mesh(head)
        r = fb.drag_joint(jn, off, n=12); me1 = bm.evaluated_mesh(head)
        j = J(jn); P0 = r["state0"]["P"]; P1 = r["state1"]["P"]; D0 = r["state0"]["D"]; D1 = r["state1"]["D"]; hh = J("head"); he = J("head_end")
        tgt = P0[j] + np.asarray(off); vi = int(np.argmin(np.linalg.norm(me0 - P0[j], axis=1)))
        rel = float(np.linalg.norm(D1[hh].T @ (P1[j] - P1[hh]) - D0[hh].T @ (P0[j] - P0[hh])) * 1e3)
        scr = np.asarray(P1[j] - tgt); scr[1] = 0.0   # front view (camera on -Y looking +Y): the miss the animator sees on screen
        out = dict(screen_miss_mm=round(float(np.linalg.norm(scr) * 1e3), 2), set=setname, extra=list(extra), msgs=msgs, asked_mm=round(float(np.linalg.norm(off) * 1e3), 1), joint_moved_mm=round(float(np.linalg.norm(P1[j] - P0[j]) * 1e3), 2),
                   miss_mm=round(r["miss_mm"], 2), solver_miss_mm=round(r["solver_miss_mm"], 2), rel_to_head_mm=round(rel, 2),
                   head_end_moved_mm=round(float(np.linalg.norm(P1[he] - P0[he]) * 1e3), 2), head_rot_deg=round(rotdeg(D0[hh], D1[hh]), 2),
                   pins={p: round(float(np.linalg.norm(P1[J(p)] - P0[J(p)]) * 1e3), 2) for p, w in SETS[setname] + list(extra) if w == "PIN_LOC"},
                   pins_rot_deg={p: round(rotdeg(D0[J(p)], D1[J(p)]), 2) for p, w in SETS[setname] + list(extra) if w == "PIN_ROT"},
                   mesh_near_joint_moved_mm=round(float(np.linalg.norm(me1[vi] - me0[vi]) * 1e3), 2), step_ms_med=round(r["step_ms_med"], 1), step_ms_max=round(r["step_ms_max"], 1),
                   top_moved=sorted([(S.names[i], round(float(np.linalg.norm(P1[i] - P0[i]) * 1e3), 1)) for i in range(S.N) if np.linalg.norm(P1[i] - P0[i]) > 1e-3 and i != j], key=lambda x: -x[1])[:5])
        RES[name] = out; print(name, json.dumps(out)[:420], flush=True)
    except Exception as e:
        traceback.print_exc(); RES[name] = dict(error=repr(e), tb=traceback.format_exc()[-600:]); print(name, "ERROR", repr(e), flush=True)
DR = [("jaw_open", "jaw_tip", (0, 0.01, -0.03)), ("tongue_out", "tongue_tip", (0, -0.02, 0)), ("lip_out", "lip_L_tip", (0.02, 0, 0)), ("brow_up", "brow_L_tip", (0, 0, 0.015)),
      ("ear_out", "ear_L_tip", (0.03, 0, 0)), ("eye_aim", "eye_L_tip", (0.03, 0, 0.0)), ("eye_aim_target", "eye_L_aim", (0.10, 0, 0.0))]
DR2 = [("jaw_open_tangent", "jaw_tip", (0, 0.0251, -0.0166)), ("jaw_down_screen", "jaw_tip", (0, 0, -0.03)), ("tongue_tip_out", "tongue_tip", (0, -0.015, 0)), ("tongue_tip_up", "tongue_tip", (0, 0, 0.01)),
       ("lip_corner_up", "lip_L_tip", (0, 0, 0.01)), ("brow_inner_up", "brow_L_tip", (0, 0, 0.012)), ("ear_out20", "ear_L_tip", (0.02, 0, 0)), ("eye_side10", "eye_L_tip", (0.01, 0, 0)), ("eye_target_side100", "eye_L_aim", (0.1, 0, 0))]
SETS["lockstop_jaw"] = [("jaw", "LOCK_STOP")]
for setname in ("free", "head", "head_neck_chest", "lockstop_head", "lockstop_jaw"):
    for nm, jn, off in DR + DR2: case("%s@%s" % (nm, setname), jn, off, setname)
case("head_side_pin_jawtip@free", "head_end", (0.08, 0, 0.0), "free", extra=(("jaw_tip", "PIN_LOC"),))
case("head_side_pin_jawtip@feet", "head_end", (0.08, 0, 0.0), "feet", extra=(("jaw_tip", "PIN_LOC"),))
case("hand_up@feet", "hand_L", (0, 0, 0.2), "feet")
fb.jd(OUT, RES); print("DONE")
