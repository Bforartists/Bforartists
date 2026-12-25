# Weights Test (issue #7356): run one weighting method on the artist's meshes, and the Weigh button.
# Must never: lose the artist's parenting, pose or (on a failure) weights, or leave temporary data behind.
import time
import traceback

import bpy

from . import common as C
from . import controls


def options_for(entry, scene, meshes):
    """The method's default options plus the artist's choices, only for the controls it lists."""
    o = dict(entry["options"])
    have = entry["controls"]
    if "cut" in have:
        o["cut"] = scene.wtest_use_cut
    if "protect" in have:
        o["protect"] = scene.wtest_use_protect
    if "clothes" in have and scene.wtest_clothes == 'COPY':
        cloth = [m.name for m in meshes if m.wtest_clothing]
        if len(cloth) < len(meshes):         # the copy needs some skin to copy from
            o["clothes"] = cloth
    return o


def _protected(entry, scene, obj):
    return "protect" in entry["controls"] and scene.wtest_use_protect and C.PROTECT in obj.vertex_groups


def failure(entry, reply):
    """Words for a run that must not pass as success, else None. Only for entries marked "errors" in the list."""
    if not entry.get("errors"):
        return None
    if any("ring balance was not solved" in w for w in reply.get("warnings", [])):
        return "NOT SOLVED: the ring balance failed, the weights may not show your rings."
    if not reply.get("ok", True):
        return "FAILED: %s (%d points without weight)" % (
            reply.get("message", "the method reports a failure"), reply.get("points_without_weight", 0))
    return None


def run(context, entry, meshes, arm, options=None):
    """One method on these meshes. Object Mode must be on. Returns the method's reply plus "notes"."""
    scene = context.scene
    view = context.view_layer
    notes = []
    if options is None:
        options = options_for(entry, scene, meshes)
    everyone = list(meshes) + [arm]
    hidden = [(o, o.hide_get(), o.hide_viewport, o.hide_select) for o in everyone]
    for o in everyone:
        o.hide_viewport = o.hide_select = False
        o.hide_set(False)
    pose = arm.data.pose_position
    arm.data.pose_position = 'REST'
    view.update()

    # The method contract wants unparented meshes; keep what is needed to put the parent back.
    parents = []
    for o in meshes:
        if o.parent:
            world = o.matrix_world.copy()
            parents.append((o, o.parent, o.parent_type, o.parent_bone, o.matrix_parent_inverse.copy(),
                            o.matrix_basis.copy()))
            o.parent = None
            o.matrix_world = world
    view.update()
    backup = {o.name: C.snapshot(o) for o in meshes}
    old_mods = {o.name: {m.name for m in o.modifiers} for o in meshes}
    deform = set(C.deform_names(arm))
    for o in meshes:
        if _protected(entry, scene, o):
            continue
        if C.PROTECT in o.vertex_groups and scene.wtest_use_protect:
            notes.append("%s does not know Protect: protected points were weighted again" % entry["short"])
        for g in [g for g in o.vertex_groups if g.name in deform]:
            o.vertex_groups.remove(g)
    selected = [o for o in view.objects if o.select_get()]
    active = view.objects.active
    start = time.perf_counter()
    ok = False
    try:
        with C.loaded(entry) as module:
            with controls.capture_session(module) as sessions:
                reply = module.compute_weights(list(meshes), arm, dict(options))
        ok = True
    finally:
        for o in meshes:
            if not ok:
                C.restore(o, backup[o.name])
            # One Armature modifier per mesh: a method may add a second one beside the artist's own.
            mine = [m for m in o.modifiers if m.type == 'ARMATURE' and m.object == arm]
            for extra in mine[1:]:
                if extra.name not in old_mods[o.name]:
                    o.modifiers.remove(extra)
        for o, parent, ptype, pbone, inverse, basis in parents:
            o.parent, o.parent_type, o.parent_bone = parent, ptype, pbone
            o.matrix_parent_inverse, o.matrix_basis = inverse, basis
        arm.data.pose_position = pose
        for o, hide, viewport, select in hidden:
            o.hide_set(hide)
            o.hide_viewport, o.hide_select = viewport, select
        C.select_only(context, [o for o in selected if o.visible_get()], active)
        view.update()
    reply = dict(reply)
    reply.setdefault("seconds", time.perf_counter() - start)
    reply["notes"] = notes
    notes.extend(reply.get("warnings", []))
    if reply.get("rings_kept"):
        notes.append("%d rings kept as you set them (Measure Rings Again replaces them)" % reply["rings_kept"])
    reply["error"] = failure(entry, reply)
    if sessions and not reply["error"]:       # a failed solve is not reused: the next Re-solve starts over
        controls.remember_session(entry, meshes, arm, options, sessions[-1])
    else:
        controls.forget_session()
    C.last.setdefault("times", {})[C.time_key(entry, meshes)] = reply["seconds"]
    return reply


