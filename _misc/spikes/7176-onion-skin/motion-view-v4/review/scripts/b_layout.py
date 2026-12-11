"""B: one layout. A recording stand-in for UILayout (rows, splits, layout.panel groups open or closed on demand) draws the header popover, the
sidebar panel (+ Housekeeping), the Properties panels (ours, the onion panels, the appended legacy extras) in every branch, and compares the
property sequences. -- walk <tag>"""
import os, sys, re, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from simwin import *
from motion_view import mv_ui as UI

tag = args()[1]
rows = Rows("b_layout [%s]" % tag)
OPEN = set()          # layout.panel idnames that are open in this recording
ALL_GROUPS = ("MV_onion_display", "MV_paths_display", "MV_paths_handles", "MV_paths_spin")


class L:
    def __init__(self, kind="column", depth=0, parent=None):
        self.kind, self.items, self.depth = kind, [], depth
        self.use_property_split = False
        self.use_property_decorate = True
        self.active = self.enabled = True
        self.alert = False
        self.scale_x = self.scale_y = 1.0
        self.alignment = 'EXPAND'
        self.operator_context = 'INVOKE_DEFAULT'
        self.tear_off_width = 0.0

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

    def panel(self, idname, default_closed=False):
        h = L("panelheader", self.depth + 1)
        self.items.append(("group", idname, idname in OPEN))
        self.items.append(h)
        if idname in OPEN:
            b = self._child("panelbody")
            return h, b
        return h, None

    def prop(self, data, prop, text=None, icon='NONE', **k):
        try:
            p = data.bl_rna.properties[prop]
            enum = p.type == 'ENUM' and not k.get("expand") and not p.is_enum_flag
        except Exception:
            enum = False
        self.items.append(("prop", prop, text, self.use_property_split, icon, bool(k.get("slider")), enum))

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

    def leaves(self):
        for it in self.items:
            if isinstance(it, L):
                yield from it.leaves()
            else:
                yield it

    def rows_with(self):
        """every row/split container -> the props drawn directly in it (one level of nesting under a split counted as the same row)"""
        out = []
        for it in self.items:
            if isinstance(it, L):
                if it.kind in ("row", "split"):
                    props = [x for x in it.leaves() if x[0] == "prop"]
                    # a split column with property split puts each prop on its own row
                    if not any(isinstance(c, L) and c.kind == "column" for c in it.items):
                        out.append(props)
                out += it.rows_with()
        return out


def props_of(l):
    return [x[1] for x in l.leaves() if x[0] == "prop"]


def ops_of(l):
    return [(x[1], x[2], x[3]) for x in l.leaves() if x[0] == "op"]


def fself(l):
    return types.SimpleNamespace(layout=l)


sc, arm, pg, sp = launch_like("walk")
ball = bpy.data.objects["Ball"]
wm = bpy.context.window_manager


def ctx_for(ob, mode):
    return types.SimpleNamespace(window_manager=wm, scene=sc, mode=mode, object=ob, active_object=ob,
                                 armature=ob.data if ob.type == 'ARMATURE' else None, space_data=None,
                                 active_pose_bone=None, workspace=types.SimpleNamespace(use_filter_by_owner=False))


def popover(ctx):
    l = L(); UI.MV_PT_overlay_animation.draw(fself(l), ctx); return l


def sidebar(ctx):
    l = L(); UI.MV_PT_sidebar.draw(fself(l), ctx); return l


def housekeeping(ctx):
    l = L(); UI.MV_PT_housekeeping.draw(fself(l), ctx)
    for c in (UI.MV_PT_experimental, UI.MV_PT_numbers):
        if c.poll(ctx):
            c.draw(fself(l), ctx)
    return l


def props_paths(ctx, tab):
    """ours: header + body + the polled sub-panels (open), then the legacy extras appended to the fork's panel"""
    main, subs = UI.PROPS_PANELS[tab]
    if not main.poll(ctx):
        return None
    l = L()
    main.draw_header(fself(l), ctx)
    main.draw(fself(l), ctx)
    for s in subs:
        if s.poll(ctx):
            l.items.append(("subpanel", s.bl_label, 'NONE'))
            s.draw(fself(l), ctx)
    l.items.append(("subpanel", "Legacy Motion Paths", 'NONE'))
    UI.draw_legacy_extras(fself(l), ctx)
    return l


def props_onion(ctx):
    for c in (UI.MV_PT_onion_skinning, UI.MV_PT_onion_skinning_object):
        if c.bl_context in ("data", "object") and c.poll(ctx):
            l = L(); c.draw_header(fself(l), ctx); c.draw(fself(l), ctx); return c.bl_context, l
    return None, None


