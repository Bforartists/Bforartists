# SPDX-License-Identifier: GPL-2.0-or-later
"""a file saved with waiting assets, in plain Blender without the add-on: opens, nothing extra in the scene"""
import bpy, sys
print("RES", bpy.app.version_string, [(o.name, o.type) for o in bpy.data.objects], [k for o in bpy.data.objects for k in o.keys()], [len(o.data.bones) for o in bpy.data.objects if o.type == 'ARMATURE'])
