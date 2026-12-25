# Issue #7356 review E: scene left as found, and awkward inputs. Each case prints problems found.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
H0 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(H0), "methods"))
from rlib import *; import traceback
import native_repaired as nr
from mathutils import Euler
print("METHOD", nr.__file__)
V, P, B = arm_shape()
n = len(V)
LAYER = np.vstack([V, V[: n] + 0.0])  # a covering sleeve, so that the piece repair runs too
c = np.array([0, 0, 1.4])
sl = V.copy(); ctr = np.repeat(V.reshape(-1, 16, 3).mean(1), 16, 0); sl = ctr + (sl - ctr) * 1.25
SV = np.vstack([V, sl]); SP = P + [[i + n for i in p] for p in P[:-2]]


def snap(objs):
    d = {"counts": {k: len(getattr(bpy.data, k)) for k in ("objects", "meshes", "armatures", "shape_keys", "actions", "collections", "materials")},
         "sel": sorted(o.name for o in bpy.context.view_layer.objects if o.select_get()),
         "act": getattr(bpy.context.view_layer.objects.active, "name", None), "mode": bpy.context.mode}
    for o in objs:
        d[o.name] = dict(mw=[round(x, 6) for r in o.matrix_world for x in r], basis=[round(x, 6) for r in o.matrix_basis for x in r],
                         par=o.parent and o.parent.name, hide=(o.hide_viewport, o.hide_get(), o.hide_select))
        if o.type == "MESH":
            co = np.empty(len(o.data.vertices) * 3, F); o.data.vertices.foreach_get("co", co)
            d[o.name].update(co=co.tobytes(), mods=[(m.name, m.type) for m in o.modifiers if m.type != "ARMATURE"], keys=o.data.shape_keys and [k.name for k in o.data.shape_keys.key_blocks],
                             extra=[g.name for g in o.vertex_groups if g.name == "extra"])
        else:
            d[o.name]["pose"] = [tuple(round(x, 5) for r in p.matrix for x in r) for p in o.pose.bones]
    return d


def ref_native(V, P, mat=None, prep=None):
    ob, ao = build(V, P, B, mat); prep and prep(ob, ao); bpy.context.view_layer.update(); return native(ob, ao)


out = {}
def case(name, make, opt=None, ref=None, twice=False):
    try:
        objs, ao = make(); bpy.context.view_layer.update(); lst = objs if isinstance(objs, list) else [objs]
        a = snap(lst + [ao]); r = nr.compute_weights(objs, ao, opt); bpy.context.view_layer.update()
        if twice: r = nr.compute_weights(objs, ao, opt)
        b = snap(lst + [ao]); bad = [k if not isinstance(a[k], dict) else k + ":" + ",".join(q for q in a[k] if a[k][q] != b[k][q]) for k in a if a[k] != b[k]]
        mods = [[m.type for m in o.modifiers].count("ARMATURE") for o in lst]
        res = dict(ok=r["ok"], msg=r["message"], changed=bad, armature_mods=mods)
        if ref is not None: res["vs_ref"] = cmp(np.vstack([weights(o, ao) for o in lst]), np.minimum(ref(), 1) if callable(ref) else np.minimum(ref, 1))
    except Exception as e:
        res = dict(CRASH=repr(e), left_objects=[o.name for o in bpy.data.objects]); traceback.print_exc()
    out[name] = res; print("@@", name, res, flush=True)

R = lambda **k: Matrix.LocRotScale(k.get("loc", (0, 0, 0)), Euler(k.get("rot", (0, 0, 0))), Vector(k.get("scale", (1, 1, 1))))
def simple(V=V, P=P, mat=None, prep=None):
    def f():
        ob, ao = build(V, P, B, mat); prep and prep(ob, ao); return ob, ao
    return f
W0 = ref_native(V, P)
case("plain", simple(), ref=W0)
case("sleeve (pieces repair runs)", simple(SV, SP))
case("tiny (scale repair runs)", simple(V, P, R(scale=(.001,) * 3)), ref=W0)
def sk(ob, ao):
    ob.shape_key_add(name="Basis"); k = ob.shape_key_add(name="smile", from_mix=False); k.value = 1
    for i in range(50): k.data[i].co.z += .3
case("shape keys, value 1", simple(prep=sk), ref=lambda: W0)
case("shape keys + sleeve", simple(SV, SP, prep=sk))
def subs(ob, ao): ob.modifiers.new("s", "SUBSURF")
Ws = ref_native(V, P, None, subs)
case("subdivision", simple(prep=subs), ref=Ws)
def mirror(ob, ao): ob.modifiers.new("m", "MIRROR"); ob.modifiers.new("d", "SOLIDIFY")
case("mirror + solidify", simple(prep=mirror), ref=W0)
def vg(ob, ao):
    e = ob.vertex_groups.new(name="extra"); e.add([1, 2, 3], .7, "REPLACE"); ob.vertex_groups.new(name="fore").add(range(n), .9, "REPLACE")
