# What it is: does the stored ring mark do what the envelope radius cannot (#7356 review)? Parts:
#   life  - first run, second run, drag, thicker body, joint moved, default valued ring, applied scale, siblings
#   save  - writes tmp/mark.blend with dragged rings;  open - loads it (any program), edits it, saves it again
#   back  - loads it once more and weights it. Must never: write outside review/tmp.
import os, sys
REV = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); FINAL = os.path.dirname(REV)
sys.path.insert(0, os.path.join(FINAL, "methods")); sys.path.insert(1, os.path.join(FINAL, "tests"))
import bpy, numpy as np
part = sys.argv[sys.argv.index("--") + 1]; FILE = os.path.join(REV, "tmp", "mark.blend")
MARK = "volume_ring"
marks = lambda arm: {b.name: round(b[MARK], 3) for b in arm.data.bones if MARK in b}
def edit(arm, fn):
    bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="EDIT"); fn(arm.data.edit_bones); bpy.ops.object.mode_set(mode="OBJECT")
def tube(a, b, r, seg=24, rings=80):
    x = np.linspace(a, b, rings + 1); t = np.arange(seg) * 2 * np.pi / seg
    v = [(p, r * np.cos(q), r * np.sin(q)) for p in x for q in t]
    f = [[k*seg+s, (k+1)*seg+s, (k+1)*seg+(s+1) % seg, k*seg+(s+1) % seg] for k in range(rings) for s in range(seg)]
    return v, [q[::-1] for q in f] + [list(range(seg)), [rings*seg+s for s in range(seg)][::-1]]
def scene(L=1.0):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    v, f = tube(-2*L, 2*L, .25*L); me = bpy.data.meshes.new("t"); me.from_pydata(v, [], f); me.update()
    ob = bpy.data.objects.new("t", me); bpy.context.scene.collection.objects.link(ob)
    ad = bpy.data.armatures.new("a"); arm = bpy.data.objects.new("a", ad); bpy.context.scene.collection.objects.link(arm)
    def make(e):
        last = None
        for i, n in enumerate("abcd"):
            b = e.new(n); b.head, b.tail = ((i-2)*L, 0, 0), ((i-1)*L, 0, 0)
            if last: b.parent, b.use_connect = last, True
            last = b
    edit(arm, make); return ob, arm
if part == "open":
    bpy.ops.wm.open_mainfile(filepath=FILE); arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    print(bpy.app.version_string, "loaded", marks(arm))
    def nothing(e): pass
    edit(arm, nothing); print("  after an Edit Mode round trip", marks(arm))
    def rename(e): e["b"].name = "arm.L"
    edit(arm, rename); print("  after a rename", marks(arm))
    bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="EDIT")
    for b in arm.data.edit_bones: b.select = b.select_head = b.select_tail = b.name == "c"
    try: print("  subdivide c", bpy.ops.armature.subdivide())
    except Exception as x: print("  subdivide failed", str(x)[:100])
    bpy.ops.object.mode_set(mode="OBJECT"); print("  after subdividing c", marks(arm), [b.name for b in arm.data.bones])
    bpy.ops.wm.save_as_mainfile(filepath=FILE); print("  saved"); sys.exit(0)
import controls, volume_weights
VW = volume_weights.compute_weights
def drag(ob, arm, **kw):
    s = controls.Session([ob], arm, volume_weights.DEFAULTS)
    for n, f in kw.items(): s.drag(n, f * next(j for j in s.joints if j["name"] == n)["body"])
    return s
if part in ("save", "back"):
    if part == "save":
        ob, arm = scene(); drag(ob, arm, b=2.0, c=0.5); VW(ob, arm)
        np.save(os.path.join(REV, "tmp", "mark.npy"), controls.read_groups([ob], list("abcd")))
        bpy.ops.wm.save_as_mainfile(filepath=FILE); print("saved with", marks(arm))
    else:
        bpy.ops.wm.open_mainfile(filepath=FILE); arm = next(o for o in bpy.data.objects if o.type == "ARMATURE"); ob = next(o for o in bpy.data.objects if o.type == "MESH")
        r = VW(ob, arm); print("back in", bpy.app.version_string, marks(arm), "kept", r["rings_kept_names"], r["path"])
    sys.exit(0)
for mode in ("marked", "auto"):
    volume_weights.DEFAULTS["radii"] = mode; print("== radii", mode)
    kept = lambda r: r["rings_kept_names"]
    ob, arm = scene(); r = VW(ob, arm); r2 = VW(ob, arm); print("run 1 and 2 keep", kept(r), kept(r2), r2["path"])
    s = drag(ob, arm, c=2.0); want = s.weights(); r = VW(ob, arm); w = controls.read_groups([ob], list("abcd"))
    print("drag c to 2x: next run keeps", kept(r), "largest difference to the drag %.4f" % np.abs(w - want).max(), marks(arm))
    for v in ob.data.vertices: v.co.y *= 1.3; v.co.z *= 1.3
    ob.data.update(); r = VW(ob, arm); print("body 1.3 x thicker: keeps", kept(r), "factors", [round(f, 2) for f in controls.Rings([ob], arm, volume_weights.DEFAULTS).factors])
    ob, arm = scene(); VW(ob, arm); drag(ob, arm, c=2.0)
    bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="EDIT")
    for b in arm.data.edit_bones: b.select = b.select_head = b.select_tail = False
    arm.data.edit_bones["c"].select_tail = True; arm.data.edit_bones["d"].select_head = True
    bpy.ops.transform.translate(value=(.4, 0, 0)); bpy.ops.object.mode_set(mode="OBJECT")
    R = controls.Rings([ob], arm, volume_weights.DEFAULTS); print("joint c/d moved 0.4: keeps", R.kept, "factors", [round(f, 2) for f in R.factors])
    ob, arm = scene(); VW(ob, arm); drag(ob, arm, c=0.1 / 0.2489); print("ring dragged to exactly 0.1: keeps", kept(VW(ob, arm)))
    ob, arm = scene(); drag(ob, arm, c=2.0); drag(ob, arm, c=1.0); print("dragged and put back: keeps", kept(VW(ob, arm)), marks(arm))
    for size in (.01, 100.):
        ob, arm = scene(size)
        for b in arm.data.bones: b.head_radius, b.tail_radius = .1 * size * 1.7, .05 * size
        r = VW(ob, arm); a = kept(r); drag(ob, arm, c=2.0); print("size %g, foreign radii: keeps %s; after a drag %s" % (size, a, kept(VW(ob, arm))))
r = VW(ob, arm, {"radii": "measure"}); print("measure: keeps", kept(r), "marks left", marks(arm))
ob, arm = scene(); a = [b.head_radius for b in arm.data.bones]; volume_weights.DEFAULTS["radii"] = "marked"; VW(ob, arm); x = controls.read_groups([ob], list("abcd"))
ob, arm = scene(); VW(ob, arm, {"write_radii": False}); print("write_radii off: radii changed", a != [b.head_radius for b in arm.data.bones], "weights differ by %.6f" % np.abs(x - controls.read_groups([ob], list("abcd"))).max())
arm.data.bones["c"][MARK] = "text"; arm.data.bones["b"][MARK] = -1.0; arm.data.bones["d"][MARK] = float("nan"); print("nonsense in the property: keeps", kept(VW(ob, arm)))
