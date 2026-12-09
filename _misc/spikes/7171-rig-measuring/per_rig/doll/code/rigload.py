"""Opening the library rigs read-only (never saved) and helper to find the character armature. Rig names live HERE, not in measure.py."""
import bpy, sys, os

LIB = "D:/LIBRARY/RIGS"
W = "D:/bfa_spikes_work/7171-measure"
RIGS = {
    "sky":     dict(path=LIB + "/animation_fundamental_rigs_release_01/sky.blend", kind="blend"),
    "rain":    dict(path=LIB + "/Rain v2/rain_v2.1.blend1", kind="blend"),     # the .blend does not open as a whole in this build ("Corrupt .blend file"); the .blend1 does
    "cartoon": dict(path=LIB + "/Fantasy Cartoon Character CC-BY Shadosk/cartoon_character.blend", kind="blend"),
    "mrb":     dict(path=LIB + "/MrBHead-CC0.blend", kind="blend"),
    "doll":    dict(path=LIB + "/woodendoll-characterCC-BY_DUDEgram.blend", kind="blend"),
    "doll1":   dict(path=LIB + "/woodendoll-characterCC-BY_DUDEgram.blend1", kind="blend"),
    "bm_jack": dict(path=LIB + "/Body Mechanics Rigs CC0.blend", kind="blend", arm="Jack Controls"),
    "bm_jill": dict(path=LIB + "/Body Mechanics Rigs CC0.blend", kind="blend", arm="Jill Controls"),
    "mixamo":  dict(path=LIB + "/Mixamo/xbot.fbx", kind="fbx"),
    "rigify":  dict(path=W + "/rigs/rigify_human.blend", kind="blend"),
}

def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

def _walk(lc):
    yield lc
    for c in lc.children: yield from _walk(c)

def open_rig(key):
    r = RIGS[key]; path = r["path"]; info = dict(key=key, path=path)
    if r["kind"] == "blend":
        try:
            bpy.ops.wm.open_mainfile(filepath=path, load_ui=False, use_scripts=False)
            info["opened_via"] = "wm.open_mainfile"
        except Exception as e:
            info["open_mainfile_error"] = str(e).splitlines()[0][:160]
            with bpy.data.libraries.load(path, link=False) as (src, dst):
                dst.objects = list(src.objects)
            sc = bpy.context.scene
            for o in bpy.data.objects:
                if len(o.users_collection) == 0:
                    try: sc.collection.objects.link(o)
                    except RuntimeError: pass
            info["opened_via"] = "libraries.load (data blocks only, no UI)"
    else:
        for o in list(bpy.data.objects): bpy.data.objects.remove(o)
        bpy.ops.wm.fbx_import(filepath=path) if hasattr(bpy.ops.wm, "fbx_import") else bpy.ops.import_scene.fbx(filepath=path)
        info["opened_via"] = "wm.fbx_import"
    if key == "bm_jill":      # Jill's collections are excluded in the file; in memory: Jack off, Jill on
        L = {lc.name: lc for lc in _walk(bpy.context.view_layer.layer_collection)}
        for n in ("Jack Model", "Jack Rig"): L[n].exclude = True
        for n in ("Jill Model", "Jill Rig"): L[n].exclude = False
        info["isolation"] = "Jack collections excluded, Jill included (in memory)"
    bpy.context.view_layer.update()
    return info

def find_armature(prefer=None):
    arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    if prefer:
        for o in arms:
            if o.name == prefer: return o
    arms.sort(key=lambda o: (-sum(b.use_deform for b in o.data.bones), -len(o.data.bones)))
    return arms[0] if arms else None
