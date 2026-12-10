"""Comparison sheets of the approaches (S1..S8, N...), sensitivity sheets, lock sheets. Plain Python. usage: python rv_sheets.py [form]"""
import sys, os, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import matplotlib.pyplot as plt
import rv_core as C
from rv_draw import Drawer, legend_axis, save, NICE

form = sys.argv[1] if len(sys.argv) > 1 else "lim"
DR = Drawer(form); B = DR.B; S = B.S; ix = B.ix
SIZES = {}
ORIENT_SET = {"Hips", "Head", "LeftHand", "RightHand", "LeftFoot", "RightFoot", "Spine2", "Neck"}


def load(appr):
    d = json.load(open(C.RW + "out/cmp_%s_%s.json" % (form, appr))); a = np.load(C.RW + "out/cmp_%s_%s.npz" % (form, appr))
    return d["records"], a


def pins_markers(parts, orient):
    out = []
    for pid in parts:
        js = C.PARTS[pid]; j0 = ix[C.mx(js[0])]
        kind = "both" if (pid in C.ORIENT_J and C.ORIENT_J[pid] in orient) else "loc"
        out.append((j0, kind))
    return out


def bounds(cols, view):
    pts = []
    for c in cols:
        for P, W in ((c["P0"], c["W0"]), (c["P1"], c["W1"])):
            ps = type("p", (), {})(); ps.P = P; ps.W = W
            xy, _ = DR.proj(B.skin(ps), view); pts.append(xy)
        xy, _ = DR.proj(np.asarray(c["target"])[None], view) if c.get("target") is not None else (np.zeros((0, 2)), None); pts.append(xy)
    a = np.concatenate(pts); lo = a.min(0) - 0.06; hi = a.max(0) + 0.06
    return (lo[0], hi[0]), (lo[1], hi[1])


def sheet(name, title, cols, foot=None):
    n = len(cols)
    lf = bounds(cols, "front"); ls = bounds(cols, "side")
    wf = lf[0][1] - lf[0][0]; hf = lf[1][1] - lf[1][0]; ws = ls[0][1] - ls[0][0]; hs = ls[1][1] - ls[1][0]
    colw = 16.0 / n
    h_front = colw * hf / wf; h_side = colw * hs / ws
    h_front = min(h_front, 5.2); h_side = min(h_side, 5.2)
    H = 0.55 + h_front + h_side + 1.05 + 0.55
    fig = plt.figure(figsize=(16, H))
    fig.text(0.5, 1 - 0.28 / H, title, ha="center", va="center", fontsize=12.5, weight="bold")
    for i, c in enumerate(cols):
        x0 = i / n
        axf = fig.add_axes([x0 + 0.004, 1 - (0.55 + h_front) / H, 1 / n - 0.008, h_front / H])
        axs = fig.add_axes([x0 + 0.004, 1 - (0.55 + h_front + h_side) / H, 1 / n - 0.008, h_side / H])
        for ax, view, lim in ((axf, "front", lf), (axs, "side", ls)):
            DR.panel(ax, c["P0"], c["W0"], c["P1"], c["W1"], view, dj=c.get("dj"), target=c.get("target"), pins=c.get("pins", ()), locks=c.get("locks", ()),
                     frozen=c.get("frozen", ()), lims=lim)
        axf.set_title(c["label"], fontsize=10.5, pad=3)
        axs.text(0.98, 0.02, "side", transform=axs.transAxes, fontsize=7.5, color="#888888", ha="right", va="bottom")
        axf.text(0.98, 0.02, "front", transform=axf.transAxes, fontsize=7.5, color="#888888", ha="right", va="bottom")
        fig.text(x0 + 0.5 / n, 1 - (0.62 + h_front + h_side) / H, c["caption"], ha="center", va="top", fontsize=8.8, family="DejaVu Sans Mono", linespacing=1.25)
    lax = fig.add_axes([0.0, 0.0, 1.0, 0.5 / H]); legend_axis(lax)
    if foot: fig.text(0.5, 0.52 / H, foot, ha="center", va="bottom", fontsize=8.5, color="#444444")
    SIZES[name] = save(fig, name)
    print(name, SIZES[name], flush=True)


def caption(r, extra=""):
    m = r["move"]; s = "miss %.0f mm\nhead %.0f  chest %.0f\nhips %.0f  other hand %.0f\nfeet %.0f/%.0f" % (r["miss_mm"], m["head"], m["chest"], m["hips"], m["handL"] if r["drag"] != "LeftHand.tip" else m["handR"], m["footL"], m["footR"])
    return s + extra


