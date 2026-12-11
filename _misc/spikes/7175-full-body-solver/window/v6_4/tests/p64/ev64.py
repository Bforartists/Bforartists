"""V64 test helpers (build on tests/p61/ev61.py, which is not changed): a keymap dispatcher that knows puppet.context_open and the CLICK value, a Blender-like right-button press / release /
drag emulation (what the window manager does with a CLICK and a CLICK_DRAG), and a layout recorder that knows enabled-state of the parents."""
import sys, os, types
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_4/tests/p61"))
import ev61
from ev61 import *   # noqa

def dispatch64(PW, ctx, e):
    """first tool-keymap item that matches the event (type, value, modifiers) and whose class poll passes; returns (idname, class, extra)"""
    cls = {"puppet.drag": PW.PUPPET_OT_drag, "puppet.hover": PW.PUPPET_OT_hover, "puppet.toggle": PW.PUPPET_OT_toggle, "puppet.pie_open": PW.PUPPET_OT_pie_open, "puppet.context_open": PW.PUPPET_OT_context_open}
    for it in PW.PuppetTool.bl_keymap:
        if ev61.match(it, e):
            c = cls.get(it[0])
            if c is not None and c.poll(ctx): return it[0], c, (it[2] or {})
    return None, None, None

def rmb(PW, ctx, mx, my, drag_to=None, ctx_rec=None, drag_px=3):
    """what Blender does with a right-button press at (mx, my) and its release at drag_to (None = same place).
    1. PRESS goes to the tool keymap; an operator that returns FINISHED / RUNNING_MODAL takes the press (no click will follow); PASS_THROUGH / no handler: the press goes on.
    2. If the mouse moved more than drag_px before the release, Blender sends CLICK_DRAG (once), and no CLICK on release. Else on release a CLICK.
    Returns dict(press=(name, result), click=(name, result) or None, drag=(name,) or None, ...). CANNOT be emulated: what Bforartists' own keymaps do with the events passed on (orbit on CLICK_DRAG, the Pose context menu on CLICK)."""
    out = dict(press=None, click=None, drag=None)
    e = ev61.ev('RIGHTMOUSE', 'PRESS', mx, my); name, cls, _ = dispatch64(PW, ctx, e); r = None
    if name is not None:
        op = ev61.make_op(cls); r = op.invoke(ctx, e)
    out["press"] = (name, r)
    taken = r is not None and r != {'PASS_THROUGH'}
    to = drag_to or (mx, my); moved = ((to[0] - mx) ** 2 + (to[1] - my) ** 2) ** 0.5 > drag_px
    if taken: return out
    if moved:
        e2 = ev61.ev('RIGHTMOUSE', 'CLICK_DRAG', to[0], to[1]); n2, c2, _ = dispatch64(PW, ctx, e2); out["drag"] = (n2,)
        return out
    e3 = ev61.ev('RIGHTMOUSE', 'CLICK', to[0], to[1]); n3, c3, _ = dispatch64(PW, ctx, e3); r3 = None
    if n3 is not None:
        op = ev61.make_op(c3); r3 = op.invoke(ctx, e3)
    out["click"] = (n3, r3)
    return out

class RL:
    """layout recorder: operator() rows carry the EFFECTIVE enabled state (own and every parent's), the icon, depress, the operator properties set afterwards"""
    def __init__(self, log=None, parent=None, kind="root"):
        self.log = [] if log is None else log; self.parent = parent; self.kind = kind; self.enabled = True; self.scale_y = 1.0
    def eff(self):
        n = self; ok = True
        while n is not None: ok = ok and n.enabled; n = n.parent
        return ok
    def menu_pie(self): return RL(self.log, self, "pie")
    def box(self): return RL(self.log, self, "box")
    def column(self, align=False): return RL(self.log, self, "col")
    def row(self, align=False): return RL(self.log, self, "row")
    def separator(self): self.log.append(("separator",))
    def label(self, text="", icon='NONE'): self.log.append(("label", text, icon, self.eff()))
    def prop(self, *a, **k): self.log.append(("prop",))
    def operator(self, idname, text="", icon='NONE', depress=False, emboss=True):
        o = types.SimpleNamespace(what=None, joint=None); self.log.append(("operator", idname, text, icon, bool(depress), self.eff(), o)); return o

def ops_of(log): return [x for x in log if x[0] == "operator"]
def sig(log): return sorted((x[2], x[3], x[4], x[5], x[6].what, x[6].joint) for x in ops_of(log))   # order-free signature of the operator entries
