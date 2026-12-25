# SPDX-License-Identifier: GPL-2.0-or-later
import bpy, sys
for f in sys.argv[sys.argv.index("--") + 1:]:
    bpy.ops.wm.open_mainfile(filepath=f)
    for prop in bpy.data.bl_rna.properties:
        if prop.type == 'COLLECTION':
            for i in getattr(bpy.data, prop.identifier):
                ad = getattr(i, "asset_data", None)
                print("ID", prop.identifier, i.name, getattr(i, "filepath", ""), (ad.author, ad.description, ad.copyright, [t.name for t in ad.tags]) if ad else "", {k: str(i[k])[:120] for k in i.keys()} if hasattr(i, "keys") else "")
