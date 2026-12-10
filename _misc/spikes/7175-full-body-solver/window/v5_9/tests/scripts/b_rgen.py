"""review v5.7 B7: holders on the generated Rigify rig with "Allow on generated rigs": which bones carry the IK, does the shin bend in its middle, does the visible mesh hold, do the controls follow?
bforartists -b <copy> --python b_rgen.py -- <code> rigify <out> <tag>"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import b_common as B
from b_common import G
import r5
A = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]
B.init(CODE, KIND, OUT); C, R, S, J, CT, V57 = G["C"], G["R"], G["S"], G["J"], G["CT"], G["V57"]
body = CT["body"]; fL = J["foot_L"]
B.reset("fk"); B.keyctrl(body, 1); B.at(24); r5.move(body, B.lat() * 0.30 - R.up * 0.15); B.keyctrl(body, 24); B.at(1); B.pin_range(fL, 3, 20); B.autokey(False)
plant = R.to_world(np.array(C.tracks[fL][0]["loc"]))
ob = R.ob; Mw = np.array(ob.matrix_world); me = bpy.data.objects[R.map["meshes"][0]]
def wpos(v): return (Mw @ np.append(np.array(v), 1))[:3]
dg = bpy.context.evaluated_depsgraph_get(); B.at(3); ev = me.evaluated_get(dg).data; co = np.array([list(me.matrix_world @ v.co) for v in ev.vertices]); vk = int(np.argmin(np.linalg.norm(co - plant, axis=1)))
v0 = co[vk].copy()
def state(f):
    B.at(f); dg = bpy.context.evaluated_depsgraph_get(); ev = me.evaluated_get(dg).data; v = np.array(me.matrix_world @ ev.vertices[vk].co)
    pb = ob.pose.bones; a = np.array(pb["DEF-shin.L"].tail) - np.array(pb["DEF-shin.L"].head); b = np.array(pb["DEF-shin.L.001"].tail) - np.array(pb["DEF-shin.L.001"].head)
    ang = math.degrees(math.acos(np.clip(a @ b / np.linalg.norm(a) / np.linalg.norm(b), -1, 1)))
    org = B.mm(wpos(pb["ORG-shin.L"].tail), plant); defs = B.mm(wpos(pb["DEF-shin.L.001"].tail), plant); ctl = B.mm(wpos(pb["foot_fk.L"].head), plant)
    return dict(mesh_ankle_vertex_vs_plant_mm=round(B.mm(v, v0), 1), DEF_shin_tail_vs_plant_mm=round(defs, 2), ORG_shin_tail_vs_plant_mm=round(org, 1), foot_fk_control_vs_plant_mm=round(ctl, 1), angle_between_the_two_DEF_shin_segments_deg=round(ang, 1))
before = {f: state(f) for f in (3, 12, 20)}
rep = V57.hold_pins(C, "HOLDERS", ramp=0, allow_generated=True)
after = {f: state(f) for f in (3, 12, 20)}
res = dict(added=rep["holders"]["added"], skipped=rep["holders"]["skipped"], before=before, after=after)
print(TAG, json.dumps(res)); B.dump("b_rgen_rigify.json", res)
