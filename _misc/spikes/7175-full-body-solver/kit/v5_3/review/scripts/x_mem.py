"""review: the window's remembered pose after a release that still solved (Drag.finish stores self.pose, set before release()). Drag 1 is released while the mouse moves
(or right after a jump); then drag 2 starts on another joint and makes one tiny move. Measured: remembered pose vs the rig after drag 1, the rig jump at the first move of drag 2,
and a pin placed on the dragged joint (captured from the remembered pose) vs where the joint is on the rig. Imports the window code read-only (WIN_CODE).
bforartists -b --factory-startup <rig copy> --python x_mem.py -- <plain|rigify> <out dir>"""
import sys, os, json
WIN = os.environ.get("WIN_CODE", (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_3/code")).replace("\\", "/")
sys.path.insert(0, WIN)
import numpy as np
import bpy
import puppet as pp
import puppet_window as PW
KIND, OUT = sys.argv[sys.argv.index("--") + 1:][:2]
os.makedirs(OUT, exist_ok=True); TMP = os.environ.get("TEMP", OUT)
if KIND == "plain":
    import plain5
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
    MAP = os.path.join(OUT, "plain_map_%d.json" % os.getpid()); json.dump(plain5.auto_map(arm, meshes), open(MAP, "w"))
    J = dict(hips="mixamorig:Hips", head="mixamorig:HeadTop_End.tip", hand_R="mixamorig:RightHand", hand_L="mixamorig:LeftHand", foot_L="mixamorig:LeftFoot", foot_R="mixamorig:RightFoot", tip_R="mixamorig:RightHand.tip", elbow_R="mixamorig:RightForeArm")
else:
    MAP = os.path.join(WIN, "maps", "rigify__biped_light.json")
    J = dict(hips="hips", head="head_end", hand_R="hand_R", hand_L="hand_L", foot_L="foot_L", foot_R="foot_R", tip_R="hand_end_R", elbow_R="farm_R")
C = PW.CORE; C.setup(MAP, TMP, mode="keep", solver="PUPPET"); R = C.R; S = R.S
if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
C.init_snap = C.snap_all()
if J["head"] not in S.idx: J["head"] = [n for n in S.names if "head" in n.lower()][-1]


def vec(name, dist): return {"up": R.up, "down": -R.up, "fwd": R.fwd, "back": -R.fwd, "right": -R.lat, "left": R.lat}[name] * dist
def reset(): C.restore_all(C.init_snap); C.mem = None; C.pins = {}; C.dirty = True; R.clear_animation(); R.rebind()
def rigP(): R.rebind(); return R.to_world(R.joint_world()[0])


rows = []
cases = [("hand_R hips pinned, released moving", "tip_R", [("hips", "PIN_LOC")], [("up", 0.30), ("fwd", 0.30)], "moving"),
         ("hand_R feet pinned, released after a jump", "tip_R", [("foot_L", "PIN_LOC"), ("foot_R", "PIN_LOC")], [("fwd", 0.45), ("up", 0.10)], "jump"),
         ("head down, feet+hips pinned, released after a jump", "head", [("foot_L", "PIN_LOC"), ("foot_R", "PIN_LOC"), ("hips", "PIN_LOC")], [("fwd", 0.12), ("down", 0.15)], "jump"),
         ("hand around pinned elbow, released after a jump", "tip_R", [("foot_L", "PIN_LOC"), ("foot_R", "PIN_LOC"), ("elbow_R", "PIN_LOC")], [("fwd", 0.12), ("up", 0.15)], "jump"),
         ("hips feet pinned, released moving", "hips", [("foot_L", "PIN_LOC"), ("foot_R", "PIN_LOC")], [("down", 0.20), ("fwd", 0.08)], "moving")]
for lab, jn, pins, offs, how in cases:
    reset()
    if KIND == "rigify": R.reset_pose("fk"); R.vl.update(); C.init_snap = C.snap_all()
    for pj, what in pins: C.toggle(J[pj], what)
    j = S.idx[J[jn]]; d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j]); tot = sum((vec(a, b) for a, b in offs), np.zeros(3))
    n = 14
    if how == "moving":
        for k in range(1, n + 1): d.move(p0 + tot * k / n)
    else:
        for k in range(1, 6): d.move(p0 + tot * 0.3 * k / 5)
        d.move(p0 + tot)                                                           # a jump, released at once
    pend = bool(d.pending); tight = getattr(d, "is_tight", None)
    Pshown = rigP()
    d.finish(False, 1); C.end_drag(); Prel = rigP()
    mem_vs_rig = float(np.linalg.norm(R.to_world(C.mem[0].P) - Prel, axis=1).max() * 1e3)
    # a pin placed now on the joint just dragged: captured from the remembered pose
    C.toggle(J[jn], "PIN_LOC"); cap = R.to_world(C.pins[J[jn]]["loc"]); pin_vs_rig = float(np.linalg.norm(cap - Prel[j]) * 1e3); C.toggle(J[jn], "PIN_LOC")
    # drag 2: the other hand, one tiny move (0.5 mm)
    j2 = S.idx[J["hand_L"]]; pose2, items, controls, key, from_mem = C.get_pose(); d2 = C.begin_drag(j2); q0 = R.to_world(d2.pose0.P[j2])
    d2.move(q0 + vec("up", 0.0005)); P2 = rigP()
    jump2 = float(np.linalg.norm(P2 - Prel, axis=1).max() * 1e3); jw = S.names[int(np.argmax(np.linalg.norm(P2 - Prel, axis=1)))]
    d2.cancel(); C.end_drag()
    row = dict(case=lab, pending_before_release=pend, tight_before_release=tight, release_moved_rig_mm=float(np.linalg.norm(Prel - Pshown, axis=1).max() * 1e3), remembered_vs_rig_mm=mem_vs_rig,
               next_drag_from_memory=bool(from_mem), next_drag_first_tiny_move_jump_mm=jump2, jump_joint=jw, pin_on_dragged_joint_vs_rig_mm=pin_vs_rig)
    rows.append(row); print("XMEM", json.dumps(row), flush=True)
json.dump(rows, open(os.path.join(OUT, "xmem_%s_%s.json" % (KIND, os.path.basename(os.path.dirname(WIN)))), "w"), indent=1)
bpy.ops.wm.quit_blender()
