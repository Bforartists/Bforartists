"""Reviewer's timing probe. Block timing (one perf_counter around N steps), several blocks per process.

  bforartists -b --factory-startup <file> --python timing_probe.py -- <config.json> <out.json>

Measures, all on the configured armature, other objects hidden (hide_viewport) unless stated:
  empty_scene_frame_set   : frame_set in a new empty scene (fixed overhead of a frame change)
  rig_no_action           : frame_set with the rig unanimated (does frame_set evaluate the rig at all?)
  config_keyed            : frame_set with the first variant's controls keyed (harness method, block timed)
  all_bones_keyed         : frame_set with every pose bone's loc/rot/scale keyed (config-independent playback)
  all_bones_keyed_meshes  : same with the bound meshes visible
  all_bones_keyed_novis   : same with nothing hidden (file as loaded)
  drag_config             : harness drag step (set channel + view_layer.update), block timed
  drag_leaf / drag_root   : same, dragging a bone nothing depends on / the top bone
  full_tag                : rig.update_tag() + view_layer.update() (whole rig re-evaluated)
  ref20 / ref200          : plain chain of 20 / 200 bones, all keyed, frame_set; and full_tag
Also: first 5 single frame_set times after keying (cache build), evaluation proof (deform moved).
"""
import bpy, sys, os, json, time, gc, math, statistics, importlib.util

argv = sys.argv[sys.argv.index("--") + 1:]
cfg = json.load(open(argv[0]))
OUT = argv[1]
NBLK = int(os.environ.get("TP_BLOCKS", "5"))
NF = int(os.environ.get("TP_NFRAME", "1000"))
ND = int(os.environ.get("TP_NDRAG", "500"))
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("hm", os.path.join(here, "..", "harness_copy", "harness.py"))
H = importlib.util.module_from_spec(spec)
spec.loader.exec_module(H)

rig = bpy.data.objects[cfg["armature"]]
scene = bpy.context.scene
vl = bpy.context.view_layer
dn = H.deform_names(rig)
meshes = H.bound_meshes(rig, cfg)
iso = H.Isolation(rig, meshes)
res = {"id": cfg["id"], "threads": scene.render.threads, "threads_mode": scene.render.threads_mode,
       "bpy_threads_arg": [a for a in sys.argv if a in ("-t", "--threads")], "N_frame": NF, "N_drag": ND,
       "blocks": NBLK}


def block_frames(sc, n):
    seq = [1 + (i % 20) for i in range(n)]
    gc.collect(); gc.disable()
    t = time.perf_counter()
    for f in seq:
        sc.frame_set(f)
    dt = time.perf_counter() - t
    gc.enable()
    return dt * 1000.0 / n


def blocks(fn):
    fn()  # one warm block
    vals = [fn() for _ in range(NBLK)]
    return {"median_ms": round(statistics.median(vals), 5), "min_ms": round(min(vals), 5),
            "max_ms": round(max(vals), 5), "blocks": [round(v, 5) for v in vals]}


def key_all(ob, frames=(1, 21)):
    for f in frames:
        for pb in ob.pose.bones:
            pb.keyframe_insert("location", frame=f)
            rp = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(pb.rotation_mode,
                                                                                               "rotation_euler")
            pb.keyframe_insert(rp, frame=f)
            pb.keyframe_insert("scale", frame=f)


def new_action(ob, name):
    if ob.animation_data is None:
        ob.animation_data_create()
    a = bpy.data.actions.new(name)
    ob.animation_data.action = a
    return a


def drop_action(ob):
    a = ob.animation_data.action
    ob.animation_data.action = None
    bpy.data.actions.remove(a)


# --- empty scene overhead
es = bpy.data.scenes.new("EMPTY")
res["empty_scene_frame_set"] = blocks(lambda: block_frames(es, NF))

# --- rig, isolated
var = cfg["variants"][0]
for s in var.get("set", []):
    H.set_by_path(rig, s["path"], s["value"])
iso.set(with_meshes=False)
H.reset_pose(rig)
if rig.animation_data is None:
    rig.animation_data_create()
rig.animation_data.action = None
H.update()
res["depsgraph_objects_isolated"] = sorted(o.name for o in H.depsgraph().objects)
res["rig_no_action"] = blocks(lambda: block_frames(scene, NF))

# config keyed (harness method)
new_action(rig, "cfg")
for fr, fac in ((1, 0.0), (21, 1.0)):
    for sp in var["controls"]:
        H.apply_control(rig, sp, fac)
        H.key_control(rig, sp, fr)
first = []
for f in (2, 3, 4, 5, 6):
    t = time.perf_counter(); scene.frame_set(f); first.append(round((time.perf_counter() - t) * 1000, 4))
