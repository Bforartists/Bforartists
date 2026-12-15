# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Round 12 (windowed): the relative branch of `bfa_ora_path`. Save the .blend, Save Layered Image As next to it: the path is stored
# relative ("//one.ora"). Move the .blend and the .ora to ANOTHER folder (the old folder keeps a stale copy of the .ora), reopen,
# Save Layered Image: the file in the NEW folder is rewritten, the old one is not touched. A path that is on another drive cannot
# be made relative: the absolute path is kept (remember_path on a path of drive C: while the .blend is on D:, nothing is written there).
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui_common import *      # noqa: E402,F401,F403
from bfa_paint_layers_spike import ora   # noqa: E402

T = Test("x4_ora_relative")


def run_gen_persistent(test, gen_fn):
    """pcommon.run_gen with a PERSISTENT timer: the test opens a .blend, which would remove an ordinary timer."""
    g = gen_fn()
    st = {"splash": False}

    def tick():
        if not st["splash"]:
            st["splash"] = True
            w = bpy.context.window_manager.windows[0]
            w.event_simulate(type='MOUSEMOVE', value='NOTHING', x=5, y=5)
            w.event_simulate(type='ESC', value='PRESS', x=5, y=5)
            w.event_simulate(type='ESC', value='RELEASE', x=5, y=5)
            return 1.0
        try:
            return max(float(next(g)), 0.02)
        except StopIteration:
            pass
        except Exception:
            import traceback
            test.check("test script exception", False, traceback.format_exc().replace("\n", " | "))
        test.done()
        bpy.ops.wm.quit_blender()
        return None

    bpy.app.timers.register(tick, first_interval=1.0, persistent=True)
D = os.path.join(TMP, "x4")
A = os.path.join(D, "folder_a")
B = os.path.join(D, "folder_b", "moved")


def image_editor():
    win = bpy.context.window_manager.windows[0]
    area = next((a for a in win.screen.areas if a.type == 'IMAGE_EDITOR'), None)
    if area is None:
        area = max((a for a in win.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)
        area.type = 'IMAGE_EDITOR'
    S.update(win=win, area=area, space=area.spaces.active, region=next(r for r in area.regions if r.type == 'WINDOW'))
    return area.spaces.active


def gen():
    shutil.rmtree(D, ignore_errors=True)
    os.makedirs(A)
    os.makedirs(B)
    win, ie, v3 = yield from setup_ui_window()
    sd = S["space"]
    src = bpy.data.images.new("ora_rel", 64, 48, alpha=True)
    sd.image = src
    with ctx():
        bpy.ops.image.bfa_make_layered(image=src.name)
    blend_a = os.path.join(A, "paint.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_a)
    yield 0.3
    ora_a = os.path.join(A, "one.ora")
    with ctx():
        r = bpy.ops.bfa_pl.save_layered_as('EXEC_DEFAULT', filepath=ora_a)
    flat = bpy.data.images["ora_rel"]
    T.check("Save Layered Image As next to the saved .blend writes the file", 'FINISHED' in r and os.path.getsize(ora_a) > 100, str(r))
    T.check("the stored path is relative to the .blend", flat["bfa_ora_path"] == "//one.ora", flat["bfa_ora_path"])
    T.check("it resolves to the .ora in folder A", os.path.normcase(ora.remembered_path(flat)) == os.path.normcase(ora_a), ora.remembered_path(flat))
    bpy.ops.wm.save_as_mainfile(filepath=blend_a)       # the path is part of the file
    yield 0.3
    # move both to folder B; folder A keeps a stale copy of the .ora (old content, old time)
    blend_b = os.path.join(B, "paint.blend")
    ora_b = os.path.join(B, "one.ora")
    shutil.copy2(blend_a, blend_b)
    shutil.copy2(ora_a, ora_b)
    old_time = 1_000_000_000.0
    os.utime(ora_b, (old_time, old_time))
    os.utime(ora_a, (old_time, old_time))
    bpy.ops.wm.open_mainfile(filepath=blend_b)
    yield 1.0
    flat = bpy.data.images["ora_rel"]
    sd = image_editor()
    sd.image = flat
    yield 0.5
    T.check("after the move and reopen the remembered path points into folder B", os.path.normcase(ora.remembered_path(flat)) == os.path.normcase(ora_b), ora.remembered_path(flat))
    with ctx():
        r = bpy.ops.bfa_pl.save_layered('INVOKE_DEFAULT')
    yield 0.5
    T.check("Save Layered Image (no dialog) rewrites the .ora in the NEW folder", 'FINISHED' in r and os.path.getmtime(ora_b) > old_time + 1000, "%s mtime %s" % (r, os.path.getmtime(ora_b)))
    T.check("the .ora left in the OLD folder is not touched", os.path.getmtime(ora_a) == old_time, os.path.getmtime(ora_a))
    # another drive: relpath cannot be made, the absolute path stays (a drive C: path string only, nothing is written there)
    other = "C:\\bfa_spike_other_drive_not_written\\two.ora"
    flat = bpy.data.images["ora_rel"]
    ora.remember_path(flat, other)
    T.check("a path on another drive is stored absolute (blend on %s)" % os.path.splitdrive(bpy.data.filepath)[0], flat["bfa_ora_path"] == os.path.normpath(other), flat["bfa_ora_path"])
    T.check("and it resolves to itself", ora.remembered_path(flat) == os.path.normpath(other), ora.remembered_path(flat))
    # an unsaved blend: absolute, as before
    bpy.ops.wm.read_homefile(use_empty=True)
    yield 0.8
    im = bpy.data.images.new("ora_unsaved", 8, 8)
    ora.remember_path(im, ora_b)
    T.check("an unsaved .blend keeps the absolute path", os.path.isabs(im["bfa_ora_path"]), im["bfa_ora_path"])


run_gen_persistent(T, gen)
