# What it is: the gate of PLAN.md (issue #7356): sleeves, crossing tubes, pressed legs, arm on torso.
#   Shape builders are read from final/extra/extra.py, which is not changed.
# Must never: save .blend files or write outside hybrid/.
import json, os, sys
HYB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOP = os.path.dirname(HYB)
EXTRA = os.path.join(TOP, "final", "extra", "extra.py")
for p in (os.path.join(HYB, "methods"), os.path.join(TOP, "final", "methods"), os.path.join(TOP, "bench"),
          os.path.join(TOP, "final", "tests")):
    sys.path.append(p)
_args = sys.argv[sys.argv.index("--") + 1:]
_text = open(EXTRA, encoding="utf-8").read()
_text = _text[:_text.index('for what in sys.argv')]
# The extra file would put final/methods first: the volume modules here must be the reviewed copy in final/methods/.
_text = _text.replace("import volume_weights, controls, native_repaired", "")
_text = _text.replace('sys.path.insert(0, os.path.join(ROOT, "methods"))', "")
_text = _text.replace("HERE = os.path.dirname(os.path.abspath(__file__))", "HERE = %r" % os.path.dirname(EXTRA))
exec(compile(_text, EXTRA, "exec"))
sys.path.insert(0, os.path.join(HYB, "methods"))
import base_repaired, hybrid_filter
for _m in (hybrid_filter.volume_heat, hybrid_filter.volume_weights):
    assert os.path.dirname(os.path.abspath(_m.__file__)) == os.path.join(TOP, "final", "methods"), _m.__file__

HOWS = ("today", "repaired", "volume", "A", "B")


def run(how, meshes, arm, offset=None):
    names = [b.name for b in arm.data.bones if b.use_deform]
    reply = {}
    volume = {"grid_offset": offset} if offset else {}
    if how == "today":
        bpy.ops.object.select_all(action="DESELECT")
        for m in meshes:
            m.select_set(True)
        arm.select_set(True)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    elif how == "repaired":
        reply = base_repaired.compute_weights(list(meshes), arm)
    elif how == "volume":
        w, _, reply = hybrid_filter.volume_weights_of(list(meshes), arm, volume)
    else:
        reply = hybrid_filter.compute_weights(list(meshes), arm, {"volume": volume},
                                              variant="strict" if how == "A" else "lead")
    if how != "volume":
        w = hybrid_filter.read_weights(meshes, names)
    total = w.sum(1)
    return w / np.maximum(total, 1e-20)[:, None], names, dict(reply, no_weight=int((total < 1e-4).sum()))


def runs(how):
    """(label, grid offset, turn): grid shifts only matter where a volume solve runs."""
    for label, opt, turn in variants():
        if how in ("today", "repaired") and label.startswith("shift") and label != "shift 0 0 0":
            continue
        yield label, opt.get("grid_offset"), turn


def counts(reply):
    return (reply.get("points_changed", 0), reply.get("points_fallback", 0),
            reply.get("points_lost_strongest_bone", 0))


def sleeve_case(shape, gap, joined, how):
    """One sleeve. shape 2: the old two bone arm. shape 3: chest, upper arm, forearm."""
    r, L, thick, g = 0.040, 0.30, 0.008, gap / 1000
    start = -L if shape == 2 else -0.45                 # where the skin tube begins
    edge = {"upper arm": -0.20, "chest": -0.33, "free": None}[joined]
    inner = (lambda x: r + g) if edge is None else (lambda x: r - 0.002 if x < edge else r + g)
    cloth_start = -0.24 if shape == 2 else -0.40
    rows = []
    for label, offset, turn in runs(how):
        reset()
        sv, sf = outward(*tube(start, L, 0, r, 20, 60 if shape == 2 else 76))
        cv, cf = sleeve_mesh(inner, lambda x: inner(max(x, edge + 0.0001 if edge else x)) + thick, cloth_start, 0.24)
        skin = mesh("skin", turned(sv, turn), sf)
        cloth = mesh("cloth", turned(cv, turn), cf)
        end = lambda x: turned([(x, 0, 0)], turn)[0]
        chain = [("a", end(-L), end(0), None), ("b", end(0), end(L), "a")]
        if shape == 3:
            chain = [("chest", end(-0.45), end(-L), None), ("a", end(-L), end(0), "chest"), chain[1]]
        arm = armature(chain)
        w, names, reply = run(how, [skin, cloth], arm, offset)
        n = len(sv)
        xs, xc = np.array(sv)[:, 0], np.array(cv)[:, 0]
        b = w[:, names.index("b")]
        far = b[n:][xc > 0.09]
        rows.append((100 * far.mean(), 100 * b[:n][xs > 0.09].mean(), 100 * (far < 0.5).mean(), reply["no_weight"])
                    + counts(reply))
    h = np.array(rows)
    say(case="sleeve %d bones, joined %s" % (shape, joined), gap_mm=gap, method=how, runs=len(h),
        forearm_on_lower_sleeve_mean=h[:, 0].mean(), forearm_on_lower_sleeve_worst=h[:, 0].min(),
        forearm_on_skin_there=h[:, 1].mean(), lower_sleeve_points_lost_pct_worst=h[:, 2].max(),
        no_weight=int(h[:, 3].max()), changed_max=int(h[:, 4].max()), fallback_max=int(h[:, 5].max()))


