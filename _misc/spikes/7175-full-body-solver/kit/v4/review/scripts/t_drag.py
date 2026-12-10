"""Real drags (20 moves, write every move, release) of hand, hips, chest and foot from every review start (static), feet pinned
(the dragged foot released). Measured on the rig against the rig's joint at press plus the drag. The rig's joints after each drag are stored so that
versions can be compared joint by joint."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *
import starts as ST

F, U = R.fwd, R.up
DRAGS = dict(hand_L=(J["hand_L"], (0.07 * F + 0.03 * U) * H), hips=(J["hips"], (-0.05 * U + 0.015 * F) * H),
             chest=(J["spine3"], (0.05 * F - 0.01 * U) * H), foot_L=(J["foot_L"], (0.04 * U + 0.04 * F) * H))
rows = []; finals = {}
args = sys.argv[sys.argv.index("--") + 1:]
names = args[0].split(",") if args and args[0] != "all" else list(ST.STATIC)
for name in names:
    for role, (g, disp) in DRAGS.items():
        ST.apply_static(name); cl = clamp_deg()
        lag = []
        def tr(sess, tgt):
            P, _ = joints(); lag.append(float(np.linalg.norm(P[g] - (P0g + (tgt - sess.pose0.P[g]))) * 1e3))
        P0g = joints()[0][g].copy()
        off0 = None
        r = drag_measure(g, disp, pinned=pins_for(g), trace=tr)
        if VER != "v3":
            pass
        r.update(start=name, role=role, clamp_deg=cl[0], clamp_joint=cl[1], lag_mm_max=max(lag), lag_mm_last=lag[-1])
        rows.append(r); finals["%s|%s" % (name, role)] = joints()[0].tolist()
        log("DRAG %-17s %-6s clamp %6.1f | miss %7.2f mm (puppet %6.2f) | pinned moved %7.2f mm, turned %6.2f deg | rig vs puppet change %7.2f mm (%s) | lag max %6.2f, last move %6.2f | mesh %.1f" % (
            name, role, cl[0], r["miss_mm"], r["puppet_miss_mm"], r["pinned_moved_mm"], r["pinned_turn_deg"], r["rig_vs_puppet_change_mm"], r["rig_vs_puppet_joint"], max(lag), lag[-1], r["mesh_moved_mm"]))
dump("drag_%s_%s.json" % ("all" if not args or args[0] == "all" else "sel", VERD), dict(rows=rows, finals=finals, names=S.names))
