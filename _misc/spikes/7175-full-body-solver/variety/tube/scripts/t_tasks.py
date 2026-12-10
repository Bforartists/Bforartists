"""Posing tasks for tubes, tails and plain chains (2-5 drags each, pins placed between drags, one mid-drag pin), window call pattern, two hand-like routes (A smooth, B bulged and more jumps).
Every drag is measured on the evaluated rig at every shown frame. Coordinates of targets: R0 + Lc * (a ax0 + u up + s side), R0 = the root joint at the start of the task, ax0 = chain axis at rest,
up = the vertical part perpendicular to it, side = ax0 x up. 'rel' targets are relative to the dragged joint's present position.
usage: -- <subject> [tag=..] [only=G01,G02] [routes=A,B] [exact=1]"""
import sys, json, math, zlib, time
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/scripts"))
import tl, numpy as np
A = sys.argv[sys.argv.index("--") + 1:]; subj = A[0]; OPT = dict(a.split("=", 1) for a in A[1:] if "=" in a)
G = tl.init(subj, solver_kw=eval(OPT.get("skw", "{}")), map_extra=eval(OPT.get("mx", "None")), preset=OPT.get("preset", "puppet")); S = G["S"]; MM = G["MM"]; tag = OPT.get("tag", "base")
EXACT = OPT.get("exact", "1") != "0"; ONLY = OPT["only"].split(",") if "only" in OPT else None; ROUTES = OPT.get("routes", "A,B").split(",")
names = list(S.names)
body = [i for i in range(S.N) if not S.is_end[i]]
if subj == "SN":
    R_ = dict(root="s01", q1="s05", mid="s09", q3="s13", neck="s16", head="head", tip="jaw_up", jup="jaw_up.tip", jlow="jaw_low.tip")
elif subj == "C4":
    R_ = dict(root="root1", a1="A1", a2="A2", a3="A3", atip="A3.tip", b1="B1", b2="B2", b3="B3", btip="B3.tip", mid="A2", tip="A3.tip", q1="A1", q3="A3")
else:
    tipj = G["tips"][-1]; chain = [i for i in body if i == 0 or S.anc[tipj, i]]; n = len(chain)
    pick = lambda f: names[chain[min(n - 1, max(0, int(round(f * (n - 1)))))]]
    R_ = dict(root=names[0], q1=pick(0.25), mid=pick(0.5), q3=pick(0.75), tip=names[tipj])
JR = {k: S.idx[v] for k, v in R_.items()}
tl.reset(); P_ = tl.pos(); tipj = JR["tip"]
ax0 = tl.unit(P_[tipj] - P_[0]); Z = np.array([0, 0, 1.0])
up = tl.unit(Z - (Z @ ax0) * ax0) if abs(ax0 @ Z) < 0.9 else np.array([1.0, 0, 0]); side = np.cross(ax0, up)
Lc = float(sum(G["SEG0"][i] for i in range(S.N) if i != 0 and (i == tipj or S.anc[tipj, i])))
print("ROLES", R_, "Lc", Lc, "ax0", np.round(ax0, 2), "up", np.round(up, 2), "side", np.round(side, 2), flush=True)


def at(a, u, s): return lambda P, R0: R0 + Lc * (a * ax0 + u * up + s * side)
def rel(a, u, s, j=None): return lambda P, R0, j=j: P[j] + Lc * (a * ax0 + u * up + s * side)
def circ(c, r, n=10, revs=1.25, j=None):
    return [lambda P, R0, k=k: R0 + Lc * (c[0] * ax0 + (c[1] + r * math.cos(2 * math.pi * revs * (k + 1) / n)) * up + (c[2] + r * math.sin(2 * math.pi * revs * (k + 1) / n)) * side) for k in range(n)]


def D(j, to, pins=(), mid=None, locks=()): return dict(j=j, to=to, pins=list(pins), mid=mid, locks=list(locks))


