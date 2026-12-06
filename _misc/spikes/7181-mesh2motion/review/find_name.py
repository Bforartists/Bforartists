# Review: open a .blend (autoexec disabled), list every ID whose name or custom property contains a word.
# Run: bforartists.exe -b --factory-startup --disable-autoexec --python find_name.py -- <blend> <word>
import bpy, sys
p, word = sys.argv[sys.argv.index('--') + 1:][:2]
bpy.ops.wm.open_mainfile(filepath=p, load_ui=False, use_scripts=False)
w = word.lower()
for attr in dir(bpy.data):
    coll = getattr(bpy.data, attr, None)
    if not isinstance(coll, bpy.types.bpy_prop_collection):
        continue
    for idb in coll:
        name = getattr(idb, 'name', '')
        props = {k: str(idb[k])[:80] for k in idb.keys()} if hasattr(idb, 'keys') else {}
        if w in name.lower() or any(w in (k + v).lower() for k, v in props.items()):
            extra = ''
            if attr == 'actions':
                n = sum(len(cb.fcurves) for l in idb.layers for s in l.strips for cb in s.channelbags)
                extra = f' fcurves={n} range={tuple(idb.frame_range)} users={idb.users} fake={idb.use_fake_user}'
            print('REVIEW HIT', attr, repr(name), props, extra)
print('REVIEW actions:', [(a.name, a.users, a.use_fake_user) for a in bpy.data.actions])
for o in bpy.data.objects:
    ad = o.animation_data
    if ad:
        print('REVIEW anim', o.name, ad.action.name if ad.action else None, [t.name for t in ad.nla_tracks])
