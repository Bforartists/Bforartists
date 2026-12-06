# Review: dump an object's custom property (autoexec disabled).
import bpy, sys
p, obj, key = sys.argv[sys.argv.index('--') + 1:][:3]
bpy.ops.wm.open_mainfile(filepath=p, load_ui=False, use_scripts=False)
def dump(v, d=0):
    try:
        items = v.items()
    except Exception:
        return repr(v)[:200]
    return '{' + ', '.join(f'{k}: {dump(x, d+1)}' for k, x in items) + '}'
o = [x for x in bpy.data.objects if x.name == obj and x.library is None][0]
v = o[key]
print('REVIEW', key, dump(v)[:3000])
try:
    print('REVIEW to_dict', str(v.to_dict())[:3000])
except Exception as e:
    print('REVIEW no to_dict', e)
