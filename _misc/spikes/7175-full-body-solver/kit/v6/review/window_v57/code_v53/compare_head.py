import json
def g(d,path):
    for k in path.split("/"):
        try: d=d[k]
        except Exception: return None
    return d
items=["1_toggles_do_not_move/joint_mm","2_pins_across_three_drags/worst_pin_mm","2_pins_across_three_drags/worst_rot_deg","2b_pin_placed_after_drag_held_mm","3_cancel_restores/worst_channel_abs","3_cancel_restores/worst_joint_mm",
"3b_cancel_while_pending/worst_joint_mm","3b_cancel_while_pending/all_were_pending","8_worst_rig_moved_by_the_switch_itself_mm","8_worst_toggled_joint_jump_mm","8_worst_any_joint_jump_mm","9_pin_across_undo/pinned_hand_after_next_drag_vs_captured_mm","10_worst_return_error_mm",
"14_step_ms_all/median","14_step_ms_all/p95","14_step_ms_all/worst","7_step_ms_headless_pin_hips_hand_drag/median","7_step_ms_headless_pin_hips_hand_drag/worst"]
for k in ("hand_R","hips","foot_L","chest","hand_R hips pinned","hips feet pinned"): items+= ["14_erratic_300/%s/%s"%(k,f) for f in ("step_median_ms","step_p95_ms","step_worst_ms","settle_ticks_at_end","pops_gt_5x_mouse_and_3mm","worst_jump_mm")]
for k in ("hand_R 600 mm free","foot_R 600 mm free","hips 600 mm free","hand_R 600 mm hips pinned","hand_R 1200 mm free"): items+=["11_flick_tick_by_tick/%s/%s"%(k,f) for f in ("n_ticks","step_ms","tick_ms_worst","worst_joint_jump_any_event_mm","final_miss_mm")]
for k in ("hand_R 1.0 heights","hand_R 2.5 heights","hand_R 5.0 heights"): items+=["12_far_target_release/%s/%s"%(k,f) for f in ("first_step_ms","release_ms")]
for k in ("hand_R free","hand_R flick","hand_R hips pinned","hips feet pinned"): items.append("10_out_and_back_joint_mm/"+k)
rows=[]
for kind in ("plain","rigify"):
    n=json.load(open("results/headless_%s.json"%kind)); o=json.load(open("../v5_2_window/results/headless_%s.json"%kind))
    for it in items:
        a=g(o,it); b=g(n,it)
        if a is None and b is None: continue
        rows.append((kind,it,a,b))
def f(x): return "-" if x is None else (("%.3g"%x) if isinstance(x,float) else str(x))
out=["rig | item | v5.2 | v5.3 | change"]
for kind,it,a,b in rows:
    ch=""
    if isinstance(a,(int,float)) and isinstance(b,(int,float)) and not isinstance(a,bool):
        ch="better" if b<a*0.95-1e-9 else ("worse" if b>a*1.05+1e-9 else "same")
        if "all_were_pending" in it: ch=""
    out.append("%s | %s | %s | %s | %s"%(kind,it,f(a),f(b),ch))
open("results/headless_compare_v52_v53.txt","w").write("\n".join(out))
import collections
c=collections.Counter((r.split(" | ")[0],r.split(" | ")[-1]) for r in out[1:]); print(c)
