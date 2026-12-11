# SPDX-License-Identifier: GPL-2.0-or-later
"""Review, headless (no GPU): the proxy cache of the 198k sculpt across drags. A drag is imitated by clearing drop._verified (what DropSession.begin does).
Cases: unchanged mesh (the proxy must be reused), the object moved, a few vertices of the mesh data moved (an edit), the mesh posed by a kit rig built on it
(the evaluated mesh changes); and after each, whether a search still finds the arm and where its root is."""
import bpy, sys, os, json, time
import numpy as np
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.join(os.path.dirname(HERE), "work")
sys.path.insert(0, W)
sys.dont_write_bytecode = True
from bfa_rigging import drop
obj = bpy.data.objects["Mirrored skin modifier mesh.001__0.001"]
bpy.data.objects["Mirrored skin modifier mesh__0.001"].hide_set(True)
defn = drop.read_definition_from_file(os.path.join(W, "bfa_rigging", "parts.blend"), "Part Arm")


def hover(label):
    drop._verified.clear()
    n0 = len(drop.CACHE_LOG)
    dg = bpy.context.evaluated_depsgraph_get()
    t0 = time.perf_counter()
    c = drop.get_cache(dg, obj)
    ms = (time.perf_counter() - t0) * 1000
    rebuilt = len(drop.CACHE_LOG) > n0
    # a search from the side of the upper arm
    n = len(obj.data.vertices)
    ev = obj.evaluated_get(dg); me = ev.to_mesh()
    co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co); ev.to_mesh_clear()
    M = np.array(obj.matrix_world); w = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    top = w[np.argmax(w[:, 2])]
    aim = Vector(top) - Vector((0, 0, 0.15))
    d = Vector((0, 1, 0))
    st = drop.make_state(dg, bpy.context.scene, defn, "arm", aim - d * 3.0, d, max_radius=0.3)
    t = st.get("tube") or {}
    print("HOVER %-34s cache %s in %6.1f ms  search: %s %s  root %s" % (label, "REBUILT" if rebuilt else "reused ", ms, st.get("kind"), (st.get("reason") or "")[:50],
                                                                     tuple(round(x, 3) for x in t["joints"][0][1]) if t.get("joints") else None))
    return st


st = hover("first hover")
hover("second drag, unchanged")
obj.location.x += 0.05; bpy.context.view_layer.update()
hover("object moved 5 cm")
obj.location.x -= 0.05; bpy.context.view_layer.update()
hover("moved back")
v = obj.data.vertices
for i in range(0, len(v), 50):
    v[i].co.z += 0.002
obj.data.update(); bpy.context.view_layer.update()
hover("every 50th vertex raised 2 mm")
for i in range(0, len(v), 50):
    v[i].co.z -= 0.002
obj.data.update(); bpy.context.view_layer.update()
hover("vertices back")
# a rig on it, then a pose
st = hover("before the build")
rep = drop.build_from_state(bpy.context, st, defn)
rig = bpy.data.objects[rep["armature"]]
hover("after the build (bound, rest pose)")
pb = rig.pose.bones["ik_hand.L"]
pb.location = (0.3, 0.0, 0.3)
bpy.context.view_layer.update()
hover("posed (IK hand moved)")
