"""RV66 reviewer (item C): per sweep run: largest one-step move (mm) of head / hands / hips / chest after the sweep starts, overall and in the band strength >= 0.9; slip, pops, limit excess.
usage: python sweep_an2.py <label> [<label> ...]   (review/out/rl/<label>/r_<rig>_v53_<rig>.json)"""
import json, sys, numpy as np
for rg in ("plain", "rigify"):
    print("==", rg)
    for l in sys.argv[1:]:
        try: r = json.load(open("out/rl/%s/r_%s_v53_%s.json" % (l, rg, rg)))["sweep"][0]
        except Exception as e: print("  %-34s missing %r" % (l, e)); continue
        ek = np.array(r["ev_k"]); i0 = int(np.searchsorted(ek, r["frm"])); s = np.array([0.0] + r["s_at"])   # s per pose (pose 0 = press)
        out = []
        for k in ("HeadTop", "RightHandTip", "Hips", "Spine2"):
            p = np.array(r["pos"][k]); st = np.linalg.norm(p[1:] - p[:-1], axis=1)   # st[i] = move into pose i+1
            sa = st[i0:]; band = [st[i] for i in range(i0, len(st)) if i + 1 < len(s) and (s[i + 1] >= 0.9 or s[i] >= 0.9)]
            out.append("%s %5.1f/%5.1f" % (k[:5], sa.max() if sa.size else 0.0, max(band) if band else 0.0))
        print("  %-34s step max all/s>=0.9: %s | slip %.2f pops %d popmax %.0f limx %.1f level calls %d" % (l, " ".join(out), r["slip_max"], r["pops"], r["pop_max"], r["limx_max"], r["k1_calls"]))
