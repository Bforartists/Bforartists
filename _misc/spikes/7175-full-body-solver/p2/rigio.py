"""Opening the library rigs (read only) and small shared helpers. Not run directly."""
import bpy, sys, os

def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

LIB = r"D:\LIBRARY\RIGS"
RIGS = {
    "plainskel":     dict(path=LIB + r"\plain_skeleton\plain_skeleton.fbx", kind="fbx"),
    "sky":     dict(path=LIB + r"\animation_fundamental_rigs_release_01\sky.blend", kind="blend"),
    "rain":    dict(path=LIB + r"\Rain v2\rain_v2.1.blend", kind="blend"),
    "cartoon": dict(path=LIB + r"\Fantasy Cartoon Character CC-BY Shadosk\cartoon_character.blend", kind="blend"),
    "gamechar":  dict(path=LIB + r"\game character rig\game-character.blend", kind="blend"),
    "mrb":     dict(path=LIB + r"\MrBHead.blend", kind="blend"),
}

def open_rig(key, src=None):
    """Load the rig file into this session (never saved). Returns a small info dict."""
    r = RIGS[key]; path = src or r["path"]
    info = dict(path=path, kind=r["kind"])
    if r["kind"] == "blend":
        try:
            bpy.ops.wm.open_mainfile(filepath=path, load_ui=False, use_scripts=False)
            info["opened_via"] = "wm.open_mainfile"
        except Exception as e:
            # the file cannot be opened as a whole in this build (interface / global data); read the data blocks only
            # (no interface, no scripts run): objects with their dependencies, plus the text blocks
            info["open_mainfile_error"] = str(e).splitlines()[0][:200]
            with bpy.data.libraries.load(path, link=False) as (src, dst):
                info["datablocks_in_file"] = dict(objects=len(src.objects), armatures=len(src.armatures), meshes=len(src.meshes), texts=list(src.texts),
                                                  actions=len(src.actions), collections=len(src.collections), materials=len(src.materials), node_groups=len(src.node_groups))
                dst.objects = list(src.objects); dst.texts = list(src.texts)
            sc = bpy.context.scene
            for o in bpy.data.objects:
                if len(o.users_collection) == 0:
                    try: sc.collection.objects.link(o)
                    except RuntimeError: pass
            info["opened_via"] = "libraries.load (data blocks only)"
    else:
        for o in list(bpy.data.objects): bpy.data.objects.remove(o)
        before = set(bpy.data.objects)
        ok = None
        for opn in ("import_scene.fbx", "wm.fbx_import"):
            grp, fn = opn.split(".")
            if hasattr(getattr(bpy.ops, grp), fn):
                try:
                    getattr(getattr(bpy.ops, grp), fn)(filepath=path); ok = opn; break
                except Exception as e:
                    info["import_error_" + opn] = str(e)[:200]
        info["fbx_operator"] = ok
    return info

def find_armature(prefer=None):
    """The character armature: the armature object with the most deform bones (or the named one)."""
    arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    if prefer:
        for o in arms:
            if o.name == prefer: return o
    arms.sort(key=lambda o: (-sum(b.use_deform for b in o.data.bones), -len(o.data.bones)))
    return arms[0] if arms else None
