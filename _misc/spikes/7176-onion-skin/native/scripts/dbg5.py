import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n_common import *
info, rig, targets, keyed = load_real("rain")
vl = bpy.context.view_layer
meshes, others = deps_of(rig)
print("DBG rain", info, "meshes", len(meshes), "in_vl", sum(o.name in vl.objects for o in meshes), "visible_get", sum(o.visible_get() for o in meshes if o.name in vl.objects), "hide_get", sum(o.hide_get() for o in meshes if o.name in vl.objects), "hide_viewport", sum(o.hide_viewport for o in meshes))
r = op("BUILD", object=rig.name); print("DBG native targets", r["targets"])
r = op("FILL", object=rig.name, mode="MESH"); print("DBG verts", r["verts_per_frame"], "hidden_skipped", r["hidden_skipped"])
