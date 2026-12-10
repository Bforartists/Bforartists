"""W5 / M51 headless tests of the window edition's logic on kit v5.1 (Core / Drag, no window). NEW FILE. M51: targets in scene units (Drag.move = DragSession.step), mid-drag switches, out-and-back, pins across undo, LOCK joint.
bforartists -b --factory-startup <rig.blend> --python tests_headless.py -- <plain|rigify> <results dir>"""
import sys, os, json, math, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import bpy
import puppet as pp
import puppet_window as PW
from skel_gen import rot_angle_deg

KIND, OUT = sys.argv[sys.argv.index("--") + 1:][:2]
os.makedirs(OUT, exist_ok=True)
TMP = os.environ.get("TEMP", OUT)
if KIND == "plain":
    import plain5
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
    m = plain5.auto_map(arm, meshes); MAP = os.path.join(OUT, "plain_map.json"); json.dump(m, open(MAP, "w"), indent=1)
    J = dict(hips="mixamorig:Hips", head="mixamorig:Head", neck="mixamorig:Neck", hand_R="mixamorig:RightHand", hand_L="mixamorig:LeftHand", foot_L="mixamorig:LeftFoot", foot_R="mixamorig:RightFoot",
             chest="mixamorig:Spine2", tip_R="mixamorig:RightHand.tip", elbow_R="mixamorig:RightForeArm")
else:
    MAP = os.path.join(HERE, "maps", "rigify__biped_light.json")
    J = dict(hips="hips", head="head", neck="neck", hand_R="hand_R", hand_L="hand_L", foot_L="foot_L", foot_R="foot_R", chest="spine3", tip_R="hand_end_R", elbow_R="farm_R")
C = PW.CORE
C.setup(MAP, TMP, mode="keep", solver="PUPPET"); R = C.R; S = R.S
if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
C.init_snap = C.snap_all()
mesh_objs = [bpy.data.objects[n] for n in R.map["meshes"]]
RES = dict(kind=KIND, blender=bpy.app.version_string, puppet_py_sha=None)


def mesh_world():
    R.rebind(); dg = bpy.context.evaluated_depsgraph_get(); out = []
    for ob in [bpy.data.objects[n] for n in R.map["meshes"]]:
        ev = ob.evaluated_get(dg); me = ev.data; a = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", a)
        Mo = np.array(ob.matrix_world); out.append(a.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3])
    return np.concatenate(out)


def state():
    R.rebind(); P, D = R.joint_world(); return dict(P=P.copy(), D=D.copy(), mesh=mesh_world(), chan=C.snap_all())


def chan_diff(a, b):
    worst = 0.0
    for k in a:
        if isinstance(k, tuple): worst = max(worst, abs(float(a[k]) - float(b[k]))); continue
        for x, y in zip(a[k], b[k]): worst = max(worst, float(np.abs(np.array(x) - np.array(y)).max()))
    return worst


def cmp(a, b):
    dj = np.linalg.norm(a["P"] - b["P"], axis=1) * 1e3; dm = np.linalg.norm(a["mesh"] - b["mesh"], axis=1) * 1e3
    ang = max(rot_angle_deg(a["D"][i], b["D"][i]) for i in range(S.N) if not S.is_end[i])
    return dict(joint_mm=float(dj.max()), mesh_mm=float(dm.max()), joint_deg=float(ang), channel_abs=chan_diff(a["chan"], b["chan"]))


def vec(name, dist): return {"up": R.up, "down": -R.up, "fwd": R.fwd, "back": -R.fwd, "right": -R.lat, "left": R.lat}[name] * dist


def do_drag(jn, offsets, n=20, finish=True, autokey=False, cancel=False):
    """drag joint jn by the sum of the offsets (name, metres) in n smooth moves; returns the Drag"""
    j = S.idx[jn]; d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j]); tot = sum((vec(a, b) for a, b in offsets), np.zeros(3))      # M51: scene units
    for k in range(1, n + 1):
        t = k / n; t = t * t * (3 - 2 * t); d.move(p0 + tot * t)
    if cancel: d.cancel()
    elif finish: d.finish(autokey, bpy.context.scene.frame_current)
    C.end_drag(); return d


def reset(): C.restore_all(C.init_snap); C.mem = None; C.pins = {}; C.dirty = True; R.clear_animation(); R.rebind()



import itertools
res={}
def run(label, setup, offs):
    reset()
    if KIND=="rigify": R.reset_pose("fk"); R.vl.update()
    h0=state(); setup(); d=do_drag(J["hips"], offs, n=24); s_=state(); hi=S.idx[J["head"]]; ci=S.idx[J["chest"]]; ni=S.idx[J["neck"]]
    res[label]=dict(head_room=round(float(rot_angle_deg(h0["D"][hi], s_["D"][hi])),1), chest_room=round(float(rot_angle_deg(h0["D"][ci], s_["D"][ci])),1), head_vs_chest=round(float(rot_angle_deg(h0["D"][ci].T@h0["D"][hi], s_["D"][ci].T@s_["D"][hi])),1), hips_moved=round(float(np.linalg.norm(h0["P"][S.idx[J["hips"]]]-s_["P"][S.idx[J["hips"]]])*1e3)), head_moved=round(float(np.linalg.norm(h0["P"][hi]-s_["P"][hi])*1e3)))
    reset()
feetA=lambda: (C.toggle(J["foot_L"],"PIN_LOC"),C.toggle(J["foot_R"],"PIN_LOC"))
def run2(label, setup, jn, offs):
    reset()
    if KIND=="rigify": R.reset_pose("fk"); R.vl.update()
    h0=state(); setup(); d=do_drag(J[jn], offs, n=24); s_=state(); hi=S.idx[J["head"]]; ci=S.idx[J["chest"]]; ni=S.idx[J["neck"]]; hp=S.idx[J[jn]]
    res[label]=dict(head_room=round(float(rot_angle_deg(h0["D"][hi], s_["D"][hi])),1), chest_room=round(float(rot_angle_deg(h0["D"][ci], s_["D"][ci])),1), neck_vs_chest=round(float(rot_angle_deg(h0["D"][ci].T@h0["D"][ni], s_["D"][ci].T@s_["D"][ni])),1), head_vs_neck=round(float(rot_angle_deg(h0["D"][ni].T@h0["D"][hi], s_["D"][ni].T@s_["D"][hi])),1), drag_moved=round(float(np.linalg.norm(h0["P"][hp]-s_["P"][hp])*1e3)), head_moved=round(float(np.linalg.norm(h0["P"][hi]-s_["P"][hi])*1e3)))
    reset()
for jn,offs,nm in (("hips",[("left",.2),("down",.05)],"hips left.2"),("chest",[("left",.25)],"chest left.25"),("chest",[("fwd",.25),("down",.1)],"chest fwd.25")):
  for hp in (False, True):
    base=(lambda: (feetA(), C.toggle(J["head"],"PIN_LOC"))) if hp else feetA
    tag=nm+(" feet+head P" if hp else " feet P")
    run2(tag+" | none", base, jn, offs)
    run2(tag+" | U neck", lambda: (base(), C.toggle(J["neck"],"LOCK_JOINT")), jn, offs)
    run2(tag+" | L neck", lambda: (base(), C.toggle(J["neck"],"LOCK_STOP")), jn, offs)
    run2(tag+" | J neck", lambda: (base(), C.toggle(J["neck"],"LOCK_ROT")), jn, offs)
    run2(tag+" | O head", lambda: (base(), C.toggle(J["head"],"PIN_ROT")), jn, offs)
for k,v in res.items(): print("RES",k,v)
bpy.ops.wm.quit_blender()
