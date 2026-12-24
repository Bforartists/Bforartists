import os
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "code_patched", "bfa_rigging")
def ed(f, pairs):
    p = os.path.join(R, f); raw = open(p, "rb").read(); crlf = b"\r\n" in raw; s = raw.decode("utf8").replace("\r\n", "\n")
    for a, b in pairs:
        assert s.count(a) == 1, (f, s.count(a), a[:80]); s = s.replace(a, b)
    open(p, "wb").write((s.replace("\n", "\r\n") if crlf else s).encode("utf8"))
ed("wizard.py", [
# 1 the wizard for an armature drawn in Edit Mode and never left
('''    if ob is None or ob.type != 'ARMATURE' or ob.data.get("bfa_rigging_kit") or not len(ob.data.bones):
        return False
''', '''    if ob is None or ob.type != 'ARMATURE' or ob.data.get("bfa_rigging_kit"):
        return False
    if not len(ob.data.edit_bones if ob.mode == 'EDIT' else ob.data.bones):          # review patch: bones drawn in Edit Mode are not in data.bones until Edit Mode is left
        return False
'''),
# 2 plus / minus keep the answers
('''    n = len(WZ["joints"]) + delta
    if not 3 <= n <= 14:
        return
    k = max(0, min(bend_index(), n - 1))
''', '''    n = len(WZ["joints"]) + delta
    if not 3 <= n <= 14:
        return
    if WZ.get("answered"):          # review patch: a joint that was clicked is an answer: + adds an empty bend after this step's joint, - takes this step's joint out, nothing else changes
        i = max(0, min(bend_index(), len(WZ["joints"]) - 2))
        at = i + 1 if delta > 0 else max(1, i)
        old = list(range(len(WZ["joints"])))
        if delta > 0:
            old.insert(at, None)
        else:
            old.pop(at)
        new_of = {o: k for k, o in enumerate(old) if o is not None}
        WZ["joints"] = [None if o is None else WZ["joints"][o] for o in old]
        WZ["names"] = joint_names(WZ["template"], n)
        WZ["plug"] = new_of.get(WZ["plug"], 0)
        WZ["sock"] = {new_of[o]: kind for o, kind in WZ["sock"].items() if o in new_of}
        WZ["step"] = 1 + min(at, n - 1)
        _changed()
        return
    k = max(0, min(bend_index(), n - 1))
'''),
('''    WZ.update(template=tpl, label=t["label"], accepts=t["accepts"], plug=0, sock={}, clicked=False)
''', '''    WZ.update(template=tpl, label=t["label"], accepts=t["accepts"], plug=0, sock={}, clicked=False, answered=False)
'''),
('''    WZ["clicked"] = True
    _changed()
''', '''    WZ["clicked"] = WZ["answered"] = True
    _changed()
'''),
# 3 saving the file does not throw the answers away
('''@persistent
def _before_save(_dummy):
    end()          # the armature is hidden only for the session: a saved file must not keep it that way
''', '''@persistent
def _before_load(_dummy):
    end()          # what the wizard holds belongs to the file that goes away


@persistent
def _before_save(_dummy):
    """review patch: the armature is hidden and at rest only for the session: a saved file must not keep it that way. It is put back for the save and the wizard goes on after it
    (_after_save); ending the wizard here threw the artist's answers away on Ctrl+S."""
    rig = rig_of() if WZ else None
    if rig is not None:
        rig.data.pose_position = WZ["pose_position"]
        rig.hide_set(WZ["was_hidden"])


@persistent
def _after_save(_dummy):
    rig = rig_of() if WZ else None
    if rig is not None:
        rig.data.pose_position = 'REST'
        rig.hide_set(True)


def _handlers():
    h = bpy.app.handlers
    return [(h.save_pre, _before_save), (h.save_post, _after_save), (h.save_post_fail, _after_save), (h.load_pre, _before_load)]
'''),
('''    bpy.app.handlers.save_pre.append(_before_save)
    bpy.app.handlers.load_pre.append(_before_save)
''', '''    for lst, fn in _handlers():
        lst.append(fn)
'''),
('''    for lst in (bpy.app.handlers.save_pre, bpy.app.handlers.load_pre):
        if _before_save in lst:
            lst.remove(_before_save)
''', '''    for lst, fn in _handlers():
        if fn in lst:
            lst.remove(fn)
'''),
# 4 the warnings of Save Armature Asset are not swallowed
('''        self.report({'INFO'}, "Armature asset saved: it is on the shelf in Armature Edit Mode. Test tries a drop")
''', '''        if msgs:          # review patch: what points outside the asset, no deform bone: Asset Edit Mode says it, the wizard must too
            P.PE["messages"] = list(msgs)
            self.report({'WARNING'}, "Armature asset saved, but: " + " ".join(msgs))
        else:
            self.report({'INFO'}, "Armature asset saved: it is on the shelf in Armature Edit Mode. Test tries a drop")
'''),
# 5 the buttons for a hidden tool settings bar
('''class BFA_RIG_OT_wizard_start(bpy.types.Operator):
''', '''def draw_shelf(layout, context):
    """review patch: the wizard's buttons in the tool shelf, so that it can be finished while the tool settings bar is hidden"""
    st = step()
    number, _line = title()
    layout.label(text="Wizard: %s" % number.replace("Step ", "step "))
    if st == "what":
        for t in ORDER:
            layout.operator("bfa_rig.wizard_template", text="From this rig" if t == "propose" else TEMPLATES[t]["label"], icon='BONE_DATA').template = t
    else:
        layout.operator("bfa_rig.wizard_step", text="Back", icon='TRIA_LEFT').action = 'BACK'
        if st == "name":
            layout.prop(context.window_manager, "bfa_rig_wiz_name", text="", placeholder="Name")
            layout.operator("bfa_rig.wizard_save", text="Save Armature Asset", icon='CHECKMARK')
        else:
            layout.operator("bfa_rig.wizard_step", text="Next", icon='TRIA_RIGHT').action = 'NEXT'
            layout.operator("bfa_rig.wizard_step", text="Skip", icon='FORWARD').action = 'SKIP'
    layout.operator("bfa_rig.wizard_leave", text="Leave", icon='X')


class BFA_RIG_OT_wizard_start(bpy.types.Operator):
'''),
('''"  (the tool settings bar is hidden: show it to get the buttons)"''', '''"  (the tool settings bar is hidden: the buttons are in the Rig tab of the tool shelf)"'''),
# the picture buttons of step 1 had no icon
('''                row.operator("bfa_rig.wizard_template", text="From rig").template = t
''', '''                row.operator("bfa_rig.wizard_template", text="From rig", icon='BONE_DATA').template = t
'''),
('''                row.operator("bfa_rig.wizard_template", text=CARD_LABEL.get(t) or TEMPLATES[t]["label"]).template = t
''', '''                row.operator("bfa_rig.wizard_template", text=CARD_LABEL.get(t) or TEMPLATES[t]["label"], icon='BONE_DATA').template = t
'''),
('''            row.operator("bfa_rig.wizard_socket", text=text, depress=at in WZ["sock"]).index = at
''', '''            row.operator("bfa_rig.wizard_socket", text=text, icon='CHECKBOX_HLT' if at in WZ["sock"] else 'CHECKBOX_DEHLT', depress=at in WZ["sock"]).index = at
'''),
])
ed("partedit_ui.py", [
('''        return ob is not None and ob.type == 'ARMATURE' and not P.active() and context.mode in {'OBJECT', 'POSE', 'EDIT_ARMATURE'}

    def execute(self, context):
        from . import wizard
        if wizard.wanted(context.object):
''', '''        from . import wizard          # review patch: not while the wizard is on (it started over and dropped the answers)
        return ob is not None and ob.type == 'ARMATURE' and not P.active() and not wizard.active() and context.mode in {'OBJECT', 'POSE', 'EDIT_ARMATURE'}

    def execute(self, context):
        from . import wizard
        ob = context.object
        if wizard.wanted(ob) or (C.has(ob) and not ob.data.get("bfa_rigging_kit")):          # review patch: the wizard on an asset or a draft too, that is what the entry says; Edit Armature Asset opens the editor
'''),
('''        if P.active():
            if not PE.get("readonly"):
                col.operator("bfa_rig.part_mark"''', '''        from . import wizard
        if wizard.active():          # review patch
            wizard.draw_shelf(col, context)
        elif P.active():
            if not PE.get("readonly"):
                col.operator("bfa_rig.part_mark"'''),
])
ed("partedit.py", [
# Asset Edit Mode: a saved file keeps the armature's own settings
('''def register():
    for c in (BFA_RIG_GT_part_handle, BFA_RIG_GGT_part):
''', '''@bpy.app.handlers.persistent
def _before_save(_dummy):
    """review patch: rest position and In Front are on for the session only; a file saved meanwhile must hold the armature's own settings"""
    rig = rig_of() if PE.get("active") else None
    if rig is not None:
        rig.data.pose_position = PE["pose_position"]
        rig.show_in_front = PE["show_front"]


@bpy.app.handlers.persistent
def _after_save(_dummy):
    rig = rig_of() if PE.get("active") else None
    if rig is not None:
        rig.data.pose_position = 'REST'
        rig.show_in_front = True


def _handlers():
    h = bpy.app.handlers
    return [(h.save_pre, _before_save), (h.save_post, _after_save), (h.save_post_fail, _after_save)]


def register():
    for lst, fn in _handlers():
        lst.append(fn)
    for c in (BFA_RIG_GT_part_handle, BFA_RIG_GGT_part):
'''),
('''def unregister():
    end_session(quiet=True)
''', '''def unregister():
    end_session(quiet=True)
    for lst, fn in _handlers():
        if fn in lst:
            lst.remove(fn)
'''),
])
# multi-object Edit Mode
ed("entry.py", [
('''def back_to_edit(context, rig, new_bones, first_build=False):
''', '''def back_to_edit(context, rig, new_bones, first_build=False, others=()):
'''),
('''    for o in context.view_layer.objects:
        o.select_set(o == rig)
    context.view_layer.objects.active = rig
    if rig.mode != 'EDIT':
''', '''    for o in context.view_layer.objects:
        o.select_set(o == rig or o.name in others)          # review patch: `others` = the armatures that were in Edit Mode together with this one; they go back too
    context.view_layer.objects.active = rig
    if rig.mode != 'EDIT':
'''),
('''            lay.operator("bfa_rig.wizard_leave", icon='X')
''', '''            W.draw_shelf(lay, context)
'''),
])
ed("drop.py", [
('''        edit_rig.update_from_editmode()
        bpy.ops.object.mode_set(mode='OBJECT')
        if rig is not edit_rig:
''', '''        edit_rig.update_from_editmode()
        edit_others = [o.name for o in context.objects_in_mode if o != edit_rig]          # review patch: multi-object Edit Mode is entered again with all of them
        bpy.ops.object.mode_set(mode='OBJECT')
        if rig is not edit_rig:
'''),
('''            entry.back_to_edit(context, edit_rig, [])
''', '''            entry.back_to_edit(context, edit_rig, [], others=edit_others)
'''),
('''rep["bones"], first_build=True)''', '''rep["bones"], first_build=True, others=edit_others)'''),
])
ed("contract.py", [
('''    plug = c.get("plug") or {}
    if js and c["kind"] != "spine" and not plug.get("joint"):
''', '''    if arm is not None:          # review patch: two joints on one spot give a piece without length, which the drop cannot place
        at = [arm.bones[j["bone"]].head_local if j.get("end") == "head" else arm.bones[j["bone"]].tail_local for j in js if j.get("bone") in arm.bones]
        if len(at) == len(js):
            for i, k in [(i, k) for i in range(len(js)) for k in range(i + 1, len(js))]:
                if (at[i] - at[k]).length < 1e-5:
                    err.append("%s and %s are at the same place. Put one of them on another bone end." % (js[i].get("label") or js[i]["id"], js[k].get("label") or js[k]["id"]))
    plug = c.get("plug") or {}
    if js and c["kind"] != "spine" and not plug.get("joint"):
'''),
])