ON_ = ["ghost_on", "ghost_opacity", "ghost_target", "ghost_mode", "ghost_before", "ghost_after", "ghost_step", "ghost_key_type", "ghost_keys_of",
       "ghost_style", "ghost_fade", "ghost_follow_edit", "selected_part", "ghost_custom_colors", "col_before", "col_after"]
PA_ = ["paths_on", "path_bone_point", "show_lines", "line_width", "show_frame_dots", "show_ticks", "show_keys", "show_numbers", "color_mode",
       "path_opacity", "path_edit", "handle_size", "edit_ghost", "spin_mode", "spin_size", "spin_opacity", "spin_range", "spin_step", "spin_fade"]

seqs = {}
bad_dup, bad_rows, bad_title, bad_icons, ops_seen = [], [], [], [], {}
n_branch = 0
TITLE_SMALL = {"of", "by", "on", "to", "and", "the", "a", "an", "in", "for", "with", "or", "at"}


def title_bad(t):
    if not t:
        return False
    t = re.sub(r"%[sd]|\d+|\(.*?\)", "", t)
    words = [w for w in re.split(r"[\s/]+", t) if w and w[0].isalpha()]
    return any(w[0].islower() and w not in TITLE_SMALL for w in words[1:]) or (words and words[0][0].islower())


def inspect(place, l):
    p = props_of(l)
    d = sorted({x for x in p if p.count(x) > 1})
    if d:
        bad_dup.append((place, d))
    for r in l.rows_with():
        en = [x[1] for x in r if x[6]]
        if len(en) > 1:
            bad_rows.append((place, en))
    for x in l.leaves():
        if x[0] in ("prop", "op", "menu") and x[2] and title_bad(x[2]):
            bad_title.append((place, x[2]))
        if x[0] == "label" and x[1] and (title_bad(x[1]) and not x[1].startswith(("Paths follow", "Keys are", "Pinned", "Cache", "Fill", "Ghosts", "Paths:", "Last", "Not tried", "The gizmo", "Drawing"))):
            bad_title.append((place, x[1]))
        if x[0] == "label" and x[1] and x[2] not in ('NONE',):
            bad_icons.append((place, x[1], x[2]))
    for o in ops_of(l):
        ops_seen.setdefault(place.split("/")[0], set()).add(o[0])


modes = ('KEYS', 'EVERY', 'PINNED')
for who, ob, mode in (("armature", arm, 'POSE'), ("armature", arm, 'OBJECT'), ("mesh", ball, 'OBJECT')):
    ctx = ctx_for(ob, mode)
    for gm, groups, onion_on, paths_on, edit_on, spin, cc in itertools.product(modes, ("open", "closed"), (True, False), (True, False), (True, False), ('OFF', 'AXES'), (True, False)):
        OPEN.clear()
        if groups == "open":
            OPEN.update(ALL_GROUPS)
        pg.ghost_mode, pg.path_edit, pg.spin_mode, pg.ghost_custom_colors = gm, edit_on, spin, cc
        pg.ghost_on, pg.paths_on = onion_on, paths_on
        if not (onion_on or paths_on):
            pass
        key = "%s/%s/%s/%s/on%d/pa%d/ed%d/%s/cc%d" % (who, mode, gm, groups, onion_on, paths_on, edit_on, spin, cc)
        lp, ls = popover(ctx), sidebar(ctx)
        n_branch += 1
        inspect("popover/" + key, lp); inspect("sidebar/" + key, ls)
        seqs[("popover", key)] = props_of(lp); seqs[("sidebar", key)] = props_of(ls)
        tab = 'data' if ob.type == 'ARMATURE' else 'object'
        for t in (tab, 'object') if tab == 'data' else (tab,):
            lpp = props_paths(ctx, t)
            if lpp is not None:
                inspect("properties-%s/%s" % (t, key), lpp)
                seqs[("props_paths_" + t, key)] = props_of(lpp)
        otab, lo = props_onion(ctx)
        if lo is not None:
            inspect("properties-onion/" + key, lo)
            seqs[("props_onion", key)] = props_of(lo)
OPEN.clear()

# ---- comparisons
diff_ps = [k for (pl, k) in seqs if pl == "popover" and seqs[("popover", k)] != seqs[("sidebar", k)]]
rows("popover == sidebar property sequence in all %d branches (differences: %s)" % (n_branch, diff_ps[:3]), not diff_ps)


def onion_part(seq):
    return [x for x in seq if x in ON_]


def paths_part(seq):
    return [x for x in seq if x in PA_]


