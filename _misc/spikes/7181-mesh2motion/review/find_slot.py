# Review: print action slots, AnimData slot identifiers and ID properties for a .blend (autoexec disabled).
import bpy, sys
p = sys.argv[sys.argv.index('--') + 1]
bpy.ops.wm.open_mainfile(filepath=p, load_ui=False, use_scripts=False)
for a in bpy.data.actions:
    print('REVIEW action', a.name, 'slots', [(s.identifier, s.name_display) for s in a.slots], 'idprops', list(a.keys()))
for o in bpy.data.objects:
    ad = o.animation_data
    if ad:
        print('REVIEW animdata', o.name, 'slot', ad.action_slot.identifier if ad.action_slot else None,
              'last_slot_identifier', getattr(ad, 'last_slot_identifier', None), 'suitable', getattr(ad, 'action_suitable_slots', None) and [s.identifier for s in ad.action_suitable_slots])
    print('REVIEW obj props', o.name, list(o.keys()))
