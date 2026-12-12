"""the recording UILayout stand-in of b_layout (shared with c_ops)"""
import types
OPEN = set()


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



def fself(l):
    return types.SimpleNamespace(layout=l)


