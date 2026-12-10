"""Review test 1: drag fit with targets a user would try. usage: -- <A|C1|C2> <variant> <pins: feet|gen|none|base>
Every drag starts from the rest pose (zeroed channels) or from a user-made start, reads the pose from the rig, drags, releases, measures on the rig."""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/review/scripts"))
from variants import *
S_, V_, PIN = args()[:3]
f = prep(V_)
R, m = build("%s_%s" % (S_, V_), merged=(V_ != "strict"))
S = R.S; ix = S.idx
SH = np.array([0.195, 0.0, 1.415]); L = 0.5908                 # A: left shoulder joint (LeftArm head) and arm reach to the hand tip, base space
def unit(v): v = np.asarray(v, float); return v / np.linalg.norm(v)
if S_ == "A":
    dj = ix[AJ("LeftHand") + ".tip"]
    T = [("far side: right hip front", (-0.15, -0.15, 0.95), ()),
         ("far side: right shoulder", (-0.20, -0.12, 1.42), ()),
         ("far side: 0.45 m right of centre", (-0.45, -0.20, 1.30), ()),
         ("full reach forward 97%", SH + 0.97 * L * unit((0, -1, 0)), ()),
         ("full reach up 99%", SH + 0.99 * L * unit((0, 0, 1)), ()),
         ("full reach out-down 100%", SH + 1.00 * L * unit((1, 0, -1)), ()),
         ("beyond reach forward 110%", SH + 1.10 * L * unit((0, -1, 0)), ()),
         ("behind lower back", (0.0, 0.20, 1.05), ((0.45, 0.15, 1.10),)),
         ("behind head", (0.0, 0.15, 1.72), ((0.35, 0.10, 1.75),)),
         ("floor in front", (0.20, -0.30, 0.10), ()),
         ("own left knee", (0.15, -0.10, 0.50), ()),
         ("over the head to the right", (-0.10, -0.05, 1.95), ()),
         ("hand to mouth", (0.0, -0.13, 1.65), ()),
         ("hand on hip", (0.17, -0.03, 1.00), ())]
    if PIN == "feet":
        for k, v in FEET.items(): R.map["pins"]["parts"][k] = list(v)
        R.map["pins"]["orient"] = list(FEET_ORIENT); pinned = ["footL", "footR"]
    elif PIN == "gen": pinned = ["pin:" + AJ("LeftToe_End"), "pin:" + AJ("RightToe_End")]     # the generated parts, no hand input
    else: pinned = []
    watch = {"feet": [ix[j] for j in FOOT_JOINTS], "hips": [ix[AJ("Hips")]], "head": [ix[AJ("Head")]],
             "not left arm": [i for i, n in enumerate(S.names) if n not in LARM]}
elif S_ == "C1":
    dj = ix["hand.tip"]; B0 = np.array([0, 0, 1.4]); Lc = 0.70
    T = [("full reach up 98%", B0 + 0.98 * Lc * unit((0, 0, 1)), ()),
         ("full reach forward 100%", B0 + 1.0 * Lc * unit((0, -1, 0)), ()),
         ("full reach down-out 99%", B0 + 0.99 * Lc * unit((1, 0, -1)), ()),
         ("beyond reach 105% at 45 deg", B0 + 1.05 * Lc * unit((1, -1, 0)), ()),
         ("behind the base (swing 180 deg)", B0 + 0.9 * Lc * unit((-1, 0, 0)), (B0 + 0.9 * Lc * unit((0, -1, 0)),)),
         ("fold back next to the base", B0 + np.array([0.08, -0.05, 0.0]), ()),
         ("inward along the axis 70%", B0 + 0.7 * Lc * unit((1, 0, 0)), ()),
         ("inward 2 deg off the axis 70%", B0 + 0.7 * Lc * unit((1, math.tan(math.radians(2)), 0)), ())]
    pinned = ["base"] if PIN in ("base", "feet") else []
    R.map["pins"]["parts"]["base"] = ["upper"]
    watch = {"base": [ix["upper"]]}
elif S_ == "C2":
    dj = ix["tail6.tip"]; B0 = np.array([0, 0, 1.0]); Lc = 0.90
    T = [("curl the tip next to the base", B0 + np.array([0.0, 0.05, 0.15]), (B0 + np.array([0, 0.5, 0.4]),)),
         ("full reach up 99%", B0 + 0.99 * Lc * unit((0, 0.5, 0.866)), ()),
         ("full reach sideways 100%", B0 + 1.0 * Lc * unit((1, 0, 0)), ()),
         ("behind the base (swing 180 deg)", B0 + 0.8 * Lc * unit((0, -1, 0)), (B0 + 0.8 * Lc * unit((1, 0, 0)),)),
         ("straight down", B0 + np.array([0, 0.2, -0.6]), ()),
         ("S-curve point off to the side", B0 + np.array([0.3, 0.5, 0.25]), ())]
    pinned = ["base"] if PIN in ("base", "feet") else []
    R.map["pins"]["parts"]["base"] = ["tail1"]
    watch = {"base": [ix["tail1"]]}
