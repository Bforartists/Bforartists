"""Wrapper: register the bodymech keys in rigio.RIGS at runtime (rigio.py is shared and stays untouched), then run another script.
Run: bforartists.exe -b --factory-startup --python bodymech/kw.py -- <real script (relative to p2)> <args of that script...>
The file is opened from the working copy p2/work/bodymech.blend (copy of the library file), never from D:.
Env BM_ARM = armature object name to use (find_armature(prefer) is applied by patching rigio.find_armature)."""
import sys, os, runpy
HERE = os.path.dirname(os.path.abspath(__file__)); P2 = os.path.dirname(HERE)
sys.path.insert(0, P2); sys.path.insert(0, os.path.dirname(P2))
import rigio, bpy
WORK = os.path.join(P2, "work", "bodymech.blend")
for k in ("bodymech", "bodymech2", "bodymech3"):
    rigio.RIGS[k] = dict(path=WORK, kind="blend")
_oo = rigio.open_rig
def open_rig(key, src=None):
    """open as usual, then (in memory only) isolate the rig under test so the other character is not evaluated by view_layer.update()"""
    info = _oo(key, src); bpy = __import__("bpy"); vl = bpy.context.view_layer
    def walk(lc):
        yield lc
        for c in lc.children: yield from walk(c)
    L = {lc.name: lc for lc in walk(vl.layer_collection)}
    if key == "bodymech3":      # Jill: her collections are excluded in the file; switch Jack's off and Jill's on
        for n in ("Jack Model", "Jack Rig"): L[n].exclude = True
        for n in ("Jill Model", "Jill Rig"): L[n].exclude = False
        info["isolation"] = "Jack collections excluded, Jill collections included (in memory)"
    elif key == "bodymech2":    # metarig_jack: its collection also holds Jack Controls and the Jack mesh; hide them, unhide the metarig
        bpy.data.objects["Jack Controls"].hide_viewport = True; bpy.data.objects["Jack"].hide_viewport = True
        bpy.data.objects["metarig_jack"].hide_set(False)
        info["isolation"] = "Jack Controls and Jack mesh hide_viewport, metarig_jack unhidden (in memory)"
    elif key == "bodymech":
        info["isolation"] = "none (Jill collections are excluded in the file)"
    bpy.context.view_layer.update()
    return info
rigio.open_rig = open_rig
_orig = rigio.find_armature
def fa(prefer=None):
    return _orig(prefer or os.environ.get("BM_ARM") or None)
rigio.find_armature = fa
import overrides as _ov
sys.path.insert(0, HERE)
if os.environ.get("BM_OV", "1") == "1":
    import ov as _bov; _ov.OVERRIDES.update(_bov.OV)
i = sys.argv.index("--")
script = sys.argv[i + 1]
sys.argv = sys.argv[:i + 1] + sys.argv[i + 2:]
sys.argv[0:0] = []
runpy.run_path(os.path.join(P2, script) if not os.path.isabs(script) else script, run_name="__main__")
