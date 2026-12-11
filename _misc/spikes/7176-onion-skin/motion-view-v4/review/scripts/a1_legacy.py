"""A: the re-parenting of the fork's Motion Paths panels: class attributes and registration before / after register, unregister, register
twice, a half-failed re-parenting, the forced fall-back, a foreign child panel of OBJECT_PT_motion_paths, File > New, Load Factory Settings,
Reload Scripts (launcher-style registration: not an add-on), and quitting with Motion View on (see the log tail). -- none <code tag>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
CODE = os.environ["MV_CODE"]
sys.path.insert(0, CODE)
import bpy
import motion_view as MV
from motion_view import mv_ui as U
from simwin import Rows, args

tag = args()[1] if len(args()) > 1 else "?"
rows = Rows("a1_legacy [%s]" % tag)
NAMES = ("OBJECT_PT_motion_paths", "OBJECT_PT_motion_paths_display", "DATA_PT_motion_paths", "DATA_PT_motion_paths_display")
ATTRS = ("bl_label", "bl_parent_id", "bl_options", "bl_order", "bl_idname", "bl_context", "bl_space_type", "bl_region_type")
MISSING = "<missing>"


def snap():
    out = {}
    for n in NAMES:
        c = getattr(bpy.types, n, None)
        if c is None:
            out[n] = None
            continue
        out[n] = dict({a: repr(c.__dict__.get(a, MISSING)) for a in ATTRS}, registered=bool(c.is_registered), cls=id(c),
                      inherited_label=getattr(c, "bl_label", None))
    return out


def same(a, b):
    return [n for n in NAMES if a[n] != b[n]]


def parent_of(n):
    c = getattr(bpy.types, n, None)
    return None if c is None else c.__dict__.get("bl_parent_id", MISSING)


S0 = snap()
rows("before: %s" % {n: (S0[n]["bl_parent_id"], S0[n]["inherited_label"], S0[n]["registered"]) for n in NAMES}, True)
MV.register()
S1 = snap()
rows("registered: path %s; parents %s; labels %s" % (U._LEGACY["path"], [parent_of(n) for n in NAMES], [S1[n]["inherited_label"] for n in NAMES]),
     U._LEGACY["path"] == "reparented" and parent_of("OBJECT_PT_motion_paths") == "MV_PT_props_motion_object")
MV.unregister()
S2 = snap()
rows("unregister restores every attribute and registration exactly (diff %s)" % same(S0, S2), not same(S0, S2), {n: S2[n] for n in same(S0, S2)})
MV.register(); MV.register()
rows("register twice: path %s, parent %s" % (U._LEGACY["path"], parent_of("OBJECT_PT_motion_paths")), parent_of("OBJECT_PT_motion_paths") == "MV_PT_props_motion_object")
MV.unregister()
rows("register, register, unregister: exact (diff %s)" % same(S0, snap()), not same(S0, snap()))

# a half-failed re-parenting: register_class raises for the DATA display panel
real = bpy.utils.register_class
calls = {"n": 0}


def flaky(cls):
    if cls.__name__ == "DATA_PT_motion_paths_display" and calls["n"] == 0:
        calls["n"] += 1
        raise RuntimeError("simulated failure")
    return real(cls)


bpy.utils.register_class = flaky
try:
    MV.register()
finally:
    bpy.utils.register_class = real
rows("half-failed re-parenting -> path %s, every panel registered %s, parents %s" % (U._LEGACY["path"], all(snap()[n]["registered"] for n in NAMES), [parent_of(n) for n in NAMES]),
     U._LEGACY["path"] == "fallback" and all(snap()[n]["registered"] for n in NAMES) and parent_of("OBJECT_PT_motion_paths") == MISSING)
rows("fall-back: bake appended to the fork's own panels %s" % [(c, f.__name__) for c, f in U._APPENDED if c.endswith("motion_paths")], any(c == "OBJECT_PT_motion_paths" for c, f in U._APPENDED))
MV.unregister()
rows("after the half-failure, unregister: exact (diff %s)" % same(S0, snap()), not same(S0, snap()))
U.FORCE_LEGACY_FAIL[0] = True
MV.register()
rows("forced fall-back: path %s" % U._LEGACY["path"], U._LEGACY["path"] == "fallback")
MV.unregister()
U.FORCE_LEGACY_FAIL[0] = False
rows("forced fall-back, unregister: exact (diff %s)" % same(S0, snap()), not same(S0, snap()))


# a foreign (add-on) child of OBJECT_PT_motion_paths registered BEFORE Motion View
class XX_PT_foreign_child(bpy.types.Panel):
    bl_space_type, bl_region_type, bl_context = 'PROPERTIES', 'WINDOW', 'object'
    bl_label = "Foreign Child"
    bl_parent_id = "OBJECT_PT_motion_paths"

    def draw(self, context):
        pass


real(XX_PT_foreign_child)
MV.register()
foreign_reg = [c.__name__ for c in U._LEGACY.get("children", [])] if isinstance(U._LEGACY.get("children"), list) else None
rows("foreign child registered before: still registered %s (re-linked by Motion View: %s)" % (XX_PT_foreign_child.is_registered, foreign_reg), XX_PT_foreign_child.is_registered)
MV.unregister()
rows("foreign child: Motion View off, exact for the fork's panels (diff %s), child registered %s" % (same(S0, snap()), XX_PT_foreign_child.is_registered), not same(S0, snap()) and XX_PT_foreign_child.is_registered)
bpy.utils.unregister_class(XX_PT_foreign_child)

# File > New and Load Factory Settings with Motion View on (launcher-style: not an add-on)
MV.register()
try:
    bpy.ops.wm.read_homefile(use_empty=False)
    rows("File > New: still re-parented %s, our panel registered %s" % (parent_of("OBJECT_PT_motion_paths"), bpy.types.MV_PT_props_motion_object.is_registered), parent_of("OBJECT_PT_motion_paths") == "MV_PT_props_motion_object")
except Exception as e:
    rows("File > New raised %r" % e, False)
try:
    bpy.ops.wm.read_factory_settings()
    rows("Load Factory Settings: re-parented %s, our panel registered %s" % (parent_of("OBJECT_PT_motion_paths"), getattr(getattr(bpy.types, "MV_PT_props_motion_object", None), "is_registered", None)), True)
except Exception as e:
    rows("Load Factory Settings raised %r" % e, False)
# Reload Scripts while registered like the launcher does (not an add-on)
old = bpy.types.OBJECT_PT_motion_paths
try:
    bpy.utils.load_scripts(reload_scripts=True)
    new = bpy.types.OBJECT_PT_motion_paths
    rows("Reload Scripts: the fork's class is a NEW object %s, top level again %s, our header button / bake still appended %s" % (
        new is not old, parent_of("OBJECT_PT_motion_paths") == MISSING, any(f.__name__ == "draw_legacy_extras" for f in getattr(new, "_dyn_ui_initialize", lambda: [])())), True)
    MV.unregister()
    after = bpy.types.OBJECT_PT_motion_paths
    MV.register()
    rows("after Reload Scripts, Motion View registered again: re-parented %s (the reloaded class)" % parent_of("OBJECT_PT_motion_paths"), parent_of("OBJECT_PT_motion_paths") == "MV_PT_props_motion_object")
    MV.unregister()
    rows("unregister after Reload Scripts: the registered class is the reloaded one (not the stale pre-reload class) %s; registered %s" % (after is new, after.is_registered),
         after is new and after.is_registered)
except Exception as e:
    import traceback
    traceback.print_exc()
    rows("Reload Scripts path raised %r" % e, False)
MV.register()
rows.done("a1_legacy_%s" % tag)
print("QUITTING WITH MOTION VIEW ON", flush=True)
