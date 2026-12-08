"""Why does a drag step on the own leg cost 3x a full re-evaluation? Block timing, IK on/off, rest vs bent pose.
  bforartists -b --factory-startup own__leg_single.blend --python drag_probe.py -- <out.json>
"""
import bpy, sys, json, time, gc, statistics, math
OUT = sys.argv[sys.argv.index("--") + 1]
rig = bpy.data.objects["own leg"]
pb = rig.pose.bones
ik = pb["foot"].constraints["IK"]
vl = bpy.context.view_layer
for o in vl.objects:
    o.hide_viewport = o is not rig
vl.update()


def blk(step, n=500):
    for i in range(n):
        step(i)
    vals = []
    for b in range(5):
        gc.disable(); t = time.perf_counter()
        for i in range(n):
            step(i)
        vals.append((time.perf_counter() - t) * 1000 / n); gc.enable()
    return [round(statistics.median(vals), 4), round(min(vals), 4), round(max(vals), 4)]


def full(i):
    rig.update_tag(); vl.update()


def full_data(i):
    rig.update_tag(refresh={'DATA'}); vl.update()


def drag_leaf(i):
    pb["DEF-thigh"].location = (0.01 * (i % 2), 0, 0); vl.update()


def drag_same(i):
    pb["DEF-thigh"].location = (0, 0, 0); vl.update()


res = {}
for pose in ("rest", "bent_up_0.15", "beyond_down_0.10"):
    for p in pb:
        p.location = (0, 0, 0)
    if pose == "bent_up_0.15":
        pb["ik_foot"].location = (0, 0, -0.15)   # bone-local Z points down: this lifts the foot
    elif pose == "beyond_down_0.10":
        pb["ik_foot"].location = (0, 0, 0.10)
    for infl in (1.0, 0.0):
        ik.influence = infl
        vl.update()
        res["%s_ik%g" % (pose, infl)] = {"full_tag": blk(full), "tag_DATA": blk(full_data),
                                         "drag_leaf": blk(drag_leaf), "rna_write_same_value": blk(drag_same)}
    ik.influence = 1.0
json.dump(res, open(OUT, "w"), indent=1)
for k, v in res.items():
    print("DRAG", k, v)
