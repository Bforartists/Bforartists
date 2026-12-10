# picture sources (exec'd into rv53r.py with extra=): elbowpic = T09 drags 0 and 1 (elbow up with the feet pinned, then the hand placed around the pinned elbow); carrypic = the carry cases of the three-way picture
def t_elbowpic():
    tl = {name.split()[0]: drags for name, drags in tasks()}; drags = tl["T09"]; ti = [n.split()[0] for n, _ in tasks()].index("T09"); rt = "A"
    reset(); rows = []
    for k in range(2):
        dg = drags[k]; rng = np.random.default_rng(1000 * ti + 10 * k); dj = B.j(dg["j"]); a = R.joint_world()[0][dj]
        ev = hand_events(a, dg["to"], rng, bulge=0.0, jump_p=0.35)
        X0 = mesh_world(); P0 = R.joint_world()[0].copy()
        rec = run_drag(dg["j"], ev, pins=pinspec(dg.get("pins", [])), locks=dg.get("locks", []))
        sm = summarize(rec, pin_shorts(pinspec(dg.get("pins", []))))
        CAPS["elbow_%d" % k] = dict(X0=X0, X1=mesh_world(), P1=R.joint_world()[0] / MM / 1000.0, target=np.asarray(dg["to"][-1]) / MM / 1000.0)
        d = np.linalg.norm(rec["P1"] - rec["P0"], axis=1) / MM
        rows.append(dict(drag=k, dragged=dg["j"], miss=sm["miss_release_mm"], chest_mm=round(float(d[B.j("Spine2")]), 1), head_mm=round(float(d[B.j("Head")]), 1), hips_mm=round(float(d[B.j("Hips")]), 1), pops=sm["pops"], slip=sm["slip_max_mm"], lag_ms=sm["lag_ms_max"]))
        log("ELBOW", json.dumps(rows[-1]))
    RES["elbowpic"] = rows


def t_carrypic():
    m = MM * 1000; rows = []; feet = [("footL", "both"), ("footR", "both")]
    cases = [("hips side 300, L hand pinned", "Hips", [("handL", "both")], 0.30 * RIGHT), ("chest fwd 200, nothing pinned", "Spine2", [], 0.20 * FWD), ("head top fwd 250, hips pinned", "HeadTop", [("Hips", "both")], 0.25 * FWD)]
    for ci, (lab, dname, pins, off) in enumerate(cases):
        reset(); dj = B.j(dname); a = R.joint_world()[0][dj]; X0 = mesh_world()
        rec = run_drag(dname, evs(smooth(a, a + off * m, 60)), pins=pinspec(pins)); sm = summarize(rec, pin_shorts(pinspec(pins)))
        P0, P1, D0, D1 = rec["P0"], rec["P1"], rec["D0"], rec["D1"]; C = B.j("Spine2")
        vs = lambda s: round(float(rot_angle_deg(D1[C].T @ D1[B.j(s)], D0[C].T @ D0[B.j(s)])), 1)
        hh = lambda s: round(float((P1[B.j(s)] - P0[B.j(s)]) @ UP / MM), 1)
        row = dict(case=lab, chest_tilt_deg=round(float(rot_angle_deg(D1[C], D0[C])), 1), R_arm_vs_chest_deg=vs("RightArm"), L_arm_vs_chest_deg=vs("LeftArm"), head_vs_chest_deg=vs("Head"), R_hand_up_mm=hh("RightHandTip"), L_hand_up_mm=hh("LeftHandTip"), miss=sm["miss_release_mm"])
        rows.append(row); log("CARRYPIC", json.dumps(row))
        CAPS["carry_%d" % (ci + 1)] = dict(X0=X0, X1=mesh_world(), P1=P1 / m, target=(a + off * m) / m)
    RES["carrypic"] = rows


T.update(elbowpic=t_elbowpic, carrypic=t_carrypic)
