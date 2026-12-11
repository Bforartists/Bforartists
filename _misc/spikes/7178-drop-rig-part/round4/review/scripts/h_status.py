# SPDX-License-Identifier: GPL-2.0-or-later
"""Review, headless: the status-bar text the drop operator writes for the selection-filter refusal, for the add-on copy (arg "orig") or the patched copy
("patched"). set_status is called as a plain function with stand-in objects (no window needed); also the panel's socket kinds on a saved five-part rig."""
import bpy, sys, os
from types import SimpleNamespace
HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(HERE)
which = sys.argv[sys.argv.index("--") + 1]
sys.path.insert(0, os.path.join(R, "work") if which == "orig" else os.path.join(R, "code_patched"))
sys.dont_write_bytecode = True
from bfa_rigging import drop
out = []
ws = SimpleNamespace(status_text_set=lambda t: out.append(t))
ctx = SimpleNamespace(workspace=ws, window_manager=SimpleNamespace(bfa_rig_variant="arm"))
defn = dict(variants=[dict(id="arm", label="Arm (two-bone IK)"), dict(id="chain2", label="Chain")], default="arm")
st = dict(kind="doubtful", target=None, reason="target: selected meshes only (the mesh under the cursor is not selected)")
me = SimpleNamespace(state=st, defn=defn, allowed={"A"})
drop.BFA_RIG_OT_drop_part.set_status(me, ctx)
print("STATUS", which, repr(out[-1]))
socks = drop.find_sockets(bpy.context.scene, "limb_root,digit_root,leg_root,head_root")
import inspect
from bfa_rigging import shelf
src = inspect.getsource(shelf.VIEW3D_PT_bfa_rig_kit.draw)
kinds = [l.strip() for l in src.splitlines() if "find_sockets" in l][0]
print("PANEL", which, kinds[:90], "| sockets of all kinds in this file:", sorted(s["bone"] for s in socks))
