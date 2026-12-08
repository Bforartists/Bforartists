import bpy, json, sys, importlib.util
spec=importlib.util.spec_from_file_location("hm","<work>/method/harness_v2.py")
H=importlib.util.module_from_spec(spec); spec.loader.exec_module(H)
for f in sys.argv[sys.argv.index('--')+1:]:
    on=json.load(open(f+'__on.json')); off=json.load(open(f+'__off.json'))
    print(f.split('/')[-1],'on operators/types:',on['operators_present'],on['panel_types'],'| off:',off['operators_present'],off['panel_types'])
    print('  obj.cloudrig prop on/off',on['has_prop_cloudrig_on_armature_obj'],off['has_prop_cloudrig_on_armature_obj'],'bonecoll cloudrig_info on/off',on['has_bonecoll_cloudrig_info'],off['has_bonecoll_cloudrig_info'],'collections visible at load equal',on['collections_visible_at_load']==off['collections_visible_at_load'])
    for v in on['variants']:
        a=on['variants'][v]['matrices'];b=off['variants'][v]['matrices']
        c=H.compare_matrices(a,b)
        print('  variant',v,'deform on vs off: mm',round(c['max_translation_mm'],6),'deg',round(c['max_rotation_deg'],6),'scale',c['max_scale_rel'],'collections equal',on['variants'][v]['collections_visible']==off['variants'][v]['collections_visible'])
