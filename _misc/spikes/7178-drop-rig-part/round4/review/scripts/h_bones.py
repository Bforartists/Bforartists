# SPDX-License-Identifier: GPL-2.0-or-later
"""Review, headless: world head/tail of the deform bones of every rig in a file, and each bone's direction (unit vector). No GPU."""
import bpy
for r in [o for o in bpy.data.objects if o.type == 'ARMATURE']:
    print("RIG", r.name)
    for b in r.data.bones:
        if b.use_deform or b.name.startswith("SOCK-"):
            h, t = r.matrix_world @ b.head_local, r.matrix_world @ b.tail_local
            d = (t - h).normalized()
            print("   %-24s head %-28s tail %-28s dir %s parent %s" % (b.name, tuple(round(x, 3) for x in h), tuple(round(x, 3) for x in t),
                                                               tuple(round(x, 2) for x in d), b.parent.name if b.parent else None))