TASKS = []
if subj not in ("SN", "C4"):
    TASKS = [
        ("G01 base pinned: tip arcs up, over the side, down", [D("tip", [at(0.55, 0.5, 0), at(0.45, 0.2, 0.55), at(0.7, -0.45, 0.2)], [("root", "both")])]),
        ("G02 base pinned: curl in toward the base, then back out", [D("tip", [at(0.35, 0.45, 0), at(0.12, 0.3, 0.15)], [("root", "loc")]), D("tip", [at(0.75, 0.25, -0.2)], [("root", "loc")])]),
        ("G03 curl, then pin the tip and move the root", [D("tip", [at(0.45, 0.35, 0.2)], [("root", "loc")]), D("root", [rel(0.0, 0.2, -0.1, 0)], [("tip", "loc")]), D("root", [rel(0.1, -0.1, 0.15, 0)], [("tip", "loc")])]),
        ("G04 both ends pinned: bow the middle", [D("tip", [at(0.7, 0.3, 0)], [("root", "loc")]), D("mid", [rel(0, 0.12, 0.12, JR["mid"])], [("root", "loc"), ("tip", "loc")]), D("mid", [rel(0, -0.10, -0.10, JR["mid"])], [("root", "loc"), ("tip", "loc")])]),
        ("G05 middle pinned: sweep the tip, then the root", [D("tip", [at(0.5, 0.4, 0.3)], [("root", "loc")]), D("tip", [at(0.6, -0.3, -0.3)], [("mid", "loc")]), D("root", [rel(-0.1, 0.2, 0.1, 0)], [("mid", "loc")])]),
        ("G06 nothing pinned: tip over, middle up, root across", [D("tip", [at(0.6, 0.6, 0.2)], []), D("mid", [rel(0, 0.3, 0, JR["mid"])], []), D("root", [rel(0.2, -0.2, 0.3, 0)], [])]),
        ("G07 reach past full length and back", [D("tip", [at(1.15, 0.8, 0), at(0.5, 0.3, 0)], [("root", "loc")])]),
        ("G08 pin switched in the middle of a drag", [D("tip", [at(0.55, 0.45, 0.15)], [("root", "loc")], mid=(0.5, "pin", "mid", "loc")), D("tip", [at(0.7, -0.3, -0.2)], [("root", "loc"), ("mid", "loc")], mid=(0.6, "unpin", "mid", "loc"))]),
        ("G09 S curve: pin both ends, push two joints alternately", [D("tip", [at(0.8, 0.2, 0)], [("root", "loc")]), D("q1", [rel(0, 0.15, 0.15, JR["q1"])], [("root", "loc"), ("tip", "loc")]), D("q3", [rel(0, -0.15, -0.15, JR["q3"])], [("root", "loc"), ("tip", "loc"), ("q1", "loc")])]),
        ("G10 swing the tip around a post (1.25 turns)", [D("tip", circ((0.6, 0.1, 0.0), 0.2), [("root", "both")])]),
    ]
