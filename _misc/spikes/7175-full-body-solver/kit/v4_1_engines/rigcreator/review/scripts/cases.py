"""Drags from the review's starts. usage: cases.py -- <group,group,...> [drag set: core|two|keys]
Each row: one start, one drag. Static starts: miss, pinned feet, what the drag must not change (FK control locations, body control rotation, unwritten channels,
scale). Keyed starts: the tool's key step at the drag frame, then every frame against the frames before the drag (the drag's own effect) and against a careful
hand key of the same pose (the tool's rotation written continuous with the curve: quaternion sign and length of the curve at that frame, Euler turns,
axis-angle angle), which isolates what the way of writing does to the animation."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from starts import *

A = sys.argv[sys.argv.index("--") + 1:]
groups = A[0].split(","); dset = A[1] if len(A) > 1 else "core"
DRAGS = dict(core=[("hand", "full"), ("hips", "full"), ("chest", "full"), ("foot", "full"), ("hand", 1.0), ("hand", 0.1), ("hand", 0.0)],
             two=[("hand", "full"), ("hips", "full")],
             keys=[("hand", "full"), ("hips", "full"), ("hand", 1.0), ("hand", 0.1), ("hand", 0.0)])
rows = []; meshes = {}
log("INFO", INFO, "fwd", np.round(FWD, 3), "lat", np.round(LAT, 3))


def keyed_controls_at(kv0, kv1, f):
    out = set()
    for k, v in kv1.items():
        c = k[0].split('"')[1] if '"' in k[0] else None
        if c is None: continue
        b = {x[0]: x[1] for x in v}; a = {x[0]: x[1] for x in kv0.get(k, [])}
        if float(f) in b and (float(f) not in a or abs(a[float(f)] - b[float(f)]) > 0): out.add(c)
    return sorted(out)


def rot_slice(c):
    m = PB[c].rotation_mode
    return slice(3, 7) if m == "QUATERNION" else (slice(10, 14) if m == "AXIS_ANGLE" else slice(7, 10))


def run_row(st, role, size, f):
    build(st); sc.frame_set(f); upd()
    keyed = bool(st.get("keys")); last = st.get("last", 21); FR = list(range(1, last + 1))
    cl, clj = clamp_loss()
    ch0 = chans(); body0 = wmat(TR); M0 = mesh()
    if keyed:
        A0 = sweep(FR, watch=WRITTEN); sc.frame_set(f); upd()
        pre = {}
        for c in WRITTEN:
            cv = curve_value(c, f); pre[c] = cv if cv is not None else list(ch0[c][rot_slice(c)])
        kv0 = keyvals()
    d = drag(role, size, key=keyed)
    ch1 = chans(); M1 = mesh()
    row = dict(start=st["name"], group=st["group"], role=role, size=size, frame=f, clamp_deg=cl, clamp_joint=clj, miss_mm=d["miss_mm"], miss_kit_mm=d["miss_kit_mm"], read_off_mm=d["read_off_mm"], pins_mm=d["pins_mm"], puppet_miss_mm=d["puppet_miss_mm"], fit_err_mm=d.get("fit_err_mm"),
               mesh_change_mm=md(M0, M1), n_written=len(d["written"]) if d["written"] is not None else None, written=d["written"])
    row.update(static_measure(ch0, ch1, body0, wmat(TR)))
    meshes["%s|%s|%s|%d" % (st["name"], role, size, f)] = M1.astype(np.float32)
    if keyed:
        kv1 = keyvals(); row.update(keydiff(kv0, kv1)); kc = keyed_controls_at(kv0, kv1, f); row["keyed_controls"] = len(kc)
        A1 = sweep(FR, watch=WRITTEN)
        o = frames_cmp(A0, A1, FR, skip=(f,)); row.update({"vs_before_" + k: v for k, v in o.items()})
        row["spin_before_deg"] = max(spin_steps(A0, FR, c) for c in WRITTEN); row["spin_after_deg"] = max(spin_steps(A1, FR, c) for c in WRITTEN)
        # the keyed controls' rotation at other frames against before (deg): a spin shows here
        tw = 0.0; twc = None
        for c in WRITTEN:
            for g in FR:
                if g == f: continue
                v = qang(A0[g]["rot"][c], A1[g]["rot"][c])
                if v > tw: tw, twc = v, c
        row["ctl_turn_other_frames_deg"] = tw; row["ctl_turn_other_frames_control"] = twc
        qlen = {c: float(np.linalg.norm(ch1[c][3:7])) for c in kc if PB[c].rotation_mode == "QUATERNION"}
        row["keyed_qlen"] = {c: round(v, 4) for c, v in qlen.items()}
        row["pre_qlen"] = {c: round(float(np.linalg.norm(pre[c])), 4) for c in kc if PB[c].rotation_mode == "QUATERNION"}
        # careful hand key of the same pose
        build(st); sc.frame_set(f); upd()
        for c in kc:
            p = PB[c]; v = ch1[c]; p.location = tuple(v[0:3]); p.scale = tuple(v[14:17])
            cv = careful_value(c, list(v[rot_slice(c)]), pre[c])
            if p.rotation_mode == "QUATERNION": p.rotation_quaternion = cv
            elif p.rotation_mode == "AXIS_ANGLE": p.rotation_axis_angle = cv
            else: p.rotation_euler = cv
        upd()
        for c in kc: key_channels(c, f)
        A2 = sweep(FR, watch=WRITTEN)
        o = frames_cmp(A1, A2, FR); row.update({"vs_hand_" + k: v for k, v in o.items()})
        row["hand_at_frame_mm"] = md(A1[f]["mesh"], A2[f]["mesh"])
        row["hand_vs_before_mesh"] = frames_cmp(A0, A2, FR, skip=(f,))["mesh"]
    rows.append(row)
    log("ROW %-44s %-5s %-5s f%-2d miss %8.3f pins %8.3f | loc %.3f body %.3f unw %.2e | %s" % (
        st["name"][:44], role, str(size), f, row["miss_mm"], row["pins_mm"], row["fk_loc_change_mm"], row["body_turn_deg"] or 0, row["unwritten_change"],
        ("other frames: before %.2f hand %.2f legs %.2f (hand-ref at f %.4f) spin %.1f->%.1f keys+%d" % (row["vs_before_mesh"], row["vs_hand_mesh"], row["vs_hand_legs"], row["hand_at_frame_mm"],
                                                                                               row["spin_before_deg"], row["spin_after_deg"], row["keys_added"])) if keyed else ""))


t0 = time.time()
for g in groups:
    sts = ALL[g]()
    log("GROUP", g, len(sts))
    for st in sts:
        dl = DRAGS["keys" if st.get("keys") else (dset if g != "tweak" else "two")]
        for f in st.get("drag_frames", [1]):
            st2 = dict(st, frame=f)
            for role, size in dl:
                try: run_row(st2, role, size, f)
                except Exception as e:
                    import traceback; traceback.print_exc(); rows.append(dict(start=st["name"], group=g, role=role, size=size, frame=f, error=repr(e)))
zero()
dump("rows.json", dict(rows=rows, seconds=time.time() - t0))
np.savez_compressed(os.path.join(OUT, "meshes.npz"), **{k.replace("/", "_"): v for k, v in meshes.items()})
log("DONE rows", len(rows), "s", round(time.time() - t0, 1))
