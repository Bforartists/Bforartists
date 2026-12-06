"""Install the two retarget extensions into the private review extension repo and record which files appear in the
private user resources folder when each is enabled (side finding: Retarget writes presets on enable)."""
import bpy, sys, os, addon_utils, json
RES = os.environ['BLENDER_USER_RESOURCES']
def tree():
    out = set()
    for r, ds, fs in os.walk(RES):
        if 'extensions' in r.replace('\\', '/').split('/'): continue   # the installed packages themselves
        for f in fs: out.add(os.path.relpath(os.path.join(r, f), RES))
    return out
zips = sys.argv[sys.argv.index('--') + 1:]
log = dict(user_resources=RES)
for z in zips:
    r = bpy.ops.extensions.package_install_files(filepath=z, repo='user_default', enable_on_install=False, overwrite=True)
    log.setdefault('installed', []).append([z, list(r)])
for mod in ('bl_ext.user_default.bulletproof_retarget', 'bl_ext.user_default.retarget'):
    before = tree()
    ok = addon_utils.enable(mod, default_set=True, persistent=False)
    after = tree()
    log[mod] = dict(enabled=bool(ok), new_files=sorted(after - before))
    # does it write again when enabled a second time (after deleting nothing)?
    addon_utils.disable(mod, default_set=True)
    b2 = tree(); addon_utils.enable(mod, default_set=True, persistent=False); log[mod]['second_enable_new_files'] = sorted(tree() - b2)
    # default_set=False path (the one the first report found failing for Rigify)
    addon_utils.disable(mod, default_set=True)
    try:
        ok2 = addon_utils.enable(mod, default_set=False, persistent=False, handle_error=lambda e: log[mod].setdefault('default_set_false_error', repr(e)))
        log[mod]['default_set_false_enabled'] = bool(ok2)
    except Exception as e:
        log[mod]['default_set_false_error'] = repr(e)
json.dump(log, open(sys.argv[sys.argv.index('--') - 1].replace('install_and_presets.py', '') + '../results/install_and_presets.json', 'w'), indent=1)
print(json.dumps(log, indent=1)[:3000])
