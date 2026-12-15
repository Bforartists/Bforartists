# SPDX-License-Identifier: GPL-3.0-or-later
# C: build the arm graph, run it headless, report what comes out.
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import mantis_boot
import arm_graph
mantis_boot.enable(verbose=False)
tree, g, bones = arm_graph.build_arm_tree()
print("GRAPH nodes", len(tree.nodes), "links", len(tree.links))
t0 = time.perf_counter()
try:
    arm_graph.execute(tree)
except Exception as e:
    import traceback; traceback.print_exc()
print("EXEC seconds %.3f" % (time.perf_counter() - t0))
ob = bpy.data.objects.get("Arm")
print("OBJECT", ob, ob and ob.mode)
if ob:
    print("bones", len(ob.data.bones), [b.name for b in ob.data.bones])
    print("constraints", {pb.name: [c.type for c in pb.constraints] for pb in ob.pose.bones if pb.constraints})
    print("drivers", len(ob.animation_data.drivers) if ob.animation_data else 0)
    print("props", {pb.name: dict(pb.items()) for pb in ob.pose.bones if pb.keys()})
    print("collections", [c.name for c in ob.data.collections_all])
