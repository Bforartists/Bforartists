"""safe_exit.py - V611 (R2-S1, R2-S2): the user's rig, scene and preferences are never left changed by the Puppet tool, on any exit path.

What the tool changes while it runs (and only then):
  * muted control-rig constraints on Mixamo-style rigs (v611a_plain, recorded on the ARMATURE in the custom property v611a_plain.PROP),
  * scene Simplify on + Subdivision 0 (the point reader must not see a subdivided mesh), recorded on the SCENE in the custom property PROP_S = [use_simplify, simplify_subdivision] the user had.
The preference use_gpu_subdivision is NOT touched any more (see face_bridge.start: the Simplify limit alone already removes the CPU subdivision the point reader would see; the preference write marked
the user's preferences dirty and Auto-Save Preferences would have stored it for good).

Why a module of persistent handlers: the exits that skip the tool's own finish() are
  * undo / redo in both directions (memfile undo restores the scene as it was SAVED at that step: the mute and Simplify of the tool come or go with it),
  * autosave / quit.blend / "Recover Last Session" (written from the undo memfile, no save_pre runs: the file holds the tool's settings, and the new session has no tool running),
  * a normal save while the tool runs (Simplify was only handled for the constraints before),
  * File > Open / Revert (the data are replaced).
All of them are healed by comparing "is the tool running" with what the data say, in handlers that are registered once and survive file loads (persistent):
  heal()            undo_post / redo_post: running  -> the tool's mute and Simplify are put back if the undo removed them;  not running -> a mute or Simplify the tool left in an older undo state is taken out again
  save_pre/post     Simplify (and its record) go back to the user's values for the save and come back after it, like v611a_plain does for the constraints
  load_post         not running -> any armature that still carries the mute record is restored, any scene that carries PROP_S gets the user's Simplify back (a file recovered after a crash)
install() is idempotent."""
import bpy
from bpy.app.handlers import persistent

PROP_S = "bfa_puppet_render"   # on the Scene: [use_simplify, simplify_subdivision] before the tool changed them
RUN = dict(keep=None, mute_arm=None, saved=False, stash={})   # keep = face_bridge's KEEP dict (the user's values), mute_arm = name of the armature whose constraints the tool muted at launch


def _running():
    import face_grab as fg
    return bool(fg.FACEGRAB_OT_run.S.get("running"))


def record_scene(scene, simplify, sub):
    """Write the user's Simplify values on the scene (only the first time: a second call never overwrites the user's values with the tool's)."""
    if PROP_S not in scene: scene[PROP_S] = [int(bool(simplify)), int(sub)]   # ints: an ID property array takes no bool


def restore_scene(scene, keep=None):
    """Put the user's Simplify back (from the record on the scene, else from `keep`) and forget the record. Returns True when something was restored."""
    vals = None
    if PROP_S in scene: vals = list(scene[PROP_S]); del scene[PROP_S]
    elif keep is not None: vals = [keep["simplify"], keep["sub"]]
    if vals is None: return False
    scene.render.use_simplify = bool(vals[0]); scene.render.simplify_subdivision = int(vals[1]); return True


def heal_undo(*a):
    """undo_post / redo_post: see the module doc."""
    try:
        import v611a_plain as VP
        keep = RUN["keep"]
        if _running():
            name = RUN["mute_arm"]; arm = bpy.data.objects.get(name) if name else None
            if arm is not None and arm.type == 'ARMATURE' and VP.PROP not in arm:   # Ctrl+Z went back past the launch: the Mixamo duplicates follow their controls again
                n, _ = VP.mute_deform_constraints(arm); bpy.context.view_layer.update()
                import face_grab as fg; fg.FACEGRAB_OT_run.S["stale"] = True
            if keep is not None:
                sc = bpy.data.scenes.get(keep["scene"])
                if sc is not None and PROP_S not in sc: record_scene(sc, keep["simplify"], keep["sub"])   # the record went with the undo
        else:
            for ob in bpy.data.objects:
                if ob.type == 'ARMATURE' and VP.PROP in ob: VP.restore_deform_constraints(ob)   # a redo / undo to a state saved while the tool ran: the user's rig is the user's again
            for sc in bpy.data.scenes:
                if PROP_S in sc: restore_scene(sc)
    except Exception as e_: print("puppet heal after undo:", repr(e_))


@persistent
def save_pre(*a):
    """A saved file never holds the tool's Simplify (the constraints are handled by v611a_plain)."""
    try:
        RUN["saved"] = False; RUN["stash"] = {}
        import v611a_plain as VP
        for ob in bpy.data.objects:   # the record of the muted constraints is taken out of the saved file too (v611a_plain un-mutes for the save but left the record in the user's file); order-independent: un-mute here first, then keep the record aside
            if ob.type == 'ARMATURE' and VP.PROP in ob: VP._set_mute(ob, False); RUN["stash"][ob.name] = ob[VP.PROP]; del ob[VP.PROP]
        if not _running() or RUN["keep"] is None: return
        sc = bpy.data.scenes.get(RUN["keep"]["scene"])
        if sc is not None and restore_scene(sc, RUN["keep"]): RUN["saved"] = True
    except Exception as e_: print("puppet save_pre:", repr(e_))


@persistent
def save_post(*a):
    try:
        import v611a_plain as VP
        for nm, val in RUN.get("stash", {}).items():   # the record and the mute come back for the session
            ob = bpy.data.objects.get(nm)
            if ob is not None: ob[VP.PROP] = val; VP._set_mute(ob, True)
        RUN["stash"] = {}
        if not RUN["saved"] or RUN["keep"] is None: return
        keep = RUN["keep"]; sc = bpy.data.scenes.get(keep["scene"])
        if sc is not None: record_scene(sc, sc.render.use_simplify, sc.render.simplify_subdivision); sc.render.use_simplify = True; sc.render.simplify_subdivision = 0
        RUN["saved"] = False
    except Exception as e_: print("puppet save_post:", repr(e_))


@persistent
def load_post(*a):
    """A file was loaded: with no tool running nothing of the tool may be left in it (autosave, quit.blend or a crash recovery carry the tool's mute and Simplify)."""
    try:
        import v611a_plain as VP
        if _running(): return
        for ob in bpy.data.objects:
            if ob.type == 'ARMATURE' and VP.PROP in ob: VP.restore_deform_constraints(ob); print("puppet: restored muted constraints found in the loaded file on", ob.name)
        for sc in bpy.data.scenes:
            if PROP_S in sc and restore_scene(sc): print("puppet: restored the Simplify settings found in the loaded file on", sc.name)
    except Exception as e_: print("puppet load_post:", repr(e_))


def install(keep, mute_arm):
    """Register the persistent handlers once; point them at this run's KEEP and armature."""
    RUN["keep"] = keep; RUN["mute_arm"] = mute_arm
    for lst, fn in ((bpy.app.handlers.undo_post, heal_undo), (bpy.app.handlers.redo_post, heal_undo), (bpy.app.handlers.save_pre, save_pre), (bpy.app.handlers.save_post, save_post), (bpy.app.handlers.load_post, load_post)):
        lst[:] = [h for h in lst if getattr(h, "__name__", "") != fn.__name__ or getattr(h, "__module__", "") != fn.__module__ or h is fn]   # a reloaded module leaves no stale copy  # V611 (AN-2): the match is by name AND module. By name alone this threw out puppet_v61_live's own save_pre / save_post / load_post (same names): the bake layer was never switched on while a file was written, so a baked shot saved with a MUTED layer and plain Blender played no holds (foot slid 203 mm, hand 424 mm); found by the animation pass
        if fn not in lst: lst.append(fn)
