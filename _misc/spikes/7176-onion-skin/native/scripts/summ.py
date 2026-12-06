import json, sys
for k in sys.argv[1:]:
    j = json.load(open(r"D:\bfa_spikes_work\7176-native\results\bench_%s.json" % k))
    keys = ["build_ms_first","build_ms_median_rest","build_mem_mib","later_fills_median_ms","later_fill_eval_median_ms","later_fill_extract_median_ms","scrub_fill_median_ms","bones_only_median_ms","fill_after_pose_edit_ms","fresh_total_median_ms","fresh_build_median_ms","fresh_fill_median_ms","rebuild_in_place_median_ms","nocap_median_ms","nocap_verts_per_frame","cap0_first_ms","cap0_median_ms","cap0_verts_per_frame","fill_after_scene_edit_with_cap_ms"]
    print(k, {x: (round(j[x],2) if isinstance(j.get(x), float) else j.get(x)) for x in keys})
    print("  first_fill", round(j["first_fill"]["total_ms"][0],2), "exact", j["exact_vs_playhead_max_diff"], "pose", j["pose_edit_seen_by_cache_max_diff"])
    print("  cap0 vs simplified truth", j["cap0_vs_simplified_truth_max_diff"], "scene reset", j["private_scene_after_user_scene_edit"], "reapplied", j["cap_reapplied_after_scene_edit"])
    print("  handlers", j["handlers_during_fills"], "main", j["main_info_after_fill"], "catchup", j["main_catchup_baseline_ms"], j["main_catchup_after_fills_ms"], "user simplify", j["user_scene_simplify_untouched"], "status after pose edit", j["status_after_pose_edit"])
