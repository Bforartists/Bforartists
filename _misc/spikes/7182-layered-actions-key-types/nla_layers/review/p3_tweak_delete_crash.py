"""Claim 12 / 7: deleting the tweaked track or action while tweaking, then leaving tweak mode. One case per process.
Usage: bforartists -b --factory-startup --python p3_tweak_delete_crash.py -- <case>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlib import *
case = sys.argv[sys.argv.index("--") + 1]
reset()
ob = make_rig(); ad = ob.animation_data_create()
tr = []
for i, n in enumerate(("Base", "L1", "L2")):
    a, s = new_action(n, ob, bone_curves("root", "location", [(1, (i, 0, 0)), (40, (i, 0, 0))]))
    tr.append(add_track(ad, a, s, n, blend='REPLACE' if i == 0 else 'COMBINE'))
(t1, s1) = tr[1]
select_strip(ad, t1, s1)
enter_rna = case.startswith("rna")
if enter_rna:
    ad.use_tweak_mode = True
else:
    with ctx('NLA_EDITOR', ob):
        bpy.ops.nla.tweakmode_enter(use_upper_stack_evaluation=True)
print("CASE", case, "tweak", ad.use_tweak_mode, "flag", bpy.context.scene.is_nla_tweakmode)
if "pyremove_track" in case:
    ad.nla_tracks.remove(t1)
elif case.endswith("op_tracks_delete"):
    for t in ad.nla_tracks: t.select = (t.name == "L1")
    with ctx('NLA_EDITOR', ob):
        try:
            print("tracks_delete ->", bpy.ops.nla.tracks_delete())
        except Exception as e:
            print("tracks_delete refused:", str(e).strip()[:100])
elif case.endswith("remove_action"):
    bpy.data.actions.remove(bpy.data.actions["L1"])
print("after delete: tracks", [t.name for t in ad.nla_tracks], "tweak", ad.use_tweak_mode)
ev(10); ev(11)
print("evaluated")
if "save" in case:
    fp = os.path.join(HERE, "p3_%s.blend" % case)
    bpy.ops.wm.save_as_mainfile(filepath=fp); bpy.ops.wm.open_mainfile(filepath=fp)
    ob = bpy.data.objects["Rig"]; ad = ob.animation_data
    print("reloaded: tweak", ad.use_tweak_mode, "tracks", [t.name for t in ad.nla_tracks])
    ev(12)
    print("evaluated after reload")
if bpy.context.scene.is_nla_tweakmode:
    with ctx('NLA_EDITOR', ob):
        print("exit op ->", bpy.ops.nla.tweakmode_exit())
else:
    ad.use_tweak_mode = False
    print("rna exit done")
ev(12)
print("SURVIVED", case)