res["first_5_frame_set_after_keying_ms"] = first
scene.frame_set(1); m1 = H.deform_matrices(rig, dn)
scene.frame_set(21); m21 = H.deform_matrices(rig, dn)
res["eval_proof_config_keyed_deform_move_mm"] = round(H.compare_matrices(m1, m21)["max_translation_mm"], 2)
res["config_keyed"] = blocks(lambda: block_frames(scene, NF))
drop_action(rig)
H.reset_pose(rig)

# all bones keyed
new_action(rig, "all")
key_all(rig)
# put the config motion on top so frames differ
for sp in var["controls"]:
    H.apply_control(rig, sp, 1.0)
    H.key_control(rig, sp, 21)
H.reset_pose(rig)
res["all_bones_keyed"] = blocks(lambda: block_frames(scene, NF))
iso.set(with_meshes=True)
res["depsgraph_objects_with_meshes"] = sorted(o.name for o in H.depsgraph().objects)
res["all_bones_keyed_meshes"] = blocks(lambda: block_frames(scene, NF))
iso.restore()
res["depsgraph_objects_nothing_hidden"] = len(list(H.depsgraph().objects))
res["all_bones_keyed_novis"] = blocks(lambda: block_frames(scene, NF))
iso.set(with_meshes=False)
drop_action(rig)
H.reset_pose(rig)
H.update()

# drags (no animation)
def drag_block(spec):
    def fn():
        seq = [i % 2 for i in range(ND)]
        gc.collect(); gc.disable()
        t = time.perf_counter()
        for k in seq:
            H.apply_control(rig, spec, 1.0 if k else 0.0)
            vl.update()
        dt = time.perf_counter() - t
        gc.enable()
        return dt * 1000.0 / ND
    return fn


dspec = var["controls"][var.get("drag", 0)]
res["drag_config"] = blocks(drag_block(dspec))
res["drag_config_bone"] = dspec["bone"]
# leaf: a bone with no children, not a target of any constraint/driver, prefer a deform bone
targets = set()
for pb in rig.pose.bones:
    for c in pb.constraints:
        for a in ("subtarget", "pole_subtarget"):
            if getattr(c, a, ""):
                targets.add(getattr(c, a))
        if c.type == 'ARMATURE':
            targets.update(t.subtarget for t in c.targets)
for idb in (rig, rig.data):
    if idb.animation_data:
        for fc in idb.animation_data.drivers:
            for v in fc.driver.variables:
                for t in v.targets:
                    if t.bone_target:
                        targets.add(t.bone_target)
                    b = H.bone_from_path(t.data_path)
                    if b:
                        targets.add(b)
leafs = [b.name for b in rig.data.bones if not b.children and b.name not in targets]
leaf = next((n for n in leafs if not rig.pose.bones[n].constraints), leafs[0] if leafs else None)
roots = [b.name for b in rig.data.bones if b.parent is None]
root = max(roots, key=lambda n: len(rig.data.bones[n].children_recursive))
res["drag_leaf_bone"], res["drag_root_bone"] = leaf, root
if leaf:
    res["drag_leaf"] = blocks(drag_block({"bone": leaf, "channel": "location", "axis": "X", "amount": 0.01}))
res["drag_root"] = blocks(drag_block({"bone": root, "channel": "location", "axis": "X", "amount": 0.01}))
H.reset_pose(rig)


def full_tag_block():
    gc.collect(); gc.disable()
    t = time.perf_counter()
    for i in range(ND):
        rig.update_tag()
        vl.update()
    dt = time.perf_counter() - t
    gc.enable()
    return dt * 1000.0 / ND


res["full_tag"] = blocks(full_tag_block)
iso.restore()

# references
for n in (20, 200):
    sc, ob = H.make_reference(n)
    new_action(ob, "ref")
    for f, fac in ((1, 0.0), (21, 1.0)):
        for i in range(n):
            sp = {"bone": "ref%02d" % i, "channel": "rotation", "axis": 0, "amount": 8.0}
            H.apply_control(ob, sp, fac)
            H.key_control(ob, sp, f)
    res["ref%d_frame" % n] = blocks(lambda: block_frames(sc, NF))
    v2 = sc.view_layers[0]

    def ft(ob=ob, v2=v2):
        gc.collect(); gc.disable()
        t = time.perf_counter()
        for i in range(ND):
            ob.update_tag()
            v2.update()
        dt = time.perf_counter() - t
        gc.enable()
        return dt * 1000.0 / ND
    res["ref%d_full_tag" % n] = blocks(ft)
json.dump(res, open(OUT, "w"), indent=1)
print("TIMING DONE", OUT)
