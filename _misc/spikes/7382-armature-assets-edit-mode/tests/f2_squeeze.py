# SPDX-License-Identifier: GPL-2.0-or-later
"""F2 (headless, #7382 fix round): the arm on the torso rig's chest socket, as it comes and with F (root end flipped): what the drop says and how long the limb is."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *
import bfa_rigging
bfa_rigging.register()
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "torso_socket.blend"))
defn = drop.read_definition_from_file(ASSET, "Part Arm")
dg = bpy.context.evaluated_depsgraph_get()
sockets = drop.find_sockets(bpy.context.scene, defn["plug"])
for s in sockets:
    view = HV.MatView("front", s["pos"], True, dist=5.0)
    o, d = view.ray_at(view.project(s["pos"]))
    for flip in (False, True):
        drop._guess_memo.clear()
        st = drop.make_state(dg, bpy.context.scene, defn, "arm", o, d, flip=flip)
        t = st.get("tube") or {}
        print("F2", s["label"], "F" if flip else " ", st["kind"], "length mm", round(1000 * t.get("length", 0)), "socket", st.get("socket_index"), "adjust", st.get("needs_adjust"), st.get("reason", "")[:110])
