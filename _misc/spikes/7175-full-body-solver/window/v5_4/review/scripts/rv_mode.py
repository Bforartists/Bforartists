"""review test I: the real puppet_tool_now() / tool_sync() headless (no patching): tool set in Pose Mode, then Object Mode, Edit Mode, back to Pose Mode, another tool.
bforartists -b --factory-startup <copy.blend> --python rv_mode.py -- <code dir> <rigify|plain> <out dir>"""
import sys, os, json, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import rv_common as RC
A = sys.argv[sys.argv.index("--") + 1:]
CODE, KIND, OUT = A[0], A[1], A[2]
sys.path.insert(0, CODE)
import window_setup as WS, puppet_window as PW
res = {}
try:
    info = WS.prepare(KIND, os.environ.get("TEMP", OUT), mode="keep"); res["prepare"] = info
except Exception: res["prepare"] = traceback.format_exc()[-800:]
C = PW.CORE; arm = bpy.data.objects[C.R.map["armature"]]


def snap(tag):
    sp = [s for w in bpy.context.window_manager.windows for a in w.screen.areas if a.type == 'VIEW_3D' for s in a.spaces if s.type == 'VIEW_3D']
    t = None
    try: t = bpy.context.workspace.tools.from_space_view3d_mode(bpy.context.mode, create=False); t = t.idname if t else None
    except Exception as e: t = repr(e)
    res[tag] = dict(mode=arm.mode, tool=t, tool_now=PW.puppet_tool_now(), synced_hidden=PW.tool_sync(), show_bones=[bool(s.overlay.show_bones) for s in sp],
                    others_hidden={o.name: o.hide_get() for o in bpy.context.view_layer.objects if o.type == 'ARMATURE' and o.name != arm.name})


def mode(m):
    with WS.override(): bpy.ops.object.mode_set(mode=m)


def tool(n):
    with WS.override(): bpy.ops.wm.tool_set_by_id(name=n)


try:
    snap("1 pose, puppet tool")
    mode('OBJECT'); snap("2 object mode")
    mode('EDIT'); snap("3 edit mode")
    mode('POSE'); snap("4 back to pose mode")
    tool("builtin.move"); snap("5 move tool")
    tool("puppet.tool"); snap("6 puppet tool again")
except Exception: res["error"] = traceback.format_exc()[-1200:]
json.dump(res, open(os.path.join(OUT, "mode_%s.json" % KIND), "w"), indent=1, default=str)
print(json.dumps(res, indent=1, default=str))
bpy.ops.wm.quit_blender()
