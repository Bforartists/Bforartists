"""Open a saved copy and report which actions are in the file and what the rig has assigned.
  bforartists -b --factory-startup <saved.blend> --python check_saved_action.py -- <out.json>
"""
import bpy, sys, json
OUT = sys.argv[sys.argv.index("--") + 1]
res = {"actions": [(a.name, a.users, a.use_fake_user) for a in bpy.data.actions],
       "rigs": {o.name: (o.animation_data.action.name if o.animation_data and o.animation_data.action else None)
                for o in bpy.data.objects if o.type == 'ARMATURE'}}
json.dump(res, open(OUT, "w"), indent=1)
print("SAVED CHECK", res)
