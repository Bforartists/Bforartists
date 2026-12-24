# SPDX-License-Identifier: GPL-2.0-or-later
"""A (headless): what a saved asset file depends on. -- (the file is opened by run_bfa.sh)"""
import bpy, os
print("DEP file", os.path.basename(bpy.data.filepath), "libraries", len(bpy.data.libraries), "external paths", [os.path.basename(p) for p in bpy.utils.blend_paths()])
for o in bpy.data.objects:
    if o.asset_data is not None:
        print("DEP asset", o.name, o.type, "tags", [t.name for t in o.asset_data.tags], "preview", o.preview.image_size[:] if o.preview else None, "catalog", o.asset_data.catalog_id,
              "shapes", len({p.custom_shape for p in o.pose.bones if p.custom_shape}) if o.type == 'ARMATURE' else 0, "parent", o.parent.name if o.parent else None)
print("DEP objects", [o.name for o in bpy.data.objects][:12])
