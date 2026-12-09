"""Depth sweep with fixed work, in memory, armature only.
bforartists -b -t <T> --factory-startup --python depth_threads.py -- <out.json> <round> <label>
Order of arrangements is rotated by <round>."""
import bpy, sys, json, time, gc, statistics, os, math

a = sys.argv[sys.argv.index("--") + 1:]
OUT, ROUND = a[0], int(a[1])
BLOCK = 300
NB = 5

sc = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
vl = sc.view_layers[0]


def blocks(step, n=BLOCK):
    def one():
        gc.collect(); gc.disable()
        t = time.perf_counter()
        for i in range(n):
            step(i)
        dt = time.perf_counter() - t
        gc.enable()
        return dt * 1e6 / n
    one()
    v = [one() for _ in range(NB)]
    m = statistics.median(v)
    return {"median_us": m, "min_us": min(v), "max_us": max(v), "spread_pct": (max(v) - min(v)) / m * 100, "blocks_us": v}


def make_armature(name, specs):
    """specs: list of (bone, parent or None, head, tail)"""
    arm = bpy.data.armatures.new(name)
    ob = bpy.data.objects.new(name, arm)
    sc.collection.objects.link(ob)
    vl.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.edit_bones
    for n, p, h, t in specs:
        b = eb.new(n)
        b.head = h
        b.tail = t
    for n, p, h, t in specs:
        if p:
            eb[n].parent = eb[p]
    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in ob.pose.bones:
        pb.rotation_mode = 'XYZ'
    return ob


def key_controls(ob, names, kind="rot"):
    ob.animation_data_create()
    ob.animation_data.action = bpy.data.actions.new("ACT")
    for nm in names:
        pb = ob.pose.bones[nm]
        for f, v in ((1, 0.0), (21, 0.5)):
            if kind == "rot":
                pb.rotation_euler[0] = v
                pb.keyframe_insert("rotation_euler", frame=f, group=nm)
            else:
                pb.location = (v * 0.6, 0, v * 0.6)
                pb.keyframe_insert("location", frame=f, group=nm)
        pb.rotation_euler[0] = 0
        pb.location = (0, 0, 0)


def chain_rig(N, k, mode):
    """k chains of N//k bones, all deform bones parented to root, N control bones always present."""
    L = N // k
    specs = [("root", None, (0, 0, 0), (0, 0, 0.5))]
    for i in range(N):
        specs.append(("c%d" % i, "root", (i * 0.1, 1, 0), (i * 0.1, 1, 0.3)))
    for i in range(N):
        specs.append(("d%d" % i, "root", (i * 0.1, 0, 0), (i * 0.1, 0, 0.3)))
    ob = make_armature("R", specs)
    for j in range(k):
        for s in range(L):
            i = j * L + s
            src = "c%d" % j if s == 0 else "d%d" % (i - 1)
            pb = ob.pose.bones["d%d" % i]
            if mode == "cns":
                c = pb.constraints.new('COPY_TRANSFORMS')
                c.target = ob
                c.subtarget = src
            else:
                fc = pb.driver_add("rotation_euler", 0)
                d = fc.driver
                d.type = 'AVERAGE'
                v = d.variables.new()
                v.type = 'SINGLE_PROP'
                v.targets[0].id = ob
                v.targets[0].data_path = 'pose.bones["%s"].rotation_euler[0]' % src
    key_controls(ob, ["c%d" % i for i in range(N)])
    return ob, {"bones": 1 + 2 * N, "constraints": N if mode == "cns" else 0, "drivers": N if mode == "drv" else 0}


def limb_rig(serial, nl=8):
    specs = [("root", None, (0, 0, 0), (0, 0, 0.5))]
    for i in range(nl):
        x = i * 2.0
        specs += [
            ("a%d" % i, "root", (x, 0, 2), (x, 0.1, 1)),
            ("b%d" % i, "a%d" % i, (x, 0.1, 1), (x, 0, 0)),
            ("c%d" % i, "b%d" % i, (x, 0, 0), (x, 0, -1)),
            ("t%d" % i, "root", (x, 0, -1), (x, 0, -0.5)),
            ("p%d" % i, "root", (x, 2, 1), (x, 2, 1.5)),
            ("n%d" % i, "root", (x, -2, -1), (x, -2, -0.5)),
        ]
    ob = make_armature("R", specs)
    for i in range(nl):
        pb = ob.pose.bones["c%d" % i]
        c = pb.constraints.new('IK')
        c.target = ob
        c.subtarget = "t%d" % i
        c.pole_target = ob
        c.pole_subtarget = "p%d" % i
        c.chain_count = 3
        t = ob.pose.bones["t%d" % i]
        cl = t.constraints.new('COPY_LOCATION')
        cl.target = ob
        if serial and i > 0:
            cl.subtarget = "c%d" % (i - 1)
            cl.head_tail = 1.0
        else:
            cl.subtarget = "n%d" % i
    key_controls(ob, ["p%d" % i for i in range(nl)] + ["n%d" % i for i in range(nl)], kind="loc")
    return ob, {"bones": 1 + 6 * nl, "constraints": 2 * nl, "drivers": 0}


def measure(label, build):
    ob, counts = build()
    # settle
    for f in (1, 11):
        sc.frame_set(f)
    r = {"label": label, **counts}
    sc.frame_set(21)
    eo = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    if not label.startswith("limbs"):
        L = (int(label.split("_N")[1].split("_")[0])) // int(label.split("_k")[1])
        last = eo.pose.bones["d%d" % (L - 1)]
        r["check"] = {"c0_rot_x": eo.pose.bones["c0"].rotation_euler[0], "last_rot_x": last.rotation_euler[0],
                      "world_mat_diff": max(abs(x - y) for rw, rv in zip(last.matrix, eo.pose.bones["c0"].matrix) for x, y in zip(rw, rv))}
    else:
        r["check"] = {"c0_tip_vs_t1": [round(v, 3) for v in eo.pose.bones["t1"].matrix.translation],
                      "c0_tail_world": [round(v, 3) for v in (eo.pose.bones["c0"].tail)]}
    sc.frame_set(11)
    r["frame_step"] = blocks(lambda i: sc.frame_set(1 + i % 20))
    sc.frame_set(11)

    def upd(i):
        ob.update_tag()
        vl.update()
    r["update"] = blocks(upd)
    act = ob.animation_data.action
    ob.animation_data.action = None
    arm = ob.data
    bpy.data.objects.remove(ob)
    bpy.data.armatures.remove(arm)
    bpy.data.actions.remove(act)
    return r


jobs = []
for mode in ("cns", "drv"):
    for N in (64, 256):
        k = 1
        while k <= N:
            jobs.append(("%s_N%d_k%d" % (mode, N, k), (lambda N=N, k=k, mode=mode: chain_rig(N, k, mode))))
            k *= 2
jobs.append(("limbs_indep", lambda: limb_rig(False)))
jobs.append(("limbs_serial", lambda: limb_rig(True)))

# rotate order by round (reverse on odd rounds, then shift)
jobs = jobs[ROUND * 7 % len(jobs):] + jobs[:ROUND * 7 % len(jobs)]
if ROUND % 2:
    jobs.reverse()

res = {"round": ROUND, "cpu_count": os.cpu_count(), "rows": {}}
# warm-up scene state
for label, b in jobs:
    res["rows"][label] = measure(label, b)
    print("DONE", label, round(res["rows"][label]["frame_step"]["median_us"], 1),
          round(res["rows"][label]["update"]["median_us"], 1), flush=True)
json.dump(res, open(OUT, "w"), indent=1)
