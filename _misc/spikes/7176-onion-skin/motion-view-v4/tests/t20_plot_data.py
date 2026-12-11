"""T20: real data of this add-on for the matplotlib pictures (pictures/v2_data.npz). -- biped"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
kind = "biped"
sc, arm, pg, RT, a = boot(kind, [(ARM[kind], "mixamorig:Hips", 'HEAD'), ("Ball", None, None)])
spH = next(s for s in RT.specs if s.kind == 'BONE'); spB = next(s for s in RT.specs if s.kind == 'OBJ')
out = {}
fr = np.arange(1, 49)
def pts(sp): return np.array([path_pos(sp, int(f)) for f in fr])
def dense(sp, t0, t1): return dense_polyline(sc, sp, t0, t1, 0.1)
def handles(sp):
    L, R, K, F = [], [], [], []
    for f in spec_keys(sp):
        hm = E.handle_model_for(RT, sp, f)
        if hm is None or f < 1 or f > 48: continue
        L.append(hm["L"]); R.append(hm["R"]); K.append(hm["key"]); F.append(f)
    return np.array(L), np.array(R), np.array(K), np.array(F)
# theme colours (what the add-on draws with)
for t in ('FREE', 'AUTO', 'VECTOR', 'ALIGNED', 'AUTO_CLAMPED'):
    out["col_" + t] = np.array(TH.handle_color(t, False)); out["colsel_" + t] = np.array(TH.handle_color(t, True))
out["col_key"] = np.array(TH.key_dot(False)[0]); out["col_key_sel"] = np.array(TH.key_dot(True)[0]); out["col_hi"] = np.array(TH.gizmo('gizmo_hi')); out["col_primary"] = np.array(TH.gizmo('gizmo_primary')); out["col_secondary"] = np.array(TH.gizmo('gizmo_secondary'))
out["col_handle_dot"] = np.array(TH.handle_dot(False)[0]); out["col_handle_dot_sel"] = np.array(TH.handle_dot(True)[0])
# (1) the Ball path with key points and handles; keys all selected
L, R, K, F = handles(spB)
out["p1_path"] = pts(spB); out["p1_L"], out["p1_R"], out["p1_K"], out["p1_F"] = L, R, K, F
out["p1_types"] = np.array([0] * len(F))
# (3) handle drag before / after on the Ball's bounce arc
ks = spec_keys(spB); f = ks[len(ks) // 2]
before = pts(spB); hm0 = E.handle_model_for(RT, spB, f); Lb, Rb = hm0["L"].copy(), hm0["R"].copy()
s = E.EditSession(RT.cache, spB, f, E.HANDLE_MOVE, RT.cfg, side='R')
T = hm0["R"] + np.array([0.0, 0.0, 0.0]); span = np.ptp(before, axis=0); ax = int(np.argmax(span)); ax2 = [i for i in np.argsort(-span)][1]
d = np.zeros(3); d[ax2] = 0.25 * span[ax2] + 0.05; d[ax] = -0.1 * span[ax]
s.update(np.asarray(hm0["R"] + d, np.float32), budget=1.0); RT.cache.fill_slice(1.0); RT.hmemo.clear()
after = pts(spB); hm1 = E.handle_model_for(RT, spB, f)
out.update(p3_before=before, p3_after=after, p3_key=hm0["key"], p3_R0=Rb, p3_L0=Lb, p3_R1=hm1["R"], p3_L1=hm1["L"], p3_frame=np.array([f]))
s.cancel(); RT.cache.fill_slice(1.0)
# (2) spacing slip on the hips: a 6-frame segment
t0, t1 = pick_segment(spH, 5, 1); fd = (t0 + t1) // 2
before = np.array([path_pos(spH, g) for g in range(t0, t1 + 1)])
fr_d, poly = dense_polyline(sc, spH, t0, t1, 0.05)
s = E.EditSession(RT.cache, spH, fd, E.SPACING_SLIP, RT.cfg)
s.update(fd + 0.22 * (t1 - t0), budget=1.0); RT.cache.fill_slice(1.0)
after = np.array([path_pos(spH, g) for g in range(t0, t1 + 1)])
out.update(p2_before=before, p2_after=after, p2_poly=poly, p2_frames=np.arange(t0, t1 + 1), p2_fd=np.array([fd]))
s.cancel(); RT.cache.fill_slice(1.0)
# (4) slide along the path
ks = spec_keys(spH); j = 3; f = ks[j]; p, n = ks[j - 1], ks[j + 1]
before = np.array([path_pos(spH, g) for g in range(p, n + 1)])
fr_d, poly = dense_polyline(sc, spH, p, n, 0.05)
s = E.EditSession(RT.cache, spH, f, E.KEY_SLIDE_PATH, RT.cfg)
f_frac = f + 0.4 * (n - f); s.update(f_frac, budget=1.0); RT.cache.fill_slice(1.0)
after = np.array([path_pos(spH, g) for g in range(p, n + 1)])
out.update(p4_before=before, p4_after=after, p4_poly=poly, p4_frames=np.arange(p, n + 1), p4_key=np.array([f]), p4_ffrac=np.array([f_frac]))
s.cancel(); RT.cache.fill_slice(1.0)
RT.cache.finish(); pg.enabled = False; MV.unregister()
os.makedirs(os.path.join(V1, "pictures"), exist_ok=True)
np.savez(os.path.join(V1, "pictures", "v2_data.npz"), **out)
print("saved", len(out))
