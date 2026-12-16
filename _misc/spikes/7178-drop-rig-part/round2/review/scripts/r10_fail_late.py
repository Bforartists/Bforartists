"""R10: an error late in a build into an existing armature (the bind step raises, forced): what stays in the stand."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_build import *
import build_part
defn = definition()
rig = bpy.data.objects["Arm"]; body = bpy.data.objects["BIPED Light"]
nd0 = len(rig.animation_data.drivers) if rig.animation_data else 0
b0, c0, g0 = sorted(rig.data.bones.keys()), sorted(rig.data.collections_all.keys()), sorted(body.vertex_groups.keys())
socks = drop.find_sockets(bpy.context.scene, defn["plug"])
sock = [s for s in socks if s["bone"] == "spine_3"][0]
cam = PixCam(body.matrix_world @ Vector((0, 0, 0.9)), 0, 0, "ortho")
o, d = cam.ray_px(*cam.px_of(sock["pos"]))
st = drop.make_state(bpy.context.evaluated_depsgraph_get(), bpy.context.scene, defn, "arm", o, d)
def boom(*a, **k):
    raise RuntimeError("forced error in the bind step")
build_part.bind_mesh = boom
try:
    drop.build_from_state(bpy.context, st, defn); raised = None
except Exception as ex:
    raised = str(ex)
res = dict(raised=raised, mode=bpy.context.mode, bones_added=sorted(set(rig.data.bones.keys()) - set(b0)), collections_added=sorted(set(rig.data.collections_all.keys()) - set(c0)),
           groups_added=sorted(set(body.vertex_groups.keys()) - set(g0)), description_errors=validate(rig)["errors"],
           drivers_before=nd0, drivers_after=len(rig.animation_data.drivers) if rig.animation_data else 0)
write_json("r10_fail_late.json", res)
print("R10", json.dumps(res))
