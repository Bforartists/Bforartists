# exec'd by drawv.py (REVIEW pictures). Reads review/out/*.npz and *.json, writes review/pictures/rv_*.png
import json as _j
O = V + "out/"
def has(w): return w in which or "all" in which
def q2row(s, v, r, th):
    rr = _j.load(open(O + "q2_%s_a.json" % s))["rows"]
    return [x for x in rr if x["variant"].startswith(v + "_") and abs(x["r"] - r) < 1e-6 and x["deg"] == th][0]
if has("bell"):
    z = load("caps_q2_T12_a.npz"); cols = []
    for v, lab in (("v0", "default (puppet preset)"), ("v1", "mass springs off (spring 0)"), ("v2", "root in the 30 group"), ("v3", "root in the 30 group + springs off")):
        x = q2row("T12", v, 0.5, 90)
        cols.append(cap(z, "%s_0.5_90" % v, lab, "bend per joint (deg):\n%s\nmiss %.1f mm, largest joint share %.2f" % (" ".join("%.0f" % b for b in x["bend"]), x["miss_mm"], x["max_share"])))
    sheet("rv_1_bell_cause.png", "Review 1: the bell bend comes from the mass springs, not from the stiff root (tentacle, tip to 0.5 L at 90 deg, root pinned)", cols,
          "ghost = straight start, solid = end after the real write-back, red ring = pinned root, yellow x = mouse target. Script q2_bell.py, out/q2_T12_a.json.", views=("front", "top"))
if has("reach"):
    cols = []
    for s, v, lab in (("C1", "v0", "3-bone arm, default"), ("C1", "v2", "3-bone arm, root in the 30 group"), ("T12", "v0", "tentacle, default"), ("T12", "v2", "tentacle, root in the 30 group")):
        z = load("caps_q2_%s_a.npz" % s); x = q2row(s, v, 1.5, 90)
        cols.append(cap(z, "%s_1.5_90" % v, lab, "mouse 1.5 L away at 90 deg, root pinned\ntip reaches %.2f L, points %.0f deg off the mouse\nroot joint turns %.0f deg" % (x["reach_L"], x["dir_err_deg"], x["root_bend"])))
    sheet("rv_2_wide_angle_reach.png", "Review 2: wide-angle reach is limited by the root joint's stiffness (300 against 30)", cols,
          "ghost = straight start, solid = end, red ring = pinned root, yellow x = mouse target (far away, off the picture when it does not fit). Script q2_bell.py.", views=("front", "top"), common=False)
if has("share"):
    cols = []
    for s, t, k, lab in (("T12", "base", "U03_A", "tentacle, default map"), ("T12", "sw1", "U03_A", "tentacle, share group, share_w 1"), ("T12", "sw3", "U03_A", "tentacle, share group, share_w 3"), ("C2", "sw3", "U05_A", "tail, share group, share_w 3 (U05)")):
        z = load("caps_rv_%s_blind_%s.npz" % (s, t)); r = _j.load(open(O + "rv_%s_blind_%s.json" % (s, t)))
        tk = [x for x in r["tests"]["blind"] if x["task"].startswith(k[:3]) and x["route"] == "A"][0]
        cols.append(cap(z, k, lab, "%s\nmiss per drag (mm): %s\npops in reach %d, out of reach %d" % (tk["task"][:44], " / ".join("%.0f" % d["miss_release_mm"] for d in tk["drags"]), sum(d["pops_in_reach"] for d in tk["drags"]), sum(d["pops_out"] for d in tk["drags"]))))
    sheet("rv_3_share_map_blind.png", "Review 3: the 'tentacle' share-group map on blind tasks: even bend, but the dragged joint does not get there", cols,
          "U03: the 3/4 joint circles a post with the base pinned, then the tip curls in. ghost = start, solid = end, red ring = pins, yellow x = last mouse target. Script rv.py blind.", views=("front", "top"), common=False)
if has("buckle"):
    z = load("caps_rv_SN_buckle2_base.npz"); r = _j.load(open(O + "rv_SN_buckle2_base.json"))["tests"]["buckle2"]
    cols = [cap(z, "buckle_none", "tail dragged straight to B", "solver cost %.3f (S shape)" % r["session_cost"]["none"]),
            cap(z, "buckle_side+", "same B, via a side detour", "solver cost %.3f (C bow), %s mm away" % (r["session_cost"]["side+"], r["shapes_apart_mm"]["side+"]))]
    sheet("rv_4_snake_two_shapes.png", "Review 4: snake, head pinned, tail pushed toward it: two shapes, and the direct drag ends in the WORSE one", cols,
          "Not mirror images: re-solving from each shape stays there; a solve from the press pose gives the S again (out/rv_SN_buckle2_base.json).", views=("side", "top"), size=(11, 8.5), common=False)