bad_on, bad_pa = [], []
for (pl, k), s in seqs.items():
    if pl != "popover" or "/open/" not in k:
        continue
    pop_on = onion_part(s)
    po = seqs.get(("props_onion", k))
    if po is not None:
        exp = [x for x in pop_on]
        # Properties: the header holds only the checkbox, Opacity moves to the body top: the SEQUENCE is the same
        if po != exp:
            bad_on.append((k, exp, po))
    for t in ("props_paths_data", "props_paths_object"):
        pp = seqs.get((t, k))
        if pp is None:
            continue
        pp_ = [x for x in pp if x != "use_blender_settings"]
        if paths_part(s) != pp_ and s.count("paths_on"):
            # with paths off our sub-panels do not poll: only header + (empty) body + legacy extras
            bad_pa.append((t, k, paths_part(s), pp_))
rows("Onion Skin: popover sequence == Properties Onion Skinning sequence (groups open) mismatches %d %s" % (len(bad_on), bad_on[:2]), not bad_on)
rows("Motion Paths: popover sequence == Properties Motion Paths (+ sub-panels) mismatches %d %s" % (len(bad_pa), bad_pa[:2]), not bad_pa)
rows("each property at most once per place: duplicates %s" % bad_dup[:4], not bad_dup)
rows("one drop-down per row: rows with two or more drop-downs %s" % bad_rows[:4], not bad_rows)
rows("Title Case of every text: %s" % sorted(set(t for _, t in bad_title))[:12], not bad_title)
rows("no icon on a labelled label (section titles): %s" % sorted(set(bad_icons))[:6], not bad_icons)
rows("operators per place %s" % {k: sorted(v) for k, v in ops_seen.items()},
     ops_seen.get("popover", set()) <= {"motion_view.pin_ghost"} and not ops_seen.get("sidebar") and not ops_seen.get("properties-onion")
     and all(v <= {"motion_view.bake_blender"} for k, v in ops_seen.items() if k.startswith("properties-")))

# collapse rule: parent off -> its children absent
c_on = [k for (pl, k), s in seqs.items() if pl == "popover" and "/on0/" in k and set(onion_part(s)) - {"ghost_on"}]
c_pa = [k for (pl, k), s in seqs.items() if pl == "popover" and "/pa0/" in k and set(paths_part(s)) - {"paths_on"}]
c_ed = [k for (pl, k), s in seqs.items() if pl == "popover" and "/ed0/" in k and {"handle_size", "edit_ghost"} & set(s)]
c_sp = [k for (pl, k), s in seqs.items() if pl == "popover" and "/OFF/" in k and {"spin_size", "spin_opacity", "spin_range", "spin_step", "spin_fade"} & set(s)]
c_cc = [k for (pl, k), s in seqs.items() if pl == "popover" and "/cc0" in k and {"col_before", "col_after"} & set(s)]
rows("collapse rule: Onion Skin off hides its children (%d bad), Motion Paths off (%d), Path Handles off (%d), Spin Mode Off (%d), Custom Colors off (%d)"
     % (len(c_on), len(c_pa), len(c_ed), len(c_sp), len(c_cc)), not (c_on or c_pa or c_ed or c_sp or c_cc))
c_props = [k for (pl, k), s in seqs.items() if pl.startswith("props_onion") and "/on0/" in k and len(s) > 1]
rows("Properties Onion Skinning: header checkbox off draws nothing below (%d bad)" % len(c_props), not c_props)

# Before/After rows and labels
pg.ghost_on = pg.paths_on = True
OPEN.clear(); OPEN.update(ALL_GROUPS)
for gm in modes:
    pg.ghost_mode = gm
    l = popover(ctx_for(arm, 'POSE'))
    ba = [(x[1], x[2], x[3]) for x in l.leaves() if x[0] == "prop" and x[1] in ("ghost_before", "ghost_after")]
    rows("Mode %s: Before / After rows %s (own labelled rows, property split)" % (gm, ba), (gm == 'PINNED' and not ba) or (len(ba) == 2 and all(t and s for _, t, s in ba)))
pg.ghost_mode = 'KEYS'

# rows count: everything on vs the Grease Pencil popover
pg.ghost_on = pg.paths_on = pg.path_edit = pg.ghost_custom_colors = True
pg.spin_mode = 'AXES'; pg.ghost_mode = 'EVERY'
l = popover(ctx_for(arm, 'POSE'))


def count_rows(l):
    """visible rows of a vertical layout: every leaf in a column is one row; a row / split container is one row"""
    n = 0
    for it in l.items:
        if isinstance(it, L):
            if it.kind in ("row", "split", "panelheader"):
                n += 1 if (it.items or it.kind == "panelheader") else 0
                # a property-split column inside a row draws one row per prop
                for c in it.items:
                    if isinstance(c, L) and c.kind == "column":
                        n += max(0, count_rows(c) - 1)
            else:
                n += count_rows(it)
        elif it[0] not in ("sep", "group", "spacer"):
            n += 1
    return n


