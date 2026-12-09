import bpy
print("version_string:", bpy.app.version_string)
print("build_hash:", bpy.app.build_hash, "build_date:", bpy.app.build_date, bpy.app.build_time)
print("bfa version:", getattr(bpy.app, "bfa_version_string", "n/a"))
