# trace the LM iterations of the stuck calls (T12 route A drag 0)
import solve_puppet as SPm
def t_trace():
    tl = {name.split()[0]: drags for name, drags in tasks()}
    tid, di, rt = "T12", 0, "A"; drags = tl[tid]; ti = [n.split()[0] for n, _ in tasks()].index(tid); reset()
    dg = drags[0]; rng = np.random.default_rng(1000 * ti + 0); dj = B.j(dg["j"]); a = R.joint_world()[0][dj]
    ev = hand_events(a, dg["to"], rng, bulge=0.0, jump_p=0.35)
    orig = pp.DragSession._advance; cnt = [0]
    def adv(self, budget_ms, tight=True, _o=orig):
        SPm._TRACE = []; _o(self, budget_ms, tight); tr = SPm._TRACE; SPm._TRACE = None; cnt[0] += 1
        if 8 <= cnt[0] <= 14:
            log("CALL", cnt[0], "n_trace", len(tr))
            for x in tr: log("   it %2d c0 %.6g c2 %.6g lam %.4g dmax %.4g rho %.3f dP %.5f derr %.5f" % x)
    pp.DragSession._advance = adv
    try: rec = run_drag(dg["j"], ev, pins=pinspec(dg.get("pins", [])))
    finally: pp.DragSession._advance = orig
T.update(trace=t_trace)