elif subj == "SN":
    TASKS = [
        ("S01 tail pinned: the head draws an S", [D("tip", [at(0.8, 0.0, 0.3), at(0.7, 0.0, -0.3), at(0.8, 0.0, 0.25)], [("root", "loc")])]),
        ("S02 tail pinned: rear up like a cobra", [D("neck", [at(0.85, 0.3, 0)], [("root", "loc")]), D("tip", [at(0.8, 0.45, 0.0)], [("root", "loc")])]),
        ("S03 curl, then head pinned: drag the tail around", [D("tip", [at(0.55, 0.0, 0.45)], [("root", "loc")]), D("root", [rel(0.0, 0.0, -0.4, 0)], [("tip", "loc")]), D("root", [rel(0.35, 0.0, 0.0, 0)], [("tip", "loc")])]),
        ("S04 jaws: open, snap shut, tilt (head pinned)", [D("jup", [rel(0, 0.06, 0, S.idx["jaw_up.tip"])], [("head", "loc"), ("neck", "loc")]), D("jlow", [rel(0, -0.07, 0, S.idx["jaw_low.tip"])], [("head", "loc"), ("neck", "loc")]),
                                                           D("jup", [rel(0, -0.05, 0.03, S.idx["jaw_up.tip"])], [("head", "loc"), ("neck", "loc")])]),
        ("S05 middle pinned: swing the head, then the tail", [D("tip", [at(0.7, 0.0, 0.4)], [("root", "loc")]), D("tip", [at(0.8, 0.2, -0.3)], [("mid", "loc")]), D("root", [rel(-0.1, 0.0, 0.25, 0)], [("mid", "loc")])]),
        ("S06 both ends pinned: push the middle out", [D("tip", [at(0.8, 0.0, 0.2)], [("root", "loc")]), D("mid", [rel(0, 0.12, 0.12, JR["mid"])], [("root", "loc"), ("tip", "loc")]), D("mid", [rel(0, -0.0, -0.2, JR["mid"])], [("root", "loc"), ("tip", "loc")])]),
        ("S07 nothing pinned: head forward, middle up, tail across", [D("tip", [at(1.1, 0.1, 0.1)], []), D("mid", [rel(0, 0.25, 0, JR["mid"])], []), D("root", [rel(0.2, 0, 0.3, 0)], [])]),
        ("S08 coil: head circles inward, tail pinned", [D("tip", [lambda P, R0, k=k: R0 + Lc * ((0.7 - 0.5 * (k + 1) / 24) * ax0 + (0.05 + 0.3 * (k + 1) / 24) * (math.cos(2 * math.pi * 1.5 * (k + 1) / 24) * up + math.sin(2 * math.pi * 1.5 * (k + 1) / 24) * side)) for k in range(24)], [("root", "loc")])]),
        ("S09 reach past full length and back", [D("tip", [at(1.2, 0.6, 0), at(0.5, 0.2, 0.1)], [("root", "loc")])]),
        ("S10 pin switched in the middle of a drag", [D("tip", [at(0.6, 0.0, 0.35)], [("root", "loc")], mid=(0.5, "pin", "mid", "loc")), D("tip", [at(0.75, 0.0, -0.25)], [("root", "loc"), ("mid", "loc")], mid=(0.6, "unpin", "mid", "loc"))]),
        ("S11 jaws with the body free: open the upper jaw, nothing pinned", [D("jup", [rel(0, 0.1, 0, S.idx["jaw_up.tip"])], [])]),
    ]
else:   # C4 Y
    TASKS = [
        ("Y01 root pinned: limb A tip arcs up and over", [D("atip", [at(0.6, 0.6, 0), at(0.4, 0.4, 0.5)], [("root", "loc")])]),
        ("Y02 root pinned: limb B tip, the same moves (trunk vs limb)", [D("btip", [at(0.6, 0.6, 0), at(0.4, 0.4, 0.5)], [("root", "loc")])]),
        ("Y03 B tip pinned: drag limb A tip", [D("atip", [rel(0.1, 0.25, 0.2, S.idx["A3.tip"]), rel(0.0, -0.2, -0.1, S.idx["A3.tip"])], [("btip", "loc")])]),
        ("Y04 A tip pinned: drag limb B tip", [D("btip", [rel(0.1, 0.25, 0.2, S.idx["B3.tip"]), rel(0.0, -0.2, -0.1, S.idx["B3.tip"])], [("atip", "loc")])]),
        ("Y05 both limb tips pinned: drag the root", [D("root", [rel(0.0, -0.15, 0.0, 0), rel(0.1, 0.0, 0.15, 0)], [("atip", "loc"), ("btip", "loc")])]),
        ("Y06 nothing pinned: limb A tip, then limb B tip, then root", [D("atip", [rel(0.1, 0.35, 0.2, S.idx["A3.tip"])], []), D("btip", [rel(-0.1, 0.35, -0.2, S.idx["B3.tip"])], []), D("root", [rel(0.2, 0, 0.2, 0)], [])]),
        ("Y07 limb A pinned: limb B tip loops, then middle joint B2", [D("btip", [rel(0.3, 0.3, 0.3, S.idx["B3.tip"])], [("atip", "loc"), ("a2", "loc")]), D("b2", [rel(0.0, 0.15, 0.1, S.idx["B2"])], [("atip", "loc"), ("a2", "loc")])]),
        ("Y08 reach past full length (limb A) and back", [D("atip", [at(1.4, 1.2, 0), at(0.5, 0.5, 0)], [("root", "loc")])]),
    ]
