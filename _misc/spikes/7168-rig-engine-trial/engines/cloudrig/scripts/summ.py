import json,sys
r=json.load(open(sys.argv[1]))
def short(o,d=0,mx=3):
    return json.dumps(o)[:1500]
print(list(r.keys()))
for k in ('A_size',):
    print(k, short(r.get(k)))
print("B_levels_summary", short(r.get('B_levels_summary')))
C=r.get('C_cost',{})
for v in C.get('variants',[]) if isinstance(C.get('variants'),list) else C.get('variants',{}).values():
    print({k:v.get(k) for k in ('name','controls_without_effect','controls_locked_in_ui')})
print("mesh_check", short(C.get('mesh_check')))
print("D", short(r.get('D_script_free',r.get('D'))))
print("E", short(r.get('E_save_load',r.get('E'))))
