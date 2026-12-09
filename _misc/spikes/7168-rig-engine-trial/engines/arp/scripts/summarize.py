import json,sys
for s in sys.argv[1:]:
    d=json.load(open(f'<work>/engines/arp/results/arp__{s}.json'))
    A=d['A_size']; B=d['B_depth']; L=d['B_levels_summary']; D=d['D_no_script']['driver_tests']
    print('==',s,'run_s',d['run_seconds'])
    print(' size: bones',A['bones'],'deform',A['deform_bones'],'bendy',A['bendy_bones_segments_gt1'],'constraints',A['constraints_total'],'drivers',A['drivers']['total'],'cs widgets',A['widget_objects'],'collections',A['bone_collections'],'text',A['text_blocks_count'],'custom props pb',A['custom_properties_on_bones']['pose_bone_properties'])
    print(' ik constraints',A['ik_constraints'],'types',A['constraints_by_type'])
    print(' base pose bones',d['bones_with_non_rest_pose_in_file']['count'])
    print(' depth:',L)
    print(' histogram',B['levels_parents_free']['histogram_hops'],'noIK',B['levels_parents_free_no_ik_chain']['max_hops'])
    print(' drivers verdicts',D['verdicts'], 'not_working_count',D['not_working_count'])
    for v in d['C_cost']['variants']:
        print(' variant',v['name'],'ctl w/o effect',v.get('controls_without_effect'),'locked',v.get('controls_locked_in_ui'),'mesh_check',v.get('mesh_check',{}).get('max_vertex_move_between_frame_1_and_21_mm') if isinstance(v.get('mesh_check'),dict) else v.get('mesh_check'))
    print(' cost keys',list(d['C_cost']['variants'][0].keys())[:30])
    print(' ref drift',d['C_cost']['reference_chain']['drift_between_before_and_after_percent'])
    for v in d['E_F_roundtrip']['variants']:
        print(' EF',v['name'],v['same_session_vs_reloaded'],v.get('action_present_after_reload'),v.get('plain_blender'))
