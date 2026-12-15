# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Run inside VANILLA Blender: python blender.exe --factory-startup -b --python vanilla_roundtrip.py -- in.blend out.blend flatname
import bpy, sys
args = sys.argv[sys.argv.index("--") + 1:]
src, dst, flat_name = args[0], args[1], args[2]
print("VANILLA_VERSION", bpy.app.version_string, "has_bfa_ops", hasattr(bpy.app, "bfa"))
bpy.ops.wm.open_mainfile(filepath=src)
n0 = len(bpy.data.images)
bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)   # a vanilla user cleaning up
print("VANILLA recursive purge removed", n0 - len(bpy.data.images), "images; left:", sorted(i.name for i in bpy.data.images))
flat = bpy.data.images.get(flat_name)
print("VANILLA flat found:", flat is not None)
ok = True
g = flat["bfa_paint"]
print("VANILLA count", g["count"], "active", g["active"])
for k in sorted(g["layers"].keys()):
    L = g["layers"][k]
    im = L["image"]
    px = tuple(round(x, 3) for x in im.pixels[0:4]) if im else None
    print("VANILLA layer", k, L["name"], im.name if im else None, "users", im.users if im else None, "px0", px,
          "opacity", L["opacity"], "blend", L["blend"], "visible", L["visible"])
    ok &= im is not None
print("VANILLA all pointers valid:", ok)
bpy.ops.wm.save_as_mainfile(filepath=dst)
print("VANILLA saved", dst)