def sleeves():
    for shape, joins in ((2, ("upper arm", "free")), (3, ("chest", "upper arm"))):
        for joined in joins:
            for gap in (2, 5, 10, 20):
                for how in HOWS:
                    sleeve_case(shape, gap, joined, how)


def tubes2():
    r, length = 0.045, 0.5
    for d in (1, 2, 5):
        y = r - d / 2000
        for how in HOWS:
            rows = []
            for label, offset, turn in runs(how):
                reset()
                a, b = tube(-length / 2, length / 2, -y, r), tube(-length / 2, length / 2, y, r)
                n = len(a[0])
                f = a[1] + [[i + n for i in q] for q in b[1]]
                ob = mesh("m", turned(a[0] + b[0], turn), f)
                end = lambda x, yy: turned([(x, yy, 0)], turn)[0]
                arm = armature([("root", end(-length / 2 - 0.1, 0), end(-length / 2 - 0.02, 0), None),
                                ("a", end(-length * 0.45, -y), end(length * 0.45, -y), "root"),
                                ("b", end(-length * 0.45, y), end(length * 0.45, y), "root")])
                arm.data.bones["root"].use_deform = False
                w, names, reply = run(how, [ob], arm, offset)
                ia, ib = names.index("a"), names.index("b")
                mine = w[np.arange(2 * n), np.r_[np.full(n, ia), np.full(n, ib)]]
                other = w[np.arange(2 * n), np.r_[np.full(n, ib), np.full(n, ia)]]
                rows.append((100 * other.mean(), 100 * (mine < 0.5).mean(), reply["no_weight"]) + counts(reply))
            g = np.array(rows)
            say(case="tubes pushed in", mm=d, method=how, runs=len(g), leak_pct_mean=g[:, 0].mean(),
                leak_pct_worst=g[:, 0].max(), points_lost_own_bone_pct_worst=g[:, 1].max(),
                no_weight=int(g[:, 2].max()), changed_max=int(g[:, 3].max()), fallback_max=int(g[:, 4].max()))


def cases():
    """The bench's pressed legs (grid moved, turned) and heavy biped with the arm on the torso."""
    for name, pick in (("female_legs_touch", "other_leg"), ("heavy_arm_touch", None)):
        case = C.load(name)
        bones, parts = case["bones"], case["part_names"]
        home = np.concatenate([p.home for p in case["pieces"]])
        allowed = np.vstack([p.allowed for p in case["pieces"]])
        order = [b["name"] for b in bones]
        for how in HOWS:
            rows = []
            for label, offset, turn in runs(how):
                arm, meshes = worker_shim.scene(case)
                if turn:
                    m = Matrix.Rotation(np.radians(turn[0]), 4, Vector(turn[1]).normalized())
                    for ob in meshes:
                        ob.data.transform(m)
                        ob.data.update()
                    arm.data.transform(m)
                    bpy.context.view_layer.update()
                w, names, reply = run(how, meshes, arm, offset)
                w = w[:, [names.index(n) for n in order]].astype(np.float32)
                wp = M.wrong_part(w, bones, parts, home, allowed, case["kind"])[0]
                if pick:
                    leak = max(p["mean"] for k, p in wp["pairs"].items() if k.startswith(pick))
                else:
                    from benchlib import extra as X
                    leak = X.split_wrong(w, bones, parts, home, allowed, case["kind"])[1].mean()
                rows.append((100 * leak, reply["no_weight"]) + counts(reply))
            g = np.array(rows)
            say(case=name, method=how, runs=len(g), leak_pct_mean=g[:, 0].mean(), leak_pct_worst=g[:, 0].max(),
                no_weight=int(g[:, 1].max()), changed_max=int(g[:, 2].max()), fallback_max=int(g[:, 3].max()),
                lost_strongest_bone_max=int(g[:, 4].max()))


for what in _args:
    print("==", what, flush=True)
    globals()[what]()