if len(args()) > 3 and args()[3] == "tester12":
    # the tester's own target generator (seed 11, 25..92 % of reach from the mount, random direction), only to measure what the tester did not
    mnt = {"A": AJ("LeftArm"), "C1": "upper", "C2": "tail1"}[S_]
    Lm = chain_len(R, mnt, S.names[dj]) / (world_scale(R) * f)
    rng = np.random.default_rng(11); T = []
    Pm = (S.P0[ix[mnt]] - np.array(R.ob.matrix_world)[:3, 3]) / (world_scale(R) * f)
    for i in range(12):
        d = rng.normal(size=3); d /= np.linalg.norm(d); T.append(("tester-style %d" % i, Pm + d * Lm * float(rng.uniform(0.25, 0.92)), ()))
    V_ = V_ + "-tester12"
if "rules" in args() and S_ == "A":
    # hand-typed body rules copied from the reviewed Auto-Rig Pro map of the earlier round (stiffness, hips orientation hold, spine share).
    # Not generated from bones: used only to show what the generated description lacks.
    R.map["solver"] = dict(hold_orientation=[AJ("Hips")], hold_w=300.0, hold_when_dragged=False, share_groups=[[AJ("Spine"), AJ("Spine1"), AJ("Spine2")]], share_w=300.0,
                           stiffness={AJ("Hips"): 20.0, AJ("Spine"): 8.0, AJ("Spine1"): 8.0, AJ("Spine2"): 8.0, AJ("Neck"): 3.0, AJ("Head"): 3.0,
                                      AJ("LeftShoulder"): 3.0, AJ("RightShoulder"): 3.0})
    V_ = V_ + "-rules"
solver = R.make_solver()
ws = world_scale(R)
rows = []
for label, tb, via in T:
    zero_pose(R)
    t = to_world(R, tb, f); viaw = [to_world(R, v, f) for v in via]
    mesh0 = MESH(); lr0 = local_rots(R)
    try:
        r = drag(R, solver, dj, t, pinned, via=viaw)
    except Exception as ex:
        rows.append(dict(target=label, error=repr(ex))); print(S_, V_, PIN, label, "ERROR", repr(ex)); continue
    row = dict(target=label, target_world=t, dist_from_press_mm=float(np.linalg.norm(t - r["J0"][dj]) * 1e3), rig_miss_mm=r["miss"], puppet_miss_mm=r["puppet_miss"],
               puppet_vs_rig_mm=r["puppet_vs_rig"], settled=r["settled"], ms_per_move=r["ms"])
    for k, js in watch.items(): row["moved_%s_mm" % k] = mm(r["J1"][js], r["J0"][js])
    bc = bend_change(lr0, local_rots(R)); row["bend_deg"] = {k: round(v, 1) for k, v in sorted(bc.items(), key=lambda kv: -kv[1])[:8]}
    row["rig_miss_rel_size_pct"] = r["miss"] / 1e3 / (ws * (1.85 if S_ == "A" else 0.7 if S_ == "C1" else 0.9)) * 100
    rows.append(row)
    print("%s %s %s | %-36s dist %6.0f | rig miss %8.2f puppet miss %8.2f | puppet-rig %.4f | %s | settled %s" % (
        S_, V_, PIN, label, row["dist_from_press_mm"], row["rig_miss_mm"], row["puppet_miss_mm"], row["puppet_vs_rig_mm"],
        " ".join("%s %.1f" % (k, row["moved_%s_mm" % k]) for k in watch), row["settled"]))
    print("      bends:", ", ".join("%s %.0f" % (k.replace("mixamorig:", ""), v) for k, v in list(row["bend_deg"].items())[:7]))
ok = [r for r in rows if "error" not in r]
summ = dict(rig_miss_max=max(r["rig_miss_mm"] for r in ok), rig_miss_median=float(np.median([r["rig_miss_mm"] for r in ok])),
            puppet_vs_rig_max=max(r["puppet_vs_rig_mm"] for r in ok), n=len(rows), n_err=len(rows) - len(ok)) if ok else dict(n_err=len(rows))
dump(RV + "out/s1_drag_%s_%s_%s.json" % (S_, V_, PIN), dict(subject=S_, variant=V_, pins=PIN, pinned_parts=pinned, map_scale=R.scale, world_scale=ws, rows=rows, summary=summ))
print("SUMMARY", S_, V_, PIN, json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in summ.items()}))
