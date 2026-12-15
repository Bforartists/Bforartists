# SPDX-License-Identifier: GPL-3.0-or-later
# B: dump node categories and the sockets of the nodes needed for an arm (read from the live registration).
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import mantis_boot
mantis_boot.enable(verbose=False)
t = bpy.data.node_groups.new("T", "MantisTree")
names = sys.argv[sys.argv.index("--") + 1:] or ["xFormArmatureNode", "xFormBoneNode"]
if names == ["ALL"]:
    import mantis_src_cats  # not used
for n in names:
    nd = t.nodes.new(n)
    print("==", n, "| label:", nd.bl_label)
    for s in nd.inputs:
        dv = getattr(s, "default_value", None)
        try:
            dv = tuple(dv) if hasattr(dv, "__len__") and not isinstance(dv, str) else dv
        except Exception:
            pass
        print("  in :", repr(s.name), s.bl_idname, "multi" if s.is_multi_input else "", "hidden" if s.hide else "", dv)
    for s in nd.outputs:
        print("  out:", repr(s.name), s.bl_idname)
