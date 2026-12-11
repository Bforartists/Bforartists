# SPDX-License-Identifier: GPL-2.0-or-later
"""M2: a second part on the first arm's wrist socket with no mesh limb found there (socket-only build, the wrist socket carries no side): regression of a crash found by the review re-run."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *
import traceback
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "torso_socket.blend"))
drop.register(); ops.register()
defn = definition()
rig = bpy.data.objects["Arm"]; body = bpy.data.objects["BIPED Light"]
sock = [s for s in drop.find_sockets(bpy.context.scene, defn["plug"]) if s["bone"] == "spine_3"][0]
view = HV.MatView("front", body.matrix_world @ Vector((0, 0, 0.9)), False)
o, d = view.ray_at(view.project(sock["pos"]))
st, rep = release_ray(o, d, defn, "arm")
print("first", rep is not None)
socks = drop.find_sockets(bpy.context.scene, defn["plug"])
w = [s for s in socks if s["kind"] == "digit_root"][0]
i = socks.index(w)
st2 = dict(kind="ok", tube=drop.socket_only_tube(w, "arm"), sockets=socks, socket_index=i, reason="", variant="arm", ray=(o, d))
try:
    rep2 = drop.build_from_state(bpy.context, st2, defn)
    print("second built", len(rig.data.bones))
    write_json("m2_wrist.json", dict(built=True, bones=len(rig.data.bones), second_suffix=rep2["suffix"], parent_of_root=[b.parent.name for b in rig.data.bones if b.name.endswith(rep2["suffix"]) and b.parent and b.parent.name == w["bone"]][:3]))
except Exception:
    traceback.print_exc()
    write_json("m2_wrist.json", dict(built=False, error=traceback.format_exc()[-300:]))
