import bpy,sys
print("VERSION",bpy.app.version_string, bpy.app.build_hash)
for r in bpy.context.preferences.extensions.repos: print("REPO",r.module,r.directory)
z=sys.argv[sys.argv.index('--')+1]
print(bpy.ops.extensions.package_install_files(filepath=z,repo='user_default',enable_on_install=True,overwrite=True))
