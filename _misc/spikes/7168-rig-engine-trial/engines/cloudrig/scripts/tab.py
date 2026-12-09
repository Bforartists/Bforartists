import json,sys
for f in sys.argv[1:]:
    r=json.load(open(f)); A=r['A_size']; B=r['B_levels_summary']; D=r['D_no_script']['driver_tests']; C=r['C_cost']
    print('###',r['id'])
    print('bones',A['bones'],'def',A['deform_bones'],'bendy',A['bendy_bones_segments_gt1'],'cons',A['constraints_total'],A['constraints_by_type'])
    print('drivers',A['drivers']['total'],A['drivers']['by_driver_type'],'vartypes',A['drivers']['variable_types'],'fcmod',A['drivers']['with_fcurve_modifiers'],'onobj',A['drivers']['on_object'],'ondata',A['drivers']['on_armature_data'])
    print('props',A['custom_properties_on_bones'],'collections',A['bone_collections'],'widgets',A['widget_objects'],'shapes',A['bones_with_custom_shape'],'texts',A['text_blocks_in_file'])
    print('B',B)
    bd=r['B_depth']
    print('hist hops',bd['levels_parents_free']['histogram_hops'],'cyc strict',bd['strict']['all_edges']['cycles_found'],'strict all max/med',bd['strict']['all_edges']['max_chain_bones'],bd['strict']['all_edges']['median_chain_bones'], 'leaf view',bd['strict_property_reads_are_leaves']['all_edges']['max_chain_bones'])
    print('D',D['verdicts'])
    for x in D['not_working'] if 'not_working' in D else []: print('   nw',json.dumps(x)[:300])
    for v in C['variants']:
        print('variant',v['name'],'without_effect',v.get('controls_without_effect'),'locked',v.get('controls_locked_in_ui'),'n',v.get('n_controls') or len(v.get('controls',[])))
    print('mesh',json.dumps(C.get('meshes_used'))[:300], 'refdrift',C['reference_chain']['drift_between_before_and_after_percent'])
    print('E',json.dumps(r['E_F_roundtrip'])[:900])
