# the Rigify hips location pin switched on with the mouse still (builder 18.9 mm): rows from t_toggles' second part, only
def t_hips():
    t_toggles_hips()
def t_toggles_hips():
    feet = [("footL", "both"), ("footR", "both")]; m = MM * 1000; rows = []; dj = B.j("RightHandTip")
    for where, off in [("in reach", 0.20 * FWD + 0.15 * UP), ("out of reach", 0.35 * FWD + 0.35 * UP)]:
      for base, pins in [("feet pinned", feet), ("nothing pinned", [])]:
        for kd in ("loc", "both", "rot"):
            reset(); a = R.joint_world()[0][dj]; X = a + off * m
            ev = evs(smooth(a, X, 40), 300) + [("mv", X, "still"), ("pause", 600)]
            rec = run_drag("RightHandTip", ev, pins=pinspec(pins), mid={41: (lambda s, kd=kd: s.set_pin(B.n("Hips"), kd))})
            fr = rec["frames"]; mvk = [k for k in range(len(fr["kind"])) if fr["kind"][k] != "settle"]; f_t = mvk[40]
            rows.append(dict(where=where, base=base, kind=kd, toggle_frame_mm=round(fr["jump"][f_t], 2), joint=fr["jumpj"][f_t], after=[round(x, 2) for x in fr["jump"][f_t + 1:f_t + 6]]))
            log("HIPSON", json.dumps(rows[-1]))
    RES["hipson"] = rows
T.update(hips=t_hips)