def main():
    global DATA
    APPR = ["D", "X", "IP3", "WD30", "H", "Fx1", "HFx1"]
    DATA = {a: load(a) for a in APPR + ["Xh", "X2", "Fx0.3", "Fx3"]}


    def col(appr, scen, label, lab=None):
        recs, a = DATA[appr]
        k = [i for i, r in enumerate(recs) if r["scen"] == scen and r["label"] == label][0]; r = recs[k]
        pj = [int(j) for j in a["pin_j"][k] if j >= 0]
        c = dict(P0=a["P0"][k], W0=a["W0"][k], P1=a["P1"][k], W1=a["W1"][k], dj=ix[C.mx(r["drag"])], target=a["target"][k],
                 pins=pins_markers(r["parts"], r["orient"]), label=lab or NICE.get(appr, appr), caption=caption(r))
        return c, r


    def scen_sheet(scen, label, title, appr=APPR, name=None, foot=None):
        cols = [col(a, scen, label)[0] for a in appr]
        sheet(name or ("CMP_%s.png" % scen), title, cols, foot)


    FOOT = "kit default = kit press_e.   tester X = world position springs by tiers (tester's copy).   inertia joint prior = kit stiffness table from subtree inertia.   weighted DLS = step damping by inertia.\nhierarchy order = limbs first, trunk only if needed.   mass springs = world springs by body mass, the dragged limb free.   hierarchy + mass springs = both.   Numbers: mm moved."
    scen_sheet("S1", "up300+fwd300", "S1  hips pinned, right hand pulled up 300 and forward 300 mm (beyond arm reach)", foot=FOOT)
    scen_sheet("S2", "up300+fwd300", "S2  hips and head pinned, right hand pulled up 300 and forward 300 mm", foot=FOOT)
    scen_sheet("S3", "arc6", "S3  both shoulders pinned, right hand swept (target 6 of 8: up and forward)", foot=FOOT)
    # S4: the target where the kit default moves the head most
    recs, _ = DATA["D"]; s4 = max([r for r in recs if r["scen"] == "S4"], key=lambda r: r["move"]["head"])["label"]
    scen_sheet("S4", s4, "S4  right elbow pinned, hand placed around it (%s: the kit default's worst)" % s4, foot=FOOT)
    scen_sheet("S5", "hips down120", "S5  hands and feet pinned, hips dragged down 120 mm (weight shift)", foot=FOOT)
    scen_sheet("S6", "out212+up212+fwd300", "S6  nothing pinned, right hand pulled out 212, up 212, forward 300 mm", foot=FOOT)
    scen_sheet("S7", "up250+fwd400", "S7  left foot pinned, right foot pulled up 250 and forward 400 mm", foot=FOOT)
    scen_sheet("N1", "reach low+in", "N1 (new)  feet pinned, right hand to knee height in front", foot=FOOT)
    scen_sheet("N9", "L hand to R knee", "N9 (new)  feet pinned, left hand across to the right knee", foot=FOOT)
    scen_sheet("N10", "hips down300", "N10 (new)  nothing pinned, hips dragged down 300 mm", foot=FOOT)
    scen_sheet("N5", "kick fwd300+up300", "N5 (new)  nothing pinned, left foot kicked forward 300, up 300 mm", foot=FOOT)

    # S8: ghost = rest pose before step 1, solid = after the last step
    cols = []
    for a_ in APPR:
        recs, a = DATA[a_]; ks = [i for i, r in enumerate(recs) if r["scen"] == "S8"]
        k0, k1 = ks[0], ks[-1]
        worst = dict(miss=max(recs[k]["miss_mm"] for k in ks), head=max(recs[k]["move"]["head"] for k in ks), hand=max(recs[k]["move"]["handL"] for k in ks), feet=max(max(recs[k]["move"]["footL"], recs[k]["move"]["footR"]) for k in ks))
        cols.append(dict(P0=a["P0"][k0], W0=a["W0"][k0], P1=a["P1"][k1], W1=a["W1"][k1], label=NICE.get(a_, a_),
                         pins=pins_markers(recs[k1]["parts"], []), dj=ix[C.mx("RightHand.tip")], target=a["target"][k1],
                         caption="worst of 6 drags:\nmiss %.0f  head %.0f\nother hand %.0f\nfeet %.0f" % (worst["miss"], worst["head"], worst["hand"], worst["feet"])))
    sheet("CMP_S8.png", "S8  sequence: big pull, then shoulders pinned and 3 sweeps, then elbow pinned and 2 placements (ghost = start, solid = end)", cols, FOOT)

    # sensitivity: tester X at half / x1 / double, mass springs at 0.3 / 1 / 3
    SENS = ["Xh", "X", "X2", "Fx0.3", "Fx1", "Fx3"]
    SL = {"Xh": "tester X, half", "X": "tester X", "X2": "tester X, double", "Fx0.3": "mass springs 0.3", "Fx1": "mass springs 1", "Fx3": "mass springs 3"}
    for sc_, lab_, t_ in (("S5", "hips down120", "S5 hands and feet pinned, hips down 120 mm"), ("S6", "up300+fwd300", "S6 nothing pinned, hand up 300 + forward 300 mm"),
                          ("N7", "hips back150", "N7 (new) feet and right hand pinned, hips back 150 mm"), ("N1", "reach low+in", "N1 (new) feet pinned, hand to knee height")):
        sheet("SENS_%s.png" % sc_, "Spring strength: " + t_, [col(a_, sc_, lab_, SL[a_])[0] for a_ in SENS])
    json.dump(SIZES, open(C.RW + "out/picture_sizes_%s.json" % form, "w"), indent=1)


if __name__ == "__main__":
    main()