"""offline helpers: per-channel candidate entries (copy of the loop in measure_v2.analyse) so the per-channel numbers can be inspected and new features derived."""
import sys, os, json, math, types, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for n in ("bpy", "mathutils"):
    if n not in sys.modules:
        m = types.ModuleType(n); sys.modules[n] = m
sys.modules["mathutils"].Matrix = sys.modules["mathutils"].Quaternion = sys.modules["mathutils"].Euler = sys.modules["mathutils"].Vector = object
import measure_v2 as M
R = "D:/bfa_spikes_work/7171-measure/results/"
MY = "D:/bfa_spikes_work/7171-measure/per_rig/rigify/results/"
def P(n): return MY + n if os.path.exists(MY + n) else R + n
def load(tag, key):
    d = json.load(open(P("%s_%s.json" % (tag, key)))); arr = dict(np.load(P("%s_%s_resp.npz" % (tag, key))))
    return d["meta"], arr, d
def entries(meta, arr, rigid_tol=0.25):
    """dict bone_name -> list of per-channel entries (every channel that rotates the bone noticeably)"""
    D = meta["deform"]; nd = len(D); dparent = [d["parent"] for d in D]; names = [d["name"] for d in D]
    sub, children = M._subtree(dparent)
    R_ = meta["responses"]; ROT = arr["rot"]; DP = arr["dpos"]; eps_r, eps_t = meta["eps_r"], meta["eps_t"]
    ctrl_info = {c["name"]: c for c in meta["controls"]}
    out = {n: [] for n in names}
    for ri, r in enumerate(R_):
        if r["kind"] != "rot": continue
        rot = ROT[ri]; dp = DP[ri]; ang = np.linalg.norm(rot, axis=1); disp = np.linalg.norm(dp, axis=1)
        moved = (ang > eps_r) | (disp > eps_t)
        if moved.sum() == 0: continue
        step = r["step"]
        n_unl = sum(1 for k in range(3) if ctrl_info[r["ctrl"]]["rot"][k]) if r["ctrl"] in ctrl_info else 3
        for b in np.where(ang > max(0.2 * step, eps_r * 5))[0]:
            ratio = ang[b] / step; s2 = 2 * math.sin(min(ang[b], 3.0) / 2); pivot = float(np.linalg.norm(dp[b]) / s2)
            S = sub[b]; kids = S[S != b]
            rig_frac = float((np.linalg.norm(rot[kids] - rot[b], axis=1) < rigid_tol * step).mean()) if len(kids) else 1.0
            inS = np.zeros(nd, bool); inS[S] = True
            axis_v = rot[b] / max(ang[b], 1e-12)
            out[names[b]].append(dict(ctrl=r["ctrl"], state=r["state"], ch=r["axis"], axis_dot=float(np.dot(axis_v, np.array(r["world_axis"]))), ratio=float(ratio), pivot=pivot,
                rigid_frac=rig_frac, n_kids=int(len(kids)), nmoved=int(moved.sum()), n_all=int(r.get("n_all_moved", 0)), n_out=int((moved & ~inS).sum()), n_unlocked=n_unl, ri=ri))
    return out
