import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import numpy as np
from bfa_rigging import guess as G
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "arms_test.blend"))
o = bpy.data.objects["Plate_Prosthetic_Mat_0"]
g = G.tree_guess(o, "arm", depsgraph=bpy.context.evaluated_depsgraph_get())
print("NOTES", g["notes"])
tree = G.tree_of(o)
hand = G._pick(tree["nodes"], G.NAME_WORDS["arm"]["hand"], [])
wr = G._pick(tree["nodes"], G.NAME_WORDS["arm"]["wrist"], [])
print("hand", hand.name, "wrist", wr.name, [m.name for m in G._subtree(hand, tree["nodes"]) if m.type=='MESH'], [m.name for m in G._subtree(wr, tree["nodes"]) if m.type=='MESH'])
below=[m for m in G._subtree(hand, tree["nodes"]) if m.type=='MESH']
A=[m for m in G._subtree(wr, tree["nodes"]) if m.type=='MESH' and m not in below]
print(G.seam_point(A, below))
