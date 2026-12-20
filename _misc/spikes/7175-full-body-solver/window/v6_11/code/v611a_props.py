"""v611a_props.py - V611 (A): the WindowManager properties of slice A, registered from face_grab.register() next to the facegrab_* ones (one call). No UI here: other slices draw them.
  puppet_hands        PUPPET (default) | CONTROLS : fingers are solver chains (pull a fingertip, hand and arm follow; pins on fingertips) or driven by the rig's finger controls through the direct face grab
  puppet_elastic      0..1 (DEFAULT_ELASTIC = 0.4, the only place the default is written): the ONE elastic slider. It is read by the solver at every solve (solve_puppet.ELASTIC_SRC, so a file reload cannot leave it stale)
                      and by hand_bend through facegrab_elastic (kept equal to it). V611 (R-S4): it sets ONLY the share of the trunk in a limb pull; the soft limit strength stays what the Soft limits slider says
                      (the old puppet_body_elastic property that scaled the strength by 1 - elastic is gone: puppet_window.soft_limit_apply reads it with getattr(..., 0.0), so it now passes the slider through unchanged)
  puppet_mirror       False                       : a drag of a joint also drives its left / right partner (v611a_mirror.py)"""
import bpy
from bpy.app.handlers import persistent


DEFAULT_ELASTIC = 0.4   # V611 (R-S5): THE default of the Elastic slider (and of the finger follow value that hand_bend reads); nothing else writes a default


def elastic_value():
    """V611 (R-S5): the Elastic value now (the slider), for the solver; raises when the property does not exist (the solver then keeps its last value)"""
    return float(bpy.context.window_manager.puppet_elastic)


def _one_elastic(self, context):
    """V611 (M16, R-S5): the single Elastic slider drives the finger follow value (facegrab_elastic, read by hand_bend) and the solver (ELASTIC is read from the slider at every solve; this also writes it now, for code that reads the global directly)."""
    wm = bpy.context.window_manager; v = float(wm.puppet_elastic)
    try: wm.facegrab_elastic = v
    except Exception: pass
    import sys; sp_ = sys.modules.get("solve_puppet")
    if sp_ is not None and hasattr(sp_, "ELASTIC"): sp_.ELASTIC[0] = v; sp_.ELASTIC_SRC[0] = elastic_value


@persistent   # V611 (R-S5): survives the file load
def _after_load(*a):
    """V611 (R-S5): File > Open / Revert put the WindowManager props back to their defaults: write the slider value into the finger follow value and the solver again"""
    try: _one_elastic(None, None)
    except Exception as e: print("puppet elastic reload:", repr(e))


def register():
    W = bpy.types.WindowManager; P = bpy.props
    W.puppet_hands = P.EnumProperty(name="Hands", description="How the fingers are handled: as part of the body solver or by the rig's own finger controls", default='PUPPET',
                                    items=[('PUPPET', "Puppet", "Fingers are solver chains: pull a fingertip past its reach and the hand, the arm and then the body follow; fingertips can be pinned"),
                                           ('CONTROLS', "Controls", "Fingers are moved through the rig's finger controls with the direct grab (face grab way)")])
    W.puppet_elastic = P.FloatProperty(name="Elastic", description="How much the rest follows a pull: neighbouring fingers and the body. 0 = the nearest joints move first and the rest only follows when limits are reached; 1 = the whole body is as elastic as a doll. Pins stay exact at every value", default=DEFAULT_ELASTIC, min=0.0, max=1.0, subtype='FACTOR', update=_one_elastic)   # V611 (M16): one slider for both old ones
    W.puppet_mirror = P.BoolProperty(name="Mirror", description="Dragging a joint also drags its left or right partner to the mirrored place", default=False)
    try: W.facegrab_elastic = P.FloatProperty(name="Elastic", description="How much the neighbouring fingers and the palm follow a pulled finger (follows the Elastic slider)", default=DEFAULT_ELASTIC, min=0.0, max=1.0, subtype='FACTOR')   # V611 (R-S5): re-declared here with the one default (face_grab.py declares it with 0.5 just before this call; the same line there should read default=v611a_props.DEFAULT_ELASTIC)
    except Exception: pass
    if _after_load not in bpy.app.handlers.load_post: bpy.app.handlers.load_post.append(_after_load)
    _after_load()