def busy(context, text):
    """Status bar text and the busy cursor; None puts both back."""
    if context.workspace:
        context.workspace.status_text_set(text)
    if context.window:
        context.window.cursor_modal_set('WAIT') if text else context.window.cursor_modal_restore()


def problem(context):
    arm = C.target_arm(context)
    if arm is None:
        return "Pick an armature"
    if not C.target_meshes(context):
        return "Select one or more meshes"
    if not C.deform_names(arm):
        return "The armature has no deforming bones"
    return None


class Stepped:
    """An operator that does its work in steps from a timer, so the status text is on screen first
    and Esc is seen between steps. Without a window it runs everything at once."""

    def execute(self, context):
        text = problem(context)
        if text:
            self.report({'ERROR'}, text)
            return {'CANCELLED'}
        self.steps = self.plan(context)
        if bpy.app.background or context.window is None:
            for label, work in self.steps:
                if not self._step(context, work):
                    return {'CANCELLED'}
            return self.done(context)
        self.index = 0
        busy(context, self.status(0))
        self.timer = context.window_manager.event_timer_add(0.3, window=context.window)
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def status(self, i):
        return "Weights Test: %s ... the window stops answering until it is done (%d of %d)" % (
            self.steps[i][0], i + 1, len(self.steps))

    def modal(self, context, event):
        if event.type == 'ESC':
            return self._end(context, self.abort(context))
        if event.type != 'TIMER':
            return {'RUNNING_MODAL'}
        if not self._step(context, self.steps[self.index][1]):
            return self._end(context, self.abort(context))
        self.index += 1
        if self.index == len(self.steps):
            return self._end(context, self.done(context))
        busy(context, self.status(self.index))
        return {'RUNNING_MODAL'}

    def _step(self, context, work):
        try:
            work()
            return True
        except Exception as error:
            traceback.print_exc()
            self.report({'ERROR'}, "Failed: %s" % error)
            return False

    def _end(self, context, result):
        context.window_manager.event_timer_remove(self.timer)
        busy(context, None)
        for area in context.screen.areas:
            area.tag_redraw()
        return result


class WTEST_OT_weigh(Stepped, bpy.types.Operator):
    bl_idname = "wtest.weigh"
    bl_label = "Weigh"
    bl_description = ("Weigh the selected meshes with the chosen method. Replaces their bone weights; "
                      "Ctrl+Z brings the old ones back. Once started it cannot be cancelled")
    bl_options = {'REGISTER', 'UNDO'}

    ask: bpy.props.BoolProperty(default=True, options={'SKIP_SAVE'})

    def invoke(self, context, event):
        arm, meshes = C.target_arm(context), C.target_meshes(context)
        if self.ask and arm and meshes:
            seconds, words = C.estimate(C.method(context.scene.wtest_method), meshes, arm)
            if seconds and seconds > 20:
                return context.window_manager.invoke_confirm(
                    self, event, title="This takes a while", confirm_text="Weigh",
                    message=words + ". The window stops answering and it cannot be cancelled.")
        return self.execute(context)

    def plan(self, context):
        entry = C.method(context.scene.wtest_method)

        def work():
            meshes, arm = C.target_meshes(context), C.target_arm(context)
            with C.object_mode(context):
                self.reply = run(context, entry, meshes, arm)
                controls.settle_session(context)
        return [(entry["name"], work)]

    def abort(self, context):
        return {'CANCELLED'}

    def done(self, context):
        r = self.reply
        C.last["result"] = ["Took %s" % C.nice_time(r["seconds"]), r.get("message", "")] + r["notes"]
        C.last["error"] = r["error"]
        level = {'INFO'} if r.get("ok") and not r.get("warnings") else {'WARNING'}
        if r["error"]:
            self.report({'ERROR'}, r["error"])
        else:
            self.report(level, "Weighed in %s. %s" % (C.nice_time(r["seconds"]), r.get("message", "")))
        return {'FINISHED'}


def register():
    bpy.utils.register_class(WTEST_OT_weigh)


def unregister():
    bpy.utils.unregister_class(WTEST_OT_weigh)
