"""The quaternion spin failure. usage: qspin.py -- curve | drag
curve: no tool involved. Two quaternion keys (frames 1 and 21, angle D apart, continuous) or five keys (every 5 frames, D apart), Bezier and linear: the length of
       the curve's value at every frame (and quarter frame), the frames where it is below the 4.1 floor of 0.2, and the formula |cos(D/4)| for the middle.
drag:  the same two-key spin on the body control (about its up axis), a hand drag at frame 11 (full and 1 mm) and at other frames for 400 deg, then every frame
       against a careful hand key of the same pose (the run_row of cases.py). Also an FK upper arm spun 0 to 400 deg and the right hand dragged."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
mode = sys.argv[sys.argv.index("--") + 1]
sys.argv = sys.argv[:sys.argv.index("--") + 1] + ["keys"]
_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cases.py")).read().split("\nt0 = time.time()")[0]
exec(compile(_src, "cases.py", "exec"), globals())


def qlen_at(c, f):
    v = curve_value(c, f); return float(np.linalg.norm(v))


if mode == "curve":
    res = []
    for interp in ("BEZIER", "LINEAR"):
        for nk in (2, 5):
            for D in range(0, 725, 5):
                fv = [(1, 0), (21, D)] if nk == 2 else [(1 + 5 * i, D * i) for i in range(5)]
                st = dict(name="c", group="c", keys=[("q", TR, "Y", fv)], interp=interp)
                build(st)
                fs = np.arange(1.0, 21.001, 0.25); L = np.array([qlen_at(TR, f) for f in fs])
                inner = (fs >= 6) & (fs <= 16) if nk == 5 else np.ones_like(fs, bool)
                below = [int(f) for f in fs if abs(f - round(f)) < 1e-9 and qlen_at(TR, f) < 0.2]
                r = dict(interp=interp, keys=nk, step_deg=D, min_len=float(L.min()), min_len_inner=float(L[inner].min()), frame_of_min=float(fs[int(L.argmax() if False else L.argmin())]),
                         frames_below_0_2=below, formula_mid=abs(math.cos(math.radians(D) / 4)))
                res.append(r)
        log("done", interp)
    # first step angle where the length falls below 0.2 at a whole frame
    summ = {}
    for interp in ("BEZIER", "LINEAR"):
        for nk in (2, 5):
            rr = [r for r in res if r["interp"] == interp and r["keys"] == nk]
            fb = [r["step_deg"] for r in rr if r["frames_below_0_2"]]
            summ["%s_%dkeys" % (interp, nk)] = dict(first_step_with_frames_below=min(fb) if fb else None, last_step_with_frames_below=max(fb) if fb else None,
                                                     rows=[(r["step_deg"], round(r["min_len"], 4), r["frames_below_0_2"]) for r in rr if 280 <= r["step_deg"] <= 460 or r["step_deg"] in (0, 90, 180, 270, 540, 720)])
            log(interp, nk, summ["%s_%dkeys" % (interp, nk)]["first_step_with_frames_below"], summ["%s_%dkeys" % (interp, nk)]["last_step_with_frames_below"])
    zero(); dump("qcurve.json", dict(rows=res, summary=summ))
else:
    sts = []
    for D in (180, 270, 300, 310, 315, 320, 330, 340, 360, 380, 400, 420, 440, 480):
        sts.append(dict(name="q|body Y 0-%d|B" % D, group="qspin", keys=[("q", TR, "Y", [(1, 0), (21, D)])], interp="BEZIER", drag_frames=[11], D=D))
    for D in (320, 360, 400):
        sts.append(dict(name="q|body Y 0-%d|L" % D, group="qspin", keys=[("q", TR, "Y", [(1, 0), (21, D)])], interp="LINEAR", drag_frames=[11], D=D))
    sts.append(dict(name="q|body Y 0-400|B frames", group="qspin", keys=[("q", TR, "Y", [(1, 0), (21, 400)])], interp="BEZIER", drag_frames=[8, 9, 10, 12, 13], D=400))
    sts.append(dict(name="q|body Y 0..1600 5 keys (400 per key)|B", group="qspin", keys=[("q", TR, "Y", [(1 + 5 * i, 400 * i) for i in range(5)])], interp="BEZIER", drag_frames=[8, 11], D=400))
    sts.append(dict(name="q|uarm R X 0-400|B", group="qspin", keys=[("q", "fk_arm_R.001", "X", [(1, 0), (21, 400)])], interp="BEZIER", drag_frames=[11], D=400))
    sts.append(dict(name="q|uarm R X 0-330|B", group="qspin", keys=[("q", "fk_arm_R.001", "X", [(1, 0), (21, 330)])], interp="BEZIER", drag_frames=[11], D=330))
    sts.append(dict(name="q|head Y 0-360|B", group="qspin", keys=[("q", "head", "Y", [(1, 0), (21, 360)])], interp="BEZIER", drag_frames=[11], D=360))
    t0 = time.time()
    for st in sts:
        for f in st["drag_frames"]:
            st2 = dict(st, frame=f)
            for role, size in (("hand", "full"), ("hand", 1.0)):
                build(st2); sc.frame_set(f); upd(); L = qlen_at(st["keys"][0][1], f)
                try:
                    run_row(st2, role, size, f); rows[-1]["D"] = st["D"]; rows[-1]["curve_len_at_frame"] = L; rows[-1]["animated"] = st["keys"][0][1]
                except Exception as e:
                    import traceback; traceback.print_exc()
    zero(); dump("qdrag.json", dict(rows=rows, seconds=time.time() - t0))
    for r in rows: log("Q %-44s %-5s f%-2d len %.3f | other frames vs hand key: mesh %.1f legs %.1f body %.1f deg | vs before %.1f" % (r["start"], r["size"], r["frame"], r["curve_len_at_frame"], r["vs_hand_mesh"], r["vs_hand_legs"], r["vs_hand_body_deg"], r["vs_before_mesh"]))
