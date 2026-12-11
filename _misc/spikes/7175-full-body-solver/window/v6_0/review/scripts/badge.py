"""REVIEW v6.0 item 7: can the click badges be reached? A camera stand-in (orthographic, character 700 px high, front and 28 deg yaw), the window's hover rule replayed
(PUPPET_OT_hover.invoke: joint dot within DOT_PX*s with Drag by surface on, else the skin under the mouse, else the nearest joint within HOVER_PX) at the centre of every badge
of the hovered joint (PW.badge_rects, UI scale 1 and 1.5). A badge works only if the hover is still that joint when the mouse is on it. -- <plain|tentacle> <out>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv, json, math, numpy as np, bpy
A = sys.argv[sys.argv.index("--") + 1:]; KIND, OUT = A[0], A[1]; GRACE = "grace" in A
G = rv.init(KIND, OUT); C, R, S, PW = G["C"], G["R"], G["S"], G["PW"]
P = C.joint_positions(); up = np.array(R.up, float); fwd = np.array(R.fwd, float)
targets = [n for n in S.names if n.split(":")[-1] in ("LeftHand", "RightHand", "LeftFoot", "RightFoot", "Head")] if KIND == "plain" else ["t12.tip", "t09", "t06"]
H = float((P @ up).max() - (P @ up).min()); k = 700.0 / max(H, 1e-6); RES = dict(kind=KIND, height_px=700, rows=[])
for yaw in (0.0, 28.0):
    y = math.radians(yaw); lat = np.cross(up, fwd); vdir = -(fwd * math.cos(y) + lat * math.sin(y)); xax = np.cross(vdir, up); xax /= np.linalg.norm(xax); c0 = P.mean(0)
    def to2(p): return (float((p - c0) @ xax) * k + 600.0, float((p - c0) @ up) * k + 450.0)
    def ray(mx, my): o = c0 + xax * ((mx - 600.0) / k) + up * ((my - 450.0) / k) - vdir * 5.0 * H; return o, vdir
    scr = [to2(p) for p in P]
    def pick(mx, my, rad):
        best, bd = None, rad
        for j, (x, y_) in enumerate(scr):
            d = math.hypot(x - mx, y_ - my)
            if d < bd: best, bd = j, d
        return best
    def hover(mx, my, s, cur=None):
        if GRACE and cur is not None:   # the patched rule (code_patch puppet_window.py, RV60 finding 11): on the row of the hovered joint, the hover stays
            x0, y0 = scr[S.idx[cur]]
            if PW.in_grace(mx, my, x0, y0, s): return cur, None
        j = pick(mx, my, PW.DOT_PX * s); sec = None
        if j is None:
            o, v = ray(mx, my); hit = C.skin_ray(np.array(o), np.array(v)); sec = hit["joint"] if hit is not None else None
            if sec is None: j = pick(mx, my, PW.HOVER_PX)
        return (S.names[j] if j is not None else None), sec
    for s in (1.0, 1.5):
        for jn in targets:
            x, y_ = scr[S.idx[jn]]; ok = []
            for w, cx, cy, h in PW.badge_rects(x, y_, s):
                hv, sec = hover(cx, cy, s, cur=jn); hit_ok = PW.badge_at(cx, cy, x, y_, s) == w
                ok.append(dict(badge=w, hover=(hv.split(":")[-1] if hv else None), section=(S.names[sec].split(":")[-1] if sec is not None else None), works=bool(hv == jn and hit_ok)))
            other = [n for n in S.names if n != jn and any(abs(scr[S.idx[n]][0] - cx) <= h and abs(scr[S.idx[n]][1] - cy) <= h for _, cx, cy, h in PW.badge_rects(x, y_, s))]
            RES["rows"].append(dict(yaw=yaw, scale=s, joint=jn.split(":")[-1], works=sum(b["works"] for b in ok), of=len(ok), badges=ok, joints_under_row=[o.split(":")[-1] for o in other]))
            rv.log("BADGE", yaw, s, jn, sum(b["works"] for b in ok), [(b["badge"], b["hover"], b["section"]) for b in ok])
rv.dumpj("badge_%s%s.json" % (KIND, "_grace" if GRACE else ""), RES)
