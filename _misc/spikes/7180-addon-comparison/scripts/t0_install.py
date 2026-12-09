import bpy,sys
print("VERSION",bpy.app.version_string)
for r in bpy.context.preferences.extensions.repos: print("REPO",r.name,r.use_remote_url,r.directory)
zips=sys.argv[sys.argv.index('--')+1:]
for z in zips:
    try:
        r=bpy.ops.extensions.package_install_files(filepath=z,repo='user_default',enable_on_install=True,overwrite=True)
        print("INSTALL",z,r)
    except Exception as e: print("INSTALL FAIL",z,e)
import addon_utils
print([m.__name__ for m in addon_utils.modules() if 'retarget' in m.__name__ or 'motion' in m.__name__])
print([a for a in bpy.context.preferences.addons.keys()])
bpy.ops.wm.save_userpref() if False else None
