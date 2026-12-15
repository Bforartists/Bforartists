# SPDX-License-Identifier: GPL-3.0-or-later
# A: does Mantis register and enable on this core; what does it leave registered.
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import mantis_boot

print("CORE", bpy.app.version_string, bpy.app.build_hash, "background", bpy.app.background, "online", bpy.app.online_access)
h = {n: len(getattr(bpy.app.handlers, n)) for n in ("depsgraph_update_pre", "depsgraph_update_post", "load_post", "undo_post", "exit_pre", "animation_playback_pre")}
print("HANDLERS before", h)
tm = bpy.app.timers
dt = mantis_boot.enable()
h2 = {n: len(getattr(bpy.app.handlers, n)) for n in h}
print("HANDLERS after", h2)
print("tree types:", [t for t in dir(bpy.types) if t in ("MantisTree", "SchemaTree")])
nodes = [c for c in bpy.types.Node.__subclasses__() if c.__module__.startswith("bl_ext.repos.mantis")]
print("node classes (direct subclasses of Node):", len(nodes))
allnodes = set()
def walk(c):
    for s in c.__subclasses__():
        if getattr(s, "bl_idname", "") and s.__module__.startswith("bl_ext.repos.mantis"):
            allnodes.add(s.bl_idname)
        walk(s)
walk(bpy.types.Node)
print("registered mantis node bl_idnames:", len(allnodes))
sockets = set()
def walks(c):
    for s in c.__subclasses__():
        if getattr(s, "bl_idname", "") and s.__module__.startswith("bl_ext.repos.mantis"):
            sockets.add(s.bl_idname)
        walks(s)
walks(bpy.types.NodeSocket)
print("registered mantis socket types:", len(sockets))
print("operators mantis.*:", sorted(o for o in dir(bpy.ops.mantis)))
t = bpy.data.node_groups.new("T", "MantisTree")
print("tree created:", t.bl_idname, "nodes", len(t.nodes))
print("wheel grandalf importable:", end=" ")
try:
    import grandalf
    print(grandalf.__file__)
except Exception as e:
    print("NO", e)
ext = bpy.context.preferences.extensions.repos
print("repos:", [(r.name, r.directory, r.use_remote_url) for r in ext])
print("user extensions path:", bpy.utils.user_resource('EXTENSIONS'))
