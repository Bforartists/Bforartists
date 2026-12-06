"""Does keeping N private graphs alive slow ordinary editing? Run: bforartists -b --factory-startup --python r4_ngraphs.py -- <char> <N>
One process per N. Measures main-session edit + update times, and the per-fill rebuild after a relations change."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_common import *

key, N = args()[0], int(args()[1])
rig, targets, keyed = load_real(key)
R = rig.name
sc = bpy.context.scene
vl = bpy.context.view_layer
out = dict(key=key, N=N)
e = bpy.data.objects.new("_rv_unrelated", None); sc.collection.objects.link(e)
vl.update()
for s in range(N):
    op("BUILD", object=R, slot=s)
    op("FILL", object=R, mode="MESH", slot=s)
st = op("STATUS", object=R, slot=0) if N else op("STATUS", object="*")
out["mem_mib_after_build"] = st.get("mem_in_use_mib")
pb = rig.pose.bones[keyed[0]]


def timeit(fn, reps):
    ts = []
    for i in range(reps):
        t0 = pc(); fn(i); ts.append((pc() - t0) * 1e3)
    return dict(median=med(ts), min=min(ts), p90=float(np.percentile(ts, 90)))


def move_unrelated(i):
    e.location.x = (i % 5) * 0.1
    vl.update()


def pose_edit(i):
    pb.rotation_euler[0] = 0.01 * (i % 7)
    vl.update()


def frame_step(i):
    sc.frame_set(CUR + (i % 2))


def text_field(i):
    e.name = "_rv_unrelated_%d" % (i % 3)
    vl.update()


for name, fn, reps in (("move_unrelated_empty", move_unrelated, 60), ("pose_edit_on_character", pose_edit, 60),
                       ("frame_step", frame_step, 40), ("rename_object", text_field, 40)):
    timeit(fn, 5)
    out[name] = timeit(fn, reps)
sc.frame_set(CUR)

# Relations change (add an object), then the main update, then every kept graph's next fill pays a rebuild.
rel = []
fills = []
for i in range(8):
    t0 = pc()
    x = bpy.data.objects.new("_rv_x%d" % i, None); sc.collection.objects.link(x)
    vl.update()
    rel.append((pc() - t0) * 1e3)
    t1 = pc()
    for s in range(N):
        r = op("FILL", object=R, mode="MESH", slot=s)
    fills.append((pc() - t1) * 1e3)
out["add_object_main_update_ms"] = dict(median=med(rel))
out["fill_all_kept_graphs_after_relations_change_ms"] = dict(median=med(fills), each=fills)
t1 = pc()
for s in range(N):
    op("FILL", object=R, mode="MESH", slot=s)
out["fill_all_kept_graphs_no_change_ms"] = (pc() - t1) * 1e3
save("r4_%s_N%d.json" % (key, N), out)
print("CASE_DONE")
