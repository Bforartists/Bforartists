"""V58 item 7: cost of the section highlight, v5.7 classes against v5.8 classes in the same process, on the plain biped's mesh subdivided and applied (weights kept).
-- <code v5.8> plain <out> <tag> level=N   (v5.7 module is loaded from v5_7_window\code\puppet_v57.py)"""
import sys, os, json, math, time, types, importlib.util
sys.dont_write_bytecode = True
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_8/tests/scripts"))
import numpy as np, bpy
from mathutils.bvhtree import BVHTree
A_ = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A_[0], A_[1], A_[2], A_[3]; OPT = dict(a.split("=", 1) for a in A_[4:] if "=" in a)
LV = int(OPT.get("level", 3))
body = [o for o in bpy.data.objects if o.type == 'MESH'][0]; res = dict(level=LV, code=CODE)
def heavy():
    if LV <= 0: return
    am = [m for m in body.modifiers if m.type == 'ARMATURE'][0]; am.show_viewport = False
    ss = body.modifiers.new("rv_sub", 'SUBSURF'); ss.levels = LV; ss.subdivision_type = 'CATMULL_CLARK'
    dg = bpy.context.evaluated_depsgraph_get(); ev = body.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
    body.modifiers.remove(ss); body.data = me; am.show_viewport = True; bpy.context.view_layer.update()
heavy(); res["vertices"] = len(body.data.vertices)
import a_common as A
G = A.init(KIND, CODE, OUT); C, R, S, J, V58mod, r5 = G["C"], G["R"], G["S"], G["J"], G["V57"], G["r5"]
spec = importlib.util.spec_from_file_location("old57", (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_7/code/puppet_v57.py")); V57old = importlib.util.module_from_spec(spec); spec.loader.exec_module(V57old)
def ms(f, *a, n=1):
    out = []
    for _ in range(n): t = time.perf_counter(); f(*a); out.append((time.perf_counter() - t) * 1e3)
    return out
def pose_change(k=[0]):
    k[0] += 1; pb = R.pb[J["elbow_L"]]
    if pb.rotation_mode == 'QUATERNION': pb.rotation_quaternion = (math.cos(0.05 * (k[0] % 7)), math.sin(0.05 * (k[0] % 7)), 0, 0)
    else: pb.rotation_euler = (0.05 * (k[0] % 7), 0, 0)
    R.vl.update()
LOG = dict(built=0, bytes=0)
class Bt:
    def draw(self, sh): pass
def bfs(sh, kind, data, indices=None): LOG["built"] += 1; LOG["bytes"] += data["pos"].nbytes + data["color"].nbytes; return Bt()
gpu_ = types.SimpleNamespace(shader=types.SimpleNamespace(from_builtin=lambda n: "SH"), state=types.SimpleNamespace(blend_set=lambda *a: None, depth_test_set=lambda *a: None, depth_mask_set=lambda *a: None))
C.pins = {J["foot_L"]: dict(loc=np.zeros(3), rot=None, stop=False, lrot=False), J["foot_R"]: dict(loc=np.zeros(3), rot=None, stop=False, lrot=False), J["hips"]: dict(loc=np.zeros(3), rot=None, stop=False, lrot=False)}
ch = S.idx[J["chest"]]
for label, V in (("v5_7", V57old), ("v5_8", V58mod)):
    sk = V.SkinMap(R); SD = V.SectionDraw(); off = V.section_offset(R); o = {}
    o["first_build_ms"] = round(ms(sk.refresh)[0], 1)
    ent_hover = V.section_entries(C, ch, None, 0.6); ent_drag = V.section_entries(C, None, ch, 0.6)
    # per mouse move of a surface drag: Blender evaluates the pose, the redraw draws the dragged section (new pose every time)
    d_ = []; geo = []; 
    for i in range(10):
        pose_change(); sk.invalidate(); d_ += ms(SD.draw, sk, ent_drag, 0.6, off, gpu_, bfs)
    o["drag_redraw_ms_median"] = round(float(np.median(d_)), 2); o["drag_redraw_ms_max"] = round(max(d_), 2); o["entries_drawn_per_redraw"] = len(ent_drag)
    h_ = []
    for i in range(10): pose_change(); sk.invalidate(); h_ += ms(SD.draw, sk, ent_hover, 0.6, off, gpu_, bfs)
    o["hover_redraw_after_pose_ms_median"] = round(float(np.median(h_)), 2); o["entries_hover"] = len(ent_hover)
    o["hover_redraw_cached_ms_median"] = round(float(np.median(ms(SD.draw, sk, ent_hover, 0.6, off, gpu_, bfs, n=10))), 3)
    cam = A.Cam(yaw=28); P = C.joint_positions(); x, y = cam.px(P[ch])[0]; ro, rd = cam.ray(x, y + 10)
    p_ = []
    for i in range(5): pose_change(); sk.invalidate(); p_ += ms(sk.pick, ro, rd)
    o["pick_after_pose_change_ms_median"] = round(float(np.median(p_)), 2)
    if label == "v5_8": o["geo_refresh_ms_median"] = None; g_ = []; 
    if label == "v5_8":
        for i in range(8): pose_change(); sk.invalidate(); g_ += ms(sk.refresh_geo)
        o["geo_refresh_ms_median"] = round(float(np.median(g_)), 2)
    res[label] = o
res["blender_eval_ms_median"] = None
ev_ = []
for i in range(8):
    k = i + 20; pb = R.pb[J["elbow_L"]]; pb.rotation_euler = (0.05 * (k % 7), 0, 0) if pb.rotation_mode != 'QUATERNION' else pb.rotation_euler
    t = time.perf_counter(); R.vl.update(); ev_.append((time.perf_counter() - t) * 1e3)
res["blender_eval_ms_median"] = round(float(np.median(ev_)), 2)
json.dump(res, open(os.path.join(OUT, "t7_cost_L%d.json" % LV), "w"), indent=1); print(TAG, json.dumps(res)); print("DONE", TAG)
