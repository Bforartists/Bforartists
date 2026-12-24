# SPDX-License-Identifier: GPL-2.0-or-later
"""TEST ONLY (#7382): the live tests of the two earlier rounds drag from the shelf in Object Mode, where the removed kit switch put it. With BFA_KIT_SHIM set, this gives them that
switch back for the length of the test session: the armature asset shelf may show in Object and Pose Mode and the object shelf steps aside. The add-on's drop, adjust and build code
is what runs; only where the shelf appears differs. The new entry itself is covered by live_e1, live_e345, live_ea and live_w*."""
import bpy


def install():
    from bfa_rigging import shelf
    AST = shelf.VIEW3D_AST_bfa_rig_parts
    on = lambda context: getattr(context.window_manager, "bfa_rig_kit", False)
    AST.poll = classmethod(lambda cls, context: context.mode == 'EDIT_ARMATURE' or (on(context) and context.mode in {'OBJECT', 'POSE'}))
    own = bpy.types.VIEW3D_AST_object
    before = own.poll.__func__ if hasattr(own, "poll") else None
    own.poll = classmethod(lambda cls, context: not on(context) and (before is None or before(cls, context)))

    def redraw(self, context):
        for w in context.window_manager.windows:
            for a in w.screen.areas:
                a.tag_redraw()

    from bfa_rigging import wizard
    wizard.wanted = lambda ob: False          # Make Part opens Asset Edit Mode, as those tests expect (the wizard has live_w*)
    bpy.types.WindowManager.bfa_rig_kit = bpy.props.BoolProperty(name="Test: kit shelf", update=redraw)
