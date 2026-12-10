# extra test (exec'd into rv52r.py with extra=...): the v5.2 stall (the shown pose stops following the mouse for up to 1.8 s): per call the sub-step state and the iterations of X0 / F
import solve_puppet as SPm


def t_stall():
    tl = {name.split()[0]: drags for name, drags in tasks()}
    for tid, di, rt in [("T12", 0, "B"), ("T09", 1, "A")]:
        drags = tl[tid]; ti = [n.split()[0] for n, _ in tasks()].index(tid)
        reset()
        for k in range(di + 1):     # replay the earlier drags of the task (route rt), trace drag di
            dg = drags[k]; rng = np.random.default_rng(1000 * ti + 10 * k + (0 if rt == "A" else 5)); dj = B.j(dg["j"]); a = R.joint_world()[0][dj]
            bulge = 0.0 if rt == "A" else float(rng.choice([-1, 1]) * rng.uniform(0.15, 0.3))
            ev = hand_events(a, dg["to"], rng, bulge=bulge, jump_p=(0.35 if rt == "A" else 0.5))
            if k < di: run_drag(dg["j"], ev, pins=pinspec(dg.get("pins", [])), locks=dg.get("locks", [])); continue
            SPm.DEBUG_LOG = []; sess_box = []
            orig = pp.DragSession._advance
            def adv(self, budget_ms, tight=True, _o=orig):
                n0 = len(SPm.DEBUG_LOG); t0 = time.perf_counter(); _o(self, budget_ms, tight); dt = (time.perf_counter() - t0) * 1e3
                logs = SPm.DEBUG_LOG[n0:]
                log("ADV", tid, "budget", budget_ms, "tight", tight, "ms %.1f" % dt, "solves", len(logs), "its", [x["its"] for x in logs], "ss", [x["ss"] for x in logs][:3], "a", [x["a"] for x in logs][:3],
                    "goal_dist %.1f" % (float(np.linalg.norm(self._goal - (self._t_prev if self._t_prev is not None else self._goal))) / MM), "complete", self._complete, "done", self._done)
            pp.DragSession._advance = adv
            try: rec = run_drag(dg["j"], ev, pins=pinspec(dg.get("pins", [])), locks=dg.get("locks", []))
            finally: pp.DragSession._advance = orig; SPm.DEBUG_LOG = None
            log("STALLSUM", tid, json.dumps(dict(miss_before_release=round(rec["frames"]["miss"][-1], 1), release_jump=round(rec["release_jump_mm"], 1))))


T.update(stall=t_stall)
