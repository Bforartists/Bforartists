"""V62: the same edit measured on the v6.1 code (env PUPPET_CODE=...v6_3_window/code): does the keyed control survive the 0.2 s tick? args: <out> <kind> <ctrl> <frame> <deg>"""
import sys, os
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/review/item34/scripts")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/review/item34/scripts/tp61"))
import numpy as np, bpy, rv, scn61, json
A = sys.argv[sys.argv.index("--") + 1:]; OUT, KIND, CTRL, FRAME, DEG = A[0], A[1], A[2], int(A[3]), float(A[4])
G = scn61.open_scene(KIND, OUT); C, R = G["C"], G["R"]; PW = G["PW"]
def tick(n=2):
    for _ in range(n): PW.tool_sync()
rv.autokey(False); rv.enter(); tick(3); rv.leave(); rv.at(FRAME); tick(3); P_seen = rv.Pw().copy()
rv.rot_ctrl(CTRL, (1, 0, 0), DEG); ch = R.channel_value(CTRL).copy(); P_rot = rv.Pw().copy(); tail0 = np.array(rv.arm().matrix_world @ R.pb[CTRL].tail)
rv.key_bone(CTRL, FRAME); R.vl.update(); tick(3)
d = float(np.abs(R.channel_value(CTRL) - ch).max()); tl = float(np.linalg.norm(np.array(rv.arm().matrix_world @ R.pb[CTRL].tail) - tail0) * 1e3); aj = float(np.linalg.norm(rv.Pw() - P_rot, axis=1).max() * 1e3)
print("BASE61", json.dumps(dict(code=rv.CODE, ctrl=CTRL, deg=DEG, control_value_diff_after_tick=round(d, 6), tail_move_mm=round(tl, 2), all_joints_vs_rotated_mm=round(aj, 2))), flush=True)
