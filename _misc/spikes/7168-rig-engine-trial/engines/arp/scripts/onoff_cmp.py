import json, sys, math, importlib.util
sys.path.insert(0,'.')
on=json.load(open(sys.argv[1])); off=json.load(open(sys.argv[2]))
print("handlers added (on):",on['handlers_added'],"| off:",off['handlers_added'])
print("rna props added on:",on['rna_props_added_count'],"off:",off['rna_props_added_count'], "ops on",on['arp_ops_count'],"off",off['arp_ops_count'])
print("driver ns", on['driver_namespace_keys'], off['driver_namespace_keys'])
print("unresolved vars on/off", on['unresolved_driver_vars'], off['unresolved_driver_vars'], "of", on['driver_variables_checked'], "invalid drivers", on['drivers_invalid'], off['drivers_invalid'])
for v in on['poses']:
    a=on['poses'][v]['mats']; b=off['poses'][v]['mats']
    mt=0
    for k in a:
        for i in (3,7,11):
            mt=max(mt,abs(a[k][i]-b[k][i])) if len(a[k])==16 else mt
    mm=0
    for m in on['poses'][v]['mesh']:
        for p,q in zip(on['poses'][v]['mesh'][m],off['poses'][v]['mesh'][m]):
            mm=max(mm,max(abs(x-y) for x,y in zip(p,q)))
    print(v,"deform max matrix translation diff (m):",mt,"max entry diff all:",max(abs(x-y) for k in a for x,y in zip(a[k],b[k])),"mesh max coord diff (m):",mm)
