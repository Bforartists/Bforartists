"""E: the Animation popover and the header button without a window. A recording stand-in for UILayout (as in v3's p_ui) draws the popover,
VIEW3D_PT_overlay_grease_pencil_options, the Properties panels, the sidebar and the Live Paths block; then: properties per surface, rows with
two settings side by side, labels, poll per mode, the appended header function, register / unregister / register again. -- none <tag>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from simwin import *
from motion_view import mv_ui as UI

tag = args()[1]
rows = Rows("s5_ui [%s]" % tag)


class L:
    def __init__(self, kind="column", depth=0):
        self.kind, self.items, self.depth = kind, [], depth
        self.use_property_split = False
        self.use_property_decorate = True
        self.active = self.enabled = True
        self.alert = False
        self.scale_x = self.scale_y = 1.0
        self.alignment = 'EXPAND'
        self.operator_context = 'INVOKE_DEFAULT'

    def _child(self, kind, **k):
        c = L(kind, self.depth + 1)
        c.use_property_split = self.use_property_split
        c.align = k.get("align", False)
        self.items.append(c)
        return c

    def row(self, **k): return self._child("row", **k)
    def column(self, **k): return self._child("column", **k)
    def split(self, **k): return self._child("split", **k)
    def box(self): return self._child("column")
    def grid_flow(self, **k): return self._child("column")

    def prop(self, data, prop, text=None, icon='NONE', **k):
        self.items.append(("prop", prop, text, self.use_property_split, icon, bool(k.get("slider"))))

    def label(self, text="", icon='NONE', **k):
        self.items.append(("label", text, icon))

    def operator(self, op, text=None, icon='NONE', **k):
        self.items.append(("op", op, text, icon))
        return types.SimpleNamespace()

    def menu(self, m, text=None, icon='NONE', **k):
        self.items.append(("menu", m, text, icon))

    def popover(self, panel, text=None, icon='NONE', **k):
        self.items.append(("popover", panel, text, icon))

    def separator(self, **k):
        self.items.append(("sep",))

    def separator_spacer(self, **k):
        self.items.append(("spacer",))

    def dump(self, ind=0):
        out = []
        for it in self.items:
            if isinstance(it, L):
                out.append("  " * ind + "<%s%s>" % (it.kind, " align" if getattr(it, "align", False) else ""))
                out += it.dump(ind + 1)
            else:
                out.append("  " * ind + " ".join(str(x) for x in it))
        return out

    def leaves(self):
        for it in self.items:
            if isinstance(it, L):
                yield from it.leaves()
            else:
                yield it


def side_by_side(lay):
    found = []
    for it in lay.items:
        if isinstance(it, L):
            if it.kind == "row":
                content = [c for c in it.items if (isinstance(c, L) and any(True for _ in c.leaves() if _[0] in ("prop",))) or (not isinstance(c, L) and c[0] == "prop")]
                if len(content) >= 2:
                    found.append([c[1] if not isinstance(c, L) else "[" + ",".join(x[1] for x in c.leaves() if x[0] == "prop") + "]" for c in content])
            found += side_by_side(it)
    return found


class Any:
    """an RNA stand-in that answers every attribute with a truthy value (for the Grease Pencil popover's overlay)"""
    def __getattr__(self, n):
        return True


MV.register()
pg = bpy.context.window_manager.motion_view
RT.setup(R.CfgView(pg, RT), bpy.context.scene)
ctx = types.SimpleNamespace(window_manager=bpy.context.window_manager, scene=bpy.context.scene, mode='OBJECT')
outdir = os.path.join(os.path.dirname(HERE), "out")
props_all = [p.identifier for p in pg.bl_rna.properties if p.identifier not in ("rna_type", "name")]

# ---- 1. the popover, everything on / everything off
pg.ghost_on = pg.paths_on = pg.path_edit = pg.show_lines = True
pg.ghost_mode = 'EVERY'
lay = L(); UI.draw_animation_popover(lay, ctx)
open(os.path.join(outdir, "s5_popover_tree_on_%s.txt" % tag), "w").write("\n".join(lay.dump()))
props = [x[1] for x in lay.leaves() if x[0] == "prop"]
dup = sorted({p for p in props if props.count(p) > 1})
rows("popover (all on, Frames mode): %d property rows %s; duplicates %s" % (len(props), props, dup), not dup)
sbs = side_by_side(lay)
rows("popover rows that put two or more settings side by side: %s" % sbs, True)
enum_side = [r for r in sbs if sum(1 for p in r if p in ("ghost_target", "ghost_mode", "ghost_style", "color_mode", "edit_ghost")) >= 1 and len(r) >= 2]
rows("... rows mixing a labelled drop-down with other settings (cramped at 14 units: label + menu each): %s" % enum_side, not enum_side)
labels = [x for x in lay.leaves() if x[0] == "label"]
rows("section labels %s carry no icon" % [(l[1], l[2]) for l in labels if l[1]], all(l[2] == 'NONE' for l in labels if l[1]))
texts = [x[2] for x in lay.leaves() if x[0] == "prop" and x[2]]
notitle = [t for t in texts if any(w[:1].islower() for w in t.split() if w not in ("of", "by", "on", "to", "and", "the", "a"))]
rows("popover texts in Title Case (not: %s)" % notitle, not notitle)
pg.ghost_mode = 'PINNED'
lay = L(); UI.draw_animation_popover(lay, ctx)
ops = [x for x in lay.leaves() if x[0] == "op"]
rows("Mode 'Selected' (pinned frames) in the popover: Before/After hidden and the pin buttons present? operators %s" % [o[1] for o in ops], any(o[1] == "motion_view.pin_ghost" for o in ops))
pg.ghost_mode = 'KEYS'
pg.ghost_on = pg.paths_on = False
lay = L(); UI.draw_animation_popover(lay, ctx)
props_off = [x[1] for x in lay.leaves() if x[0] == "prop"]
rows("both off: only the two switches are drawn %s" % props_off, sorted(props_off) == ["ghost_on", "paths_on"])
pg.ghost_on = pg.paths_on = True
# ---- 2. the Grease Pencil popover for comparison
gp = L()
self_ = types.SimpleNamespace(layout=gp)
gctx = types.SimpleNamespace(space_data=types.SimpleNamespace(overlay=Any()), object=types.SimpleNamespace(mode='OBJECT', type='GREASEPENCIL'), mode='OBJECT')
try:
    bpy.types.VIEW3D_PT_overlay_grease_pencil_options.draw(self_, gctx)
    open(os.path.join(outdir, "s5_gp_popover_tree_%s.txt" % tag), "w").write("\n".join(gp.dump()))
    rows("Grease Pencil popover recorded: rows side by side %s; section labels %s; bl_ui_units_x %s (ours %s)"
         % (side_by_side(gp), [x[1] for x in gp.leaves() if x[0] == "label" and x[1]], bpy.types.VIEW3D_PT_overlay_grease_pencil_options.bl_ui_units_x, UI.MV_PT_overlay_animation.bl_ui_units_x), True)
except Exception as ex:
    rows("Grease Pencil popover could not be recorded: %r" % ex, True)
# ---- 3. surfaces: which property is drawn where
surf = {}


def record(name, fn):
    l = L()
    try:
        fn(l)
    except Exception as ex:
        rows("%s raised %r" % (name, ex), False)
    surf[name] = [x[1] for x in l.leaves() if x[0] == "prop"]


pg.ghost_custom_colors = True
for mode in ('KEYS', 'EVERY', 'PINNED'):
    pg.ghost_mode = mode
    record("popover/" + mode, lambda l: UI.draw_animation_popover(l, ctx))
    pctx = types.SimpleNamespace(window_manager=bpy.context.window_manager, object=None, armature=None)
    record("properties onion/" + mode, lambda l: (UI.MV_PT_onion_skinning.draw(types.SimpleNamespace(layout=l), pctx),
                                                  UI.MV_PT_onion_skinning_custom_colors.draw(types.SimpleNamespace(layout=l), pctx),
                                                  UI.MV_PT_onion_skinning_display.draw(types.SimpleNamespace(layout=l), pctx)))
    record("sidebar/" + mode, lambda l: [c.draw(types.SimpleNamespace(layout=l), ctx) for c in (UI.MV_PT_main, UI.MV_PT_side_paths, UI.MV_PT_side_keys, UI.MV_PT_side_onion, UI.MV_PT_housekeeping, UI.MV_PT_experimental)])
record("live paths (armature)", lambda l: UI.draw_live_paths(types.SimpleNamespace(layout=l), ctx, True))
record("menu", lambda l: UI.draw_motion_entries(l, ctx))
pg.ghost_mode = 'KEYS'
where = {p: sorted({k.split("/")[0] for k, v in surf.items() if p in v}) for p in props_all}
open(os.path.join(outdir, "s5_surfaces_%s.txt" % tag), "w").write("\n".join("%-24s %s" % (p, w) for p, w in where.items()))
nowhere = [p for p, w in where.items() if not w]
rows("properties drawn on no surface: %s" % nowhere, True)
pop_missing = [p for p in ("ghost_target", "selected_part", "ghost_key_type", "ghost_keys_of", "path_bone_point") if "popover" not in where[p]]
rows("Onion Skin / path settings that the popover lacks (reachable elsewhere): %s -> %s" % (pop_missing, {p: where[p] for p in pop_missing}), True)
rows("Show On is on every onion skin surface: %s" % where["ghost_target"], {"popover", "properties onion", "sidebar"} <= set(where["ghost_target"]))
# ---- 4. poll per mode
modes = ['OBJECT', 'POSE', 'EDIT_ARMATURE', 'EDIT_MESH', 'SCULPT', 'PAINT_WEIGHT', 'PAINT_VERTEX', 'PAINT_TEXTURE', 'PAINT_GREASE_PENCIL', 'EDIT_GREASE_PENCIL']
pol = {m: bool(UI.MV_PT_overlay_animation.poll(types.SimpleNamespace(mode=m))) for m in modes}
rows("popover poll per mode %s" % pol, pol['OBJECT'] and pol['POSE'] and not any(v for k, v in pol.items() if k not in ('OBJECT', 'POSE')))
# a Grease Pencil object active in Object Mode: context.mode is OBJECT, so our button shows next to the GP popover too
rows("a Grease Pencil object active in Object Mode: context.mode is 'OBJECT', so the Animation button is drawn (also no active object at all)", pol['OBJECT'])
# ---- 5. the header function
hdr = {}
for m in modes + ['OBJECT_NO_OVERLAY']:
    l = L()
    sd = types.SimpleNamespace(overlay=types.SimpleNamespace(show_overlays=(m != 'OBJECT_NO_OVERLAY')))
    hctx = types.SimpleNamespace(mode='OBJECT' if m == 'OBJECT_NO_OVERLAY' else m, space_data=sd)
    UI.draw_header_animation(types.SimpleNamespace(layout=l), hctx)
    pops = [x for x in l.leaves() if x[0] == "popover"]
    hdr[m] = (len(pops), l.items[0].active if l.items else None)
rows("header button per mode (count, active) %s" % hdr, hdr['OBJECT'] == (1, True) and hdr['POSE'][0] == 1 and hdr['OBJECT_NO_OVERLAY'] == (1, False) and hdr['EDIT_MESH'][0] == 0)
l = L()
try:
    UI.draw_header_animation(types.SimpleNamespace(layout=l), types.SimpleNamespace(mode='OBJECT', space_data=None))
    rows("header function with space_data None: no exception", True)
except Exception as ex:
    rows("header function with space_data None raised %r" % ex, False)
icons = bpy.types.UILayout.bl_rna.functions["prop"].parameters["icon"].enum_items.keys()
rows("icon ONIONSKIN_ON exists in this build", "ONIONSKIN_ON" in icons)
# ---- 6. register / unregister / register: header and overlay inventory
def inv():
    hf = getattr(bpy.types.VIEW3D_HT_header.draw, "_draw_funcs", None)
    of = getattr(bpy.types.VIEW3D_PT_overlay.draw, "_draw_funcs", None)
    ours_h = [f.__name__ for f in (hf or []) if getattr(f, "__module__", "").startswith("motion_view")]
    ours_o = [f.__name__ for f in (of or []) if getattr(f, "__module__", "").startswith("motion_view")]
    children = [c for c in dir(bpy.types) if c.startswith("MV_") and getattr(getattr(bpy.types, c), "bl_parent_id", "").startswith("VIEW3D_PT_overlay")]
    return dict(header=ours_h, overlay=ours_o, overlay_children=children, popover=hasattr(bpy.types, "MV_PT_overlay_animation"), old_panel=hasattr(bpy.types, "MV_PT_overlay_motion"))
i1 = inv()
rows("registered: header draw functions of ours %s, Overlays popover functions of ours %s, Overlays children of ours %s, popover class %s, v3 Motion sub-panel %s"
     % (i1["header"], i1["overlay"], i1["overlay_children"], i1["popover"], i1["old_panel"]),
     i1["header"] == ["draw_header_animation"] and not i1["overlay"] and not i1["overlay_children"] and i1["popover"] and not i1["old_panel"])
MV.register()
i2 = inv()
rows("registered again: header functions %s (no duplicate)" % i2["header"], i2["header"] == ["draw_header_animation"])
MV.unregister()
i3 = inv()
rows("unregistered: header functions %s, popover class %s" % (i3["header"], i3["popover"]), not i3["header"] and not i3["popover"])
# a module reload (F8 / Reload Scripts style): a new function object, the old one still appended?
MV.register()
import importlib
old = UI.draw_header_animation
importlib.reload(UI)
UI.register_appends()
i4 = inv()
rows("after importlib.reload(mv_ui) + register_appends: header functions %s (the old module's function stays appended: %s)" % (i4["header"], len(i4["header"]) > 1), True)
MV.unregister()
rows.done("s5_ui_%s" % tag)
