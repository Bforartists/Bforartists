"""UI checks without a window: (a) the layout tree the Overlays > Motion block and the Live Paths block produce (a recording stand-in for
UILayout: a row lays its children out side by side, a column below each other), (b) register / unregister / register again leaves nothing
behind (classes, appended draw functions, handlers, keymap items, the log file). -- none <tag>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from simwin import *
from motion_view import mv_ui as UI, mv_log as LOG

tag = args()[1]
rows = Rows("p_ui [%s]" % tag)


class L:
    """records the layout calls; kind = 'row' (children side by side) / 'column' / 'split'"""

    def __init__(self, kind="column", depth=0):
        self.kind, self.items, self.depth = kind, [], depth
        self.use_property_split = False
        self.use_property_decorate = True
        self.active = self.enabled = True
        self.alert = False
        self.scale_x = self.scale_y = 1.0
        self.alignment = 'EXPAND'
        self.operator_context = 'INVOKE_DEFAULT'

    def _child(self, kind):
        c = L(kind, self.depth + 1)
        c.use_property_split = self.use_property_split
        self.items.append(c)
        return c

    def row(self, **k): return self._child("row")
    def column(self, **k): return self._child("column")
    def split(self, **k): return self._child("split")
    def box(self): return self._child("column")
    def grid_flow(self, **k): return self._child("column")

    def prop(self, data, prop, text=None, **k):
        self.items.append(("prop", prop, text, self.use_property_split))

    def label(self, text="", icon='NONE', **k):
        self.items.append(("label", text, icon))

    def operator(self, op, text=None, icon='NONE', **k):
        self.items.append(("op", op, text, icon))
        return types.SimpleNamespace()

    def menu(self, m, text=None, icon='NONE', **k):
        self.items.append(("menu", m, text, icon))

    def separator(self, **k):
        self.items.append(("sep",))

    def dump(self, ind=0):
        out = []
        for it in self.items:
            if isinstance(it, L):
                out.append("  " * ind + "<%s>" % it.kind)
                out += it.dump(ind + 1)
            else:
                out.append("  " * ind + " ".join(str(x) for x in it))
        return out


def leaves_side_by_side(lay, path=()):
    """rows whose direct children include two or more 'content' elements (props / labels / operators or nested layouts holding props)"""
    found = []
    for it in lay.items:
        if isinstance(it, L):
            if it.kind == "row":
                content = [c for c in it.items if (isinstance(c, L) and _has_content(c)) or (not isinstance(c, L) and c[0] in ("prop", "op"))]
                if len(content) >= 2 and not all(not isinstance(c, L) and c[0] == "op" for c in content):
                    found.append(_summary(it))
            found += leaves_side_by_side(it)
    return found


def _has_content(l):
    return any((not isinstance(c, L) and c[0] in ("prop", "op", "label")) or (isinstance(c, L) and _has_content(c)) for c in l.items)


def _summary(l):
    out = []
    for c in l.items:
        if isinstance(c, L):
            out.append("[" + ", ".join(_summary(c)) + "]")
        elif c[0] in ("prop", "op", "label"):
            out.append("%s:%s" % (c[0], c[1] if c[0] != "label" else c[2]))
    return out


MV.register()
pg = bpy.context.window_manager.motion_view
ctx = types.SimpleNamespace(window_manager=bpy.context.window_manager, scene=bpy.context.scene)
pg.ghost_on = pg.paths_on = pg.path_edit = True
lay = L()
UI.draw_overlay_block(lay, ctx)
txt = "\n".join(lay.dump())
open(os.path.join(os.path.dirname(HERE), "out", "p_ui_overlay_tree_%s.txt" % tag), "w").write(txt)
bad = leaves_side_by_side(lay)
rows("Overlays > Motion: no row puts two settings side by side (rows found: %s)" % bad, not bad)
panel = types.SimpleNamespace(layout=L())
UI.draw_live_paths(panel, ctx, True)
bad2 = leaves_side_by_side(panel.layout)
open(os.path.join(os.path.dirname(HERE), "out", "p_ui_livepaths_tree_%s.txt" % tag), "w").write("\n".join(panel.layout.dump()))
rows("Motion Paths panel > Live Paths: no row puts two settings side by side (rows found: %s)" % bad2, not bad2)
# off: children gone
pg.paths_on = False
lay = L(); UI.draw_overlay_block(lay, ctx)
props = [l.split()[1] for l in lay.dump() if l.strip().startswith("prop ")]
kids = [p_ for p_ in props if p_ in ("show_lines", "line_width", "show_frame_dots", "show_ticks", "show_keys", "show_numbers", "color_mode", "path_opacity", "path_edit", "handle_size", "edit_ghost")]
rows("Motion Paths off: none of its children is drawn %s" % kids, not kids)
pg.paths_on = True
MV.unregister()

# (b) register / unregister / register: nothing left behind
def inventory():
    names = [c for c in dir(bpy.types) if c.startswith(("MV_", "MOTION_VIEW"))]
    app = {n: len(getattr(getattr(bpy.types, n, None), "_dyn_ui_initialize", lambda: [])()) if getattr(bpy.types, n, None) else None
           for n in ("OBJECT_PT_motion_paths", "DATA_PT_motion_paths", "VIEW3D_MT_pose_motion", "VIEW3D_MT_object_animation", "VIEW3D_PT_pose_tab_motion_paths")}
    km = bpy.context.window_manager.keyconfigs.addon
    kmi = sum(1 for k in (km.keymaps if km else []) for i in k.keymap_items if i.idname.startswith("motion_view")) if km else 0
    return dict(types=names, appended=app, keymap=kmi, handlers=R.handler_inventory(), wm_prop=hasattr(bpy.types.WindowManager, "motion_view"))


base = inventory()
logdir = os.path.join(os.path.dirname(HERE), "..", "tmp", "p_ui_log")
MV.register(); LOG.start(logdir); pg = bpy.context.window_manager.motion_view; pg.enabled = True; RT.tick()
on = inventory()
f = LOG._STATE["f"]
MV.unregister()
off = inventory()
rows("after unregister the inventory equals the one before register (%s)" % ({k: (base[k], off[k]) for k in base if base[k] != off[k]}), off == base)
rows("the log file is closed by unregister (open: %s)" % (f is not None and not f.closed), f is None or f.closed)
MV.register(); MV.register(); again = inventory(); MV.unregister()
rows("registering twice in a row does not duplicate appended draws (%s)" % again["appended"], all(v in (None, 1, on["appended"][k]) for k, v in again["appended"].items()))
LOG.stop()
rows.done("p_ui_%s" % tag)
