"""v611s_util.py - V611 (S): small helpers shared by the polish-fix window checks (v611u_test, v611h_test): a spy that sees which menus really open, a keymap probe table,
and the hand-written expectations of the navigation of each preset. Test code only; nothing here is used by the tool."""
import bpy


class MenuSpy:
    """counts what really opens: the tool's own popup (PW.draw_context_menu is called by wm.popup_menu while it builds the popup) and Blender's / Bforartists' own 3D view context menus (VIEW3D_MT_*context_menu draw functions)"""
    def __init__(self, PW): self.PW = PW; self.tool = []; self.other = []; self._orig = None; self._fn = {}

    def start(self):
        self.tool.clear(); self.other.clear(); PW = self.PW; self._orig = PW.draw_context_menu; spy = self
        def draw_spy(layout, C, jn): spy.tool.append(jn); return spy._orig(layout, C, jn)
        PW.draw_context_menu = draw_spy
        for nm in dir(bpy.types):
            if nm.startswith("VIEW3D_MT_") and nm.endswith("context_menu"):
                def f(self_, context, nm=nm): spy.other.append(nm)
                try: getattr(bpy.types, nm).append(f); self._fn[nm] = f
                except Exception: pass
        return self

    def stop(self):
        if self._orig is not None: self.PW.draw_context_menu = self._orig; self._orig = None
        for nm, f in self._fn.items():
            try: getattr(bpy.types, nm).remove(f)
            except Exception: pass
        self._fn.clear()


# what each preset binds for viewport navigation on the mouse buttons, written by hand from presets/keyconfig/Bforartists.py, keymap_data/blender_default.py and keymap_data/industry_compatible_data.py
# {preset: {(button, modifiers): effect}}; effect = what a drag with that button does to the view: rotate / move / zoom / nothing. A gesture is LOST exactly when its (button, modifiers) is bound to a navigation effect.
NAV = {
    "Bforartists": {("MIDDLEMOUSE", ()): "move", ("MIDDLEMOUSE", ("alt",)): "rotate", ("MIDDLEMOUSE", ("shift",)): "move", ("RIGHTMOUSE", ()): "rotate"},   # Bforartists.py: view3d.move MMB, view3d.rotate Alt+MMB, view3d.rotate RMB click-drag
    "Blender": {("MIDDLEMOUSE", ()): "rotate", ("MIDDLEMOUSE", ("shift",)): "move", ("MIDDLEMOUSE", ("ctrl",)): "zoom"},   # blender_default.py:1713-1728 (left button and right button: nothing on a plain 3 button mouse)
    "Industry_Compatible": {("LEFTMOUSE", ("alt",)): "rotate", ("MIDDLEMOUSE", ("alt",)): "move", ("RIGHTMOUSE", ("alt",)): "zoom", ("MIDDLEMOUSE", ()): "nothing"},   # industry_compatible_data.py:722-728
}
# the gestures of the tool and the (button, modifiers) each one needs
GESTURE_KEYS = {"move": ("LEFTMOUSE", ()), "rotate": ("LEFTMOUSE", ("ctrl",)), "twist": ("LEFTMOUSE", ("alt",)), "scale": ("RIGHTMOUSE", ("ctrl",)), "bend": ("RIGHTMOUSE", ("alt",)), "smooth": ("LEFTMOUSE", ("shift",))}


def expected_lost(preset, emulate=False):
    """the gestures whose button + modifiers navigation uses on this preset, from the hand-written NAV table above (and Emulate 3 Button Mouse with Alt: Alt + left button is the emulated middle button)"""
    out = set()
    for gid, key in GESTURE_KEYS.items():
        if gid == "move": continue
        if NAV.get(preset, {}).get(key, "nothing") != "nothing": out.add(gid)
    if emulate: out.add("twist")
    return out


# the modal of puppet.context_press as it was BEFORE the S2 fix (kept only for the control of the lost-release check: it must show that check can fail)
def old_press_modal_install(PW):
    cls = PW.PUPPET_OT_context_press; saved = (cls.invoke, cls.modal)
    def invoke(self, context, event): self.x0, self.y0 = event.mouse_x, event.mouse_y; context.window_manager.modal_handler_add(self); return {'RUNNING_MODAL'}
    def modal(self, context, event):
        if event.type == 'RIGHTMOUSE' and event.value == 'RELEASE':
            if abs(event.mouse_x - self.x0) + abs(event.mouse_y - self.y0) <= 6: bpy.ops.puppet.context_open('INVOKE_DEFAULT')
            return {'FINISHED'}
        if event.type == 'MOUSEMOVE' and abs(event.mouse_x - self.x0) + abs(event.mouse_y - self.y0) > 6: return {'FINISHED'}
        if event.type in {'ESC'}: return {'CANCELLED'}
        return {'RUNNING_MODAL'}
    cls.invoke = invoke; cls.modal = modal; return saved


def old_press_modal_restore(PW, saved): PW.PUPPET_OT_context_press.invoke, PW.PUPPET_OT_context_press.modal = saved


def running_modals(win):
    """idnames of the modal operators running in the window"""
    try: return [o.bl_idname for o in win.modal_operators]
    except Exception: return []


class HeaderRec:
    """records what the tool header draws: the props and the enum values of prop_enum (the Scale button is prop_enum(wm, "facegrab_mode", 'SCALE'))"""
    def __init__(self): self.props = []; self.enums = []
    def __getattr__(self, k):
        if k.startswith("__"): raise AttributeError(k)
        def f(*a, **kw):
            if k == "prop": self.props.append(a[1] if len(a) > 1 else kw.get("property"))
            elif k == "prop_enum": self.props.append(a[1] if len(a) > 1 else None); self.enums.append((a[1] if len(a) > 1 else None, a[2] if len(a) > 2 else kw.get("value")))
            return self
        return f
    def __setattr__(self, k, v):
        if k in ("props", "enums"): object.__setattr__(self, k, v)
