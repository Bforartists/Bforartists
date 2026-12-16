"""R3b: which non-mesh objects does scene.ray_cast return, and does the prototype's body rule survive them?
A large object of each kind is put in front of the light biped's left shoulder, one at a time. args: <out json>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_common import *
out_path = argv()[0]
sys.path.insert(0, argv()[1] if len(argv()) > 1 else CODE)
import placement
import bfa_rig_drop as rd
out_path = argv()[0]
sc = bpy.context.scene
body = bpy.data.objects["BIPED Light"]
MW = body.matrix_world
shoulder = MW @ Vector((0.195, 0, 1.415))
with bpy.data.libraries.load(os.path.join(WORK, "assets", "rig_parts.blend"), link=False) as (src, dst):
    dst.objects = ["Part Arm"]
tpl = rd.template_from(rd.definition_from_object(dst.objects[0]))

def make(kind):
    if kind == "text":
        cu = bpy.data.curves.new("rv", 'FONT'); cu.body = "MMMM"; cu.extrude = 0.05; cu.size = 0.6
        o = bpy.data.objects.new("rv_" + kind, cu); o.rotation_euler = (1.5708, 0, 0)
        o.location = shoulder + Vector((-0.5, -0.5, -0.2))
    elif kind == "curve_bevel":
        cu = bpy.data.curves.new("rv", 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 0.1
        sp = cu.splines.new('POLY'); sp.points.add(1)
        sp.points[0].co = (-0.5, 0, 0, 1); sp.points[1].co = (0.5, 0, 0, 1)
        o = bpy.data.objects.new("rv_" + kind, cu); o.location = shoulder + Vector((0, -0.5, 0))
    elif kind == "surface_plane_mesh":
        me = bpy.data.meshes.new("rv"); me.from_pydata([(-.5, 0, -.5), (.5, 0, -.5), (.5, 0, .5), (-.5, 0, .5)], [], [(0, 1, 2, 3)])
        o = bpy.data.objects.new("rv_" + kind, me); o.location = shoulder + Vector((0, -0.5, 0))
    elif kind == "metaball":
        mb = bpy.data.metaballs.new("rv"); e = mb.elements.new(); e.radius = 0.3
        o = bpy.data.objects.new("rv_" + kind, mb); o.location = shoulder + Vector((0, -0.5, 0))
    sc.collection.objects.link(o)
    return o

res = {}
for kind in ("text", "curve_bevel", "metaball", "surface_plane_mesh"):
    o = make(kind)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    v = PixView(MW @ Vector((0, 0, 1.2)), (0, -1, 0), (0, 0, 1), persp=False)
    xy = v.project(shoulder)
    h = sc.ray_cast(dg, *v.ray_at(xy))
    row = dict(first_hit=h[4].name if h[0] else None, eval_data_type=type(o.evaluated_get(dg).data).__name__)
    try:
        r = placement.place_part(dg, v, xy, tpl)
        row["place_part"] = "state %s, object %s, shoulder error %.1f mm" % (r["state"], r["object"].name if r["object"] else None,
                                                                            (r["markers"]["shoulder"]["pos"] - shoulder).length * 1000 if r["markers"] else -1)
    except Exception as ex:
        row["place_part"] = "raises %s: %s" % (type(ex).__name__, ex)
    res[kind] = row
    print("R3b", kind, row)
    bpy.data.objects.remove(o)
dump(out_path, res)
