"""(worse) the hips FK control keyed past the puppet's limits, hand drags at the key frame with the key step, all frames compared.
(flip) write modes that flip a limb (ik from FK, fk from IK), zero-length drag in the operator's order (press, then switches flipped).
(gain) a gain 2 head made in memory (Copy Transforms influence 0.5, map gain 2.0), touches and drags from hand-made head poses (run with PUPPET_MAP=gain2 map)."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *
import starts as ST
from t_family_starts import FAM
from mathutils import Quaternion, Vector

args = sys.argv[sys.argv.index("--") + 1:]
part = args[0]; rows = []
F_, U_ = R.fwd, R.up

if part == "worse":
    AX = Vector((0.4, 0.4, 0.82)).normalized()
    KEYS = ((1, 0), (8, 110), (15, 200), (22, 110), (29, 0))
    def build(sg):
        R.clear_animation(); zero(); mode_all("fk"); sc.frame_set(1)
        for f, deg in KEYS:
            PB["spine_fk"].rotation_quaternion = Quaternion(AX, math.radians(sg * deg)); PB["spine_fk"].keyframe_insert("rotation_quaternion", frame=f, group="spine_fk")
        sc.frame_set(15); R.vl.update()
    for sg in (1, -1):
        for role, g, disp in (("hand_L", J["hand_L"], (0.06 * F_ + 0.02 * U_) * H), ("hand_R", J["hand_R"], (0.06 * F_) * H)):
            build(sg); cl = clamp_deg(); A = {f: (sc.frame_set(f), mesh())[1] for f in ST.FRAMES}; sc.frame_set(15)
            P0, _ = joints(); rd = R.read_pose()[0]; off = float(np.linalg.norm(P0[J["spine2"]] - rd.P[J["spine2"]]) * 1e3)
            r = drag_measure(g, disp, pinned=pins_for(g), key=True)
            other = max(mm(A[f], (sc.frame_set(f), mesh())[1]) for f in ST.FRAMES if abs(f - 15) >= 7); sc.frame_set(15)
            r.update(start="hipsfk_keyed200_%s" % ("+" if sg > 0 else "-"), role=role, clamp_deg=cl[0], clamp_joint=cl[1], anchor_offset_mm=off, other_frames_far_mm=other)
            rows.append(r)
            log("WORSE %-22s %-6s clamp %.1f (%s) anchor offset %.1f mm | miss %.1f (puppet %.1f) pinned %.2f gap %.1f | frames 7 or more away changed %.2f mm" % (
                r["start"], role, cl[0], cl[1], off, r["miss_mm"], r["puppet_miss_mm"], r["pinned_moved_mm"], r["rig_vs_puppet_change_mm"], other))

if part == "flip":
    for name, wm in (("rest_fk", "ik"), ("rest_ik", "fk"), ("clean_ik", "fk"), ("A_fk_mixed", "ik"), ("B_ik_mixed", "fk"), ("L3_uarm_loc_fk", "ik"), ("W6_knees_bent", "ik")):
        for g in (J["hand_L"], J["hips"]):
            R.clear_animation(); zero(); sc.frame_set(1)
            (ST.STATIC[name] if name in ST.STATIC else FAM[name])(); R.vl.update()
            P0, _ = joints(); M0 = mesh(); pose = R.read_pose()[0]
            sess = pp.DragSession(R, SLV, wm).press(pose.copy(), g)
            fl = R.set_mode(wm); R.update()
            sess.move(sess.pose0.P[g].copy()); sess.write_step(); sess.release()
            P1, _ = joints(); d = float(np.linalg.norm(P1 - P0, axis=1).max() * 1e3); dm = mm(M0, mesh())
            rows.append(dict(start=name, write_mode=wm, grab=S.names[g], flipped=len(fl), rig_mm=d, mesh_mm=dm))
            log("FLIP %-16s to %-2s grab %-6s switches flipped %d | rig joints moved %.2f mm, mesh %.2f mm" % (name, wm, S.names[g], len(fl), d, dm))

if part == "gain":
    con = [c for c in PB["ORG-spine.006"].constraints if c.type == "COPY_TRANSFORMS"]
    log("ORG-spine.006 copy transforms:", [(c.name, c.subtarget, c.influence) for c in con])
    for c in con: c.influence = 0.5
    R.vl.update()
    def s_head1(): mode_all("fk"); ST.rotw("head", (0.3, -0.5, 0.8), 30); ST.rotw("neck", (1, 0, 0), 15)
    def s_head2(): mode_all("fk"); rot("head", "Z", 200); rot("head", "X", 25)
    def s_head3():
        mode_all("fk")
        for f, deg in ((1, 0), (9, 100), (17, 200), (25, 300)):
            sc.frame_set(f); PB["head"].rotation_euler = (math.radians(deg * 0.2), 0, math.radians(deg)); PB["head"].keyframe_insert("rotation_euler", frame=f, group="head")
        sc.frame_set(17)
    for nm, fn in (("head_oblique30_neck15", s_head1), ("head_euler200", s_head2), ("head_keyed_euler_300", s_head3)):
        for kind in ("touch", "drag"):
            R.clear_animation(); zero()
            for c in con: c.influence = 0.5
            sc.frame_set(1); fn(); R.vl.update(); keyed = nm.startswith("head_keyed")
            A = {f: (sc.frame_set(f), mesh())[1] for f in ST.FRAMES} if keyed else None
            if keyed: sc.frame_set(17)
            M0 = mesh(); P0, _ = joints(); g = J["head"]
            if kind == "touch":
                w = 0.0
                s0 = snap()
                for gg in GRABS:
                    restore(s0)
                    if keyed: R.clear_animation(); zero(); [setattr(c, "influence", 0.5) for c in con]; sc.frame_set(1); fn(); R.vl.update()
                    touch(gg, key=keyed); w = max(w, mm(M0, mesh()))
                other = max(mm(A[f], (sc.frame_set(f), mesh())[1]) for f in ST.FRAMES) if keyed else 0.0
                rows.append(dict(start=nm, kind="touch", mesh_mm=w, other_frames_mm=other))
                log("GAIN %-24s touch: mesh %.4f mm, other frames %.3f mm" % (nm, w, other))
            else:
                disp = (0.04 * F_ - 0.01 * U_) * H
                r = drag_measure(g, disp, key=keyed)
                r.update(start=nm, kind="drag"); rows.append(r)
                log("GAIN %-24s head drag: miss %.2f mm (puppet %.2f) pinned %.3f gap %.2f" % (nm, r["miss_mm"], r["puppet_miss_mm"], r["pinned_moved_mm"], r["rig_vs_puppet_change_mm"]))

dump("worse_%s_%s.json" % (part, VERD), dict(rows=rows))