TASKS = [t for t in TASKS if ONLY is None or any(t[0].startswith(o) for o in ONLY)]
RES = dict(subject=subj, roles=R_, Lc=Lc, preset=G["preset"], solver_kw=G["solver_kw"], tasks=[]); CAPS = {}


def role_j(r): return JR[r] if r in JR else S.idx[r]


for ti, (tname, drags) in enumerate(TASKS):
    for rt in ROUTES:
        tl.reset(); X0 = tl.mesh_world(); Pstart = tl.pos().copy(); R0 = Pstart[0].copy(); out = []; t0 = time.time(); pin_pts_last = []; tgt_last = None
        for di, dg in enumerate(drags):
            rng = np.random.default_rng(1000 * ti + 10 * di + (0 if rt == "A" else 5))
            dj = role_j(dg["j"]); P = tl.pos(); a = P[dj]
            wps = [f(P, R0) for f in dg["to"]]; tgt_last = wps[-1]
            bulge = 0.0 if rt == "A" else float(rng.choice([-1, 1]) * rng.uniform(0.15, 0.3))
            ev = tl.hand_events(a, wps, rng, bulge=bulge, jump_p=(0.35 if rt == "A" else 0.5))
            pins = [dict(joint=tl.jn(role_j(r)), kind=k) for r, k in dg["pins"]]; mid = None; pj = [role_j(r) for r, k in dg["pins"]]
            if dg["mid"]:
                fr_, what, rr, kd = dg["mid"]; mvk = [k for k, e in enumerate(ev) if e[0] == "mv"]; kk = mvk[int(fr_ * len(mvk))]; jj = tl.jn(role_j(rr)); pj.append(role_j(rr))
                if what == "pin": mid = {kk: (lambda s, jj=jj, kd=kd: s.set_pin(jj, kd))}
                else: mid = {kk: (lambda s, jj=jj: s.clear_pin(jj))}
            pin_pts_last = [P[j].copy() for j in pj]
            rec = tl.run_drag(dj, ev, pins=pins, locks=dg["locks"], mid=mid, exact=EXACT, cap_ms=250.0)
            sm = tl.summarize(rec, pj); sm["drag"] = di; sm["target"] = (np.asarray(wps[-1]) / MM).round(1).tolist(); sm["pins"] = [p["joint"] + ":" + p["kind"] for p in pins]; sm["mid"] = dg["mid"]
            bend, tw, rv = tl.bend_twist(); sm["bend_total_end"] = round(float(bend.sum()), 1); sm["bend_max_share_end"] = round(float(bend.max() / max(bend.sum(), 1e-9)), 3)
            sm["twist_local_max_end"] = round(float(np.abs(tw).max()), 2)
            out.append(sm)
            print("DRAG", tname.split()[0], rt, di, json.dumps({k: v for k, v in sm.items() if k not in ("P1", "target", "pop_list", "stills", "pins", "mid", "release_info", "shown_vs_exact", "write_rounds", "rig_vs_solver_gap_mm", "unfollowed", "lag_ms")}), flush=True)
            print("   lag", json.dumps(sm["lag_ms"]), "rounds", sm["write_rounds"], "gap", sm["rig_vs_solver_gap_mm"], "vs_exact", sm["shown_vs_exact"], "unfollowed", sm["unfollowed"], flush=True)
            if sm["pop_list"]: print("  POPS", json.dumps(sm["pop_list"][:5]), flush=True)
        RES["tasks"].append(dict(task=tname, route=rt, drags=out, seconds=round(time.time() - t0, 1)))
        c = dict(X0=X0, X1=tl.mesh_world(), P0=Pstart / MM / 1000.0, P1=tl.pos() / MM / 1000.0, target=np.asarray(tgt_last) / MM / 1000.0)
        if pin_pts_last: c["pins"] = np.array(pin_pts_last) / MM / 1000.0
        CAPS["%s_%s" % (tname.split()[0], rt)] = c
tl.jd(tl.V + "results/tasks_%s_%s.json" % (subj, tag), RES)
tl.save_caps(tl.V + "results/caps_%s_%s.npz" % (subj, tag), CAPS)
print("DONE")