n_all = count_rows(l)
OPEN.clear()
n_closed = count_rows(popover(ctx_for(arm, 'POSE')))


class Any:
    def __getattr__(self, n):
        return True


gp = L()
try:
    bpy.types.VIEW3D_PT_overlay_grease_pencil_options.draw(fself(gp), types.SimpleNamespace(space_data=types.SimpleNamespace(overlay=Any()),
                                                           object=types.SimpleNamespace(mode='OBJECT', type='GREASEPENCIL'), mode='OBJECT'))
    n_gp = count_rows(gp)
    gp_dump = [x for x in gp.leaves()]
except Exception as ex:
    n_gp, gp_dump = repr(ex), []
rows("popover rows: everything on and every group open %d, groups closed %d; Grease Pencil popover %s; widths ours %s, GP %s"
     % (n_all, n_closed, n_gp, UI.MV_PT_overlay_animation.bl_ui_units_x, getattr(bpy.types.VIEW3D_PT_overlay_grease_pencil_options, "bl_ui_units_x", None)), True)
open(os.path.join(os.path.dirname(HERE), "out", "b_layout_gp_popover_%s.txt" % tag), "w").write("\n".join(map(str, gp_dump)))
OPEN.update(ALL_GROUPS)
open(os.path.join(os.path.dirname(HERE), "out", "b_layout_popover_all_on_%s.txt" % tag), "w").write("\n".join(map(str, popover(ctx_for(arm, 'POSE')).leaves())))

# housekeeping
hk = housekeeping(ctx_for(arm, 'POSE'))
rows("Housekeeping (closed sub-panel) props %s, operators %s" % (props_of(hk), [o[0] for o in ops_of(hk)]), True)

# enum item names Title Case
bad_enum = []
for p in pg.bl_rna.properties:
    if p.type == 'ENUM':
        for it in p.enum_items:
            if title_bad(it.name):
                bad_enum.append((p.identifier, it.name))
    if p.identifier not in ("rna_type", "name") and title_bad(p.name):
        bad_enum.append((p.identifier, "name: " + p.name))
rows("enum item names / property names in Title Case: %s" % bad_enum, not bad_enum)

# properties drawn nowhere
everywhere = set()
for s in seqs.values():
    everywhere |= set(s)
everywhere |= set(props_of(hk))
OPEN.update(ALL_GROUPS)
mm = L(); UI.draw_motion_entries(mm, ctx_for(arm, 'POSE')); everywhere |= set(props_of(mm))
allp = [p.identifier for p in pg.bl_rna.properties if p.identifier not in ("rna_type", "name")]
rows("settings that exist but are drawn in no place: %s" % sorted(set(allp) - everywhere), True)

# nothing of ours in the Overlays popover; no "Motion" sidebar tab
of = getattr(bpy.types.VIEW3D_PT_overlay.draw, "_draw_funcs", None) or []
ours_o = [f.__name__ for f in of if getattr(f, "__module__", "").startswith("motion_view")]
kids = [c for c in dir(bpy.types) if c.startswith("MV_") and str(getattr(getattr(bpy.types, c), "bl_parent_id", "")).startswith("VIEW3D_PT_overlay")]
cats = sorted({(c, getattr(getattr(bpy.types, c), "bl_region_type", None), getattr(getattr(bpy.types, c), "bl_category", None)) for c in dir(bpy.types)
               if c.startswith("MV_PT") and getattr(getattr(bpy.types, c), "bl_space_type", None) == 'VIEW_3D'})
rows("Overlays popover: functions of ours %s, children %s; VIEW_3D panels of ours (region, category) %s" % (ours_o, kids, cats),
     not ours_o and not kids and not any(cat and "Motion" in cat for _, _, cat in cats))
# poll of the sidebar panel per mode
pm = {m: bool(UI.MV_PT_sidebar.poll(types.SimpleNamespace(mode=m, object=arm))) for m in ('OBJECT', 'POSE', 'EDIT_ARMATURE', 'EDIT_MESH', 'SCULPT', 'PAINT_WEIGHT')}
rows("sidebar panel poll per mode %s (the Animation tab's own panels have no poll: shown in every mode)" % pm, pm['OBJECT'] and pm['POSE'])
pm2 = {m: bool(UI.MV_PT_sidebar.poll(types.SimpleNamespace(mode='OBJECT', object=o))) for m, o in (("no object", None), ("Ball", ball))}
rows("sidebar panel poll in Object Mode with no active object / a mesh %s" % pm2, True)
rows.done("b_layout_%s" % tag)
pg.enabled = False
MV.unregister()
