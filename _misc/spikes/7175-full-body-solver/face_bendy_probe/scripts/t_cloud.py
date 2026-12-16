"""CloudRig light biped (generated file, scripts disabled): bendy parts. bforartists -b cloudrig_stored.blend --python t_cloud.py -- <outdir>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, json, traceback
import fb, bm
from fb import C
OUT = sys.argv[sys.argv.index("--") + 1]; os.makedirs(OUT, exist_ok=True)
arm = bpy.data.objects["CLOUD RIG BIPED Light"]; mesh = bpy.data.objects["CLD BIPED Light"]; deform = [b.name for b in arm.data.bones if b.use_deform]
for md in mesh.modifiers:
    if md.type == 'SUBSURF': md.show_viewport = False; md.show_render = False   # indices of the evaluated mesh = the original ones, so the straight-bone comparison works
m = json.load(open((__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/cloudrig/maps/cloudrig__biped_light__LIKORch_tw.json"))); R = fb.start(m, "cloud"); S = R.S; fb.CAPS.update(settle=60, polish=20)
RES = dict(n_joints=S.N, deform=len(deform), bbone_deform=sum(1 for b in arm.data.bones if b.use_deform and b.bbone_segments > 1), n_constraint_bones=len(R._cbones))
import check_map; ov = check_map.override_scan(R); RES["override_scan_replaced"] = len(ov)
g0 = bm.gap_mm(mesh, arm, deform); RES["rest_gap_mm_max"] = float(g0.max())
def pin(jn): C.toggle(jn, "PIN_LOC", C.get_pose()[0])
def jcase(name, jn, off, pins=()):
    try:
        fb.reset(); [pin(p) for p in pins]
        r = fb.drag_joint(jn, off, n=20); g = bm.gap_mm(mesh, arm, deform)
        RES[name] = dict(asked_mm=round(r["target_offset_mm"], 1), miss_mm=round(r["miss_mm"], 2), moved_mm=round(r["moved_mm"], 1), gap_max_mm=round(float(g.max()), 2), gap_p95_mm=round(float(np.percentile(g, 95)), 2), pins={p: round(float(np.linalg.norm(r["state1"]["P"][S.idx[p]] - r["state0"]["P"][S.idx[p]]) * 1e3), 2) for p in pins},
                         step_ms=[round(r["step_ms_med"], 1), round(r["step_ms_p95"], 1), round(r["step_ms_max"], 1)], moved={k: v for k, v in fb.joint_moves(r).items() if v > 1}); print(name, RES[name], flush=True)
    except Exception as e: traceback.print_exc(); RES[name] = dict(error=repr(e))
def scase(name, bone, off, pins=(), frac=0.5):
    try:
        fb.reset(); [pin(p) for p in pins]; v = bm.pick_vertex(mesh, arm, bone, frac); r = bm.skin_drag(v, mesh, off, n=20)
        if not r.get("hit_ok"): RES[name] = dict(hit_ok=False); return
        g = bm.gap_mm(mesh, arm, deform)
        RES[name] = dict(joint=r["joint"], plan=r["plan"], asked_mm=round(r["asked_mm"], 1), mesh_moved_mm=round(r["mesh_moved_mm"], 1), miss_mm=round(r["miss_mm"], 2), gap_at_tracked_mm=round(float(g[r["track_vertex"]]), 2), gap_at_tracked_rest_mm=round(float(g0[r["track_vertex"]]), 2),
                         step_ms=[round(r["step_ms_med"], 1), round(r["step_ms_p95"], 1), round(r["step_ms_max"], 1)], pins={p: round(float(np.linalg.norm(r["state1"]["P"][S.idx[p]] - r["state0"]["P"][S.idx[p]]) * 1e3), 2) for p in pins}); print(name, RES[name], flush=True)
    except Exception as e: traceback.print_exc(); RES[name] = dict(error=repr(e))
jcase("hand_L_up_feet_pinned", "hand_L", (0, 0, 0.25), pins=("foot_L", "foot_R")); jcase("hand_L_across_feet_pinned", "hand_L", (0.15, -0.2, 0.0), pins=("foot_L", "foot_R"))
jcase("hand_L_up_elbow_pinned", "hand_L", (0.0, -0.15, 0.1), pins=("farm_L",))
scase("skin_upperarm_mid", "DEF-UpperArm_2.L", (0, 0, 0.15), pins=("foot_L", "foot_R"), frac=0.0)
scase("skin_forearm_mid", "DEF-Forearm_1.L", (0, -0.1, 0.15), pins=("foot_L", "foot_R"), frac=0.5)
scase("skin_forearm_mid_elbow_pin", "DEF-Forearm_1.L", (0, -0.1, 0.1), pins=("farm_L",), frac=0.5)
scase("skin_thigh_mid", "DEF-Thigh_2.L", (0.0, -0.15, 0.1), pins=("foot_R",), frac=0.0)
fb.jd(os.path.join(OUT, "cloud.json"), RES); print("DONE")