case("extra group, stale 'fore' group", simple(prep=vg), ref=W0)
case("run twice", simple(), ref=W0, twice=True)
M = R(loc=(1, 2, 3), rot=(.3, .8, -1), scale=(1, 2, .5))
case("rotated, uneven scale", simple(mat=M), ref=lambda: ref_native(V, P, M))
case("negative scale", simple(mat=R(scale=(-1, 1, 1))), ref=lambda: ref_native(V, P, R(scale=(-1, 1, 1))))
def par(ob, ao):
    e = bpy.data.objects.new("e", None); bpy.context.scene.collection.objects.link(e); e.matrix_world = M; bpy.context.view_layer.update(); ob.parent = e; ao.parent = e
case("both parented to a rotated empty", simple(prep=par), ref=lambda: ref_native(V, P, None, par))
case("same, tiny and centred", simple(mat=R(scale=(.001,) * 3), prep=par), {"centre": True})
def con(ob, ao):
    e = bpy.data.objects.new("e", None); bpy.context.scene.collection.objects.link(e); e.location = (3, 0, 0)
    for o in (ob, ao): k = o.constraints.new("CHILD_OF"); k.target = e; k.inverse_matrix = Matrix()
case("constrained", simple(prep=con), ref=lambda: ref_native(V, P, None, con))
def pose(ob, ao): ao.pose.bones["fore"].rotation_mode = "XYZ"; ao.pose.bones["fore"].rotation_euler = (1, 0, 0)
case("armature is posed", simple(prep=pose), ref=lambda: ref_native(V, P, None, pose))
def hid(ob, ao): ob.hide_set(True); ob.hide_viewport = True
case("mesh hidden", simple(prep=hid), ref=W0)
def hida(ob, ao): ao.hide_set(True)
case("armature hidden", simple(prep=hida), ref=W0)
def pm(ob, ao): bpy.context.view_layer.objects.active = ao; bpy.ops.object.mode_set(mode="POSE")
case("armature in pose mode", simple(prep=pm), ref=W0)
def col(ob, ao):
    k = bpy.data.collections.new("K"); bpy.context.scene.collection.children.link(k); k.objects.link(ob); bpy.context.scene.collection.objects.unlink(ob); bpy.context.view_layer.layer_collection.children["K"].exclude = True
case("mesh in a switched off collection", simple(prep=col), ref=W0)
def lst():
    ob, ao = build(V, P, B); me = bpy.data.meshes.new("s"); me.from_pydata(sl.tolist(), [], P[:-2]); s = bpy.data.objects.new("s", me); bpy.context.scene.collection.objects.link(s); return [ob, s], ao
case("list: arm and sleeve", lst)
def lst2():
    o, ao = lst(); e = bpy.data.objects.new("empty", bpy.data.meshes.new("empty")); bpy.context.scene.collection.objects.link(e); return o + [e], ao
case("list with an empty mesh", lst2)
def lst3():
    o, ao = lst(); me = bpy.data.meshes.new("w"); me.from_pydata([(0, 0, 1.6), (.1, 0, 1.6), (.2, 0, 1.6)], [(0, 1), (1, 2)], []); w = bpy.data.objects.new("wire", me); bpy.context.scene.collection.objects.link(w); return o + [w], ao
case("list with an edges only mesh", lst3)
def lst4():
    ob, ao = build(V, P, B); d = ob.copy(); d.location = (0, 0, .001); bpy.context.scene.collection.objects.link(d); return [ob, d], ao
case("list: two objects sharing one mesh", lst4)
def nodef(ob, ao):
    for b in ao.data.bones: b.use_deform = False
case("no deforming bones", simple(prep=nodef))
case("points only on tiny doubles", lambda: build(np.vstack([V, [[1e-14, 0, 0], [0, 1e-14, 0], [0, 0, 1e-14]]]), P + [[n, n + 1, n + 2]], B))
case("tiny doubles 1e-9", lambda: build(np.vstack([V, [[1e-9, 0, 0], [0, 1e-9, 0], [0, 0, 1e-9]]]), P + [[n, n + 1, n + 2]], B))
case("not a number point", lambda: build(np.vstack([V, [[float("nan")] * 3]]), P, B))
case("centre option, 100 m away", simple(mat=R(loc=(100, 100, 0))), {"centre": True}, ref=W0)
case("pieces always, sleeve", simple(SV, SP), {"pieces": "always"})
save("e_hygiene_%s.json" % ("patched" if "patched" in sys.argv else "delivered"), out)
