"""REVIEW v6.3 item 4.3: the hover fade through the real draw callback with a fake clock: tag_redraw counts when idle / hovering / hover ends, dict growth, timers, nothing left after unregister.  -- <out> <kind>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv, draw34h
A = sys.argv[sys.argv.index("--") + 1:]; OUT, KIND = A[0], A[1]
G = rv.init(KIND, OUT); C, R, S, PW = G["C"], G["R"], G["S"], G["PW"]
rec, area, clock, ctx = draw34h.install(PW, G); res = {}; L = lambda *a: print("HOV34", *a, flush=True)
bpy.context.window_manager.puppet_w5.show_overlay = True
C.fade.alpha = {}
def frames(n, dt=0.016, label=""):
    """n draws, dt apart; returns (tag_redraw calls, alpha of the hovered joint at the last draw, dict size, first alpha seen)"""
    n0 = area.n_tag; firsts = []
    for i in range(n):
        clock.t += dt; PW._draw_overlay(); firsts.append({k: round(v, 3) for k, v in C.hover_fade.get("a", {}).items()})
    return dict(label=label, draws=n, tag_redraws=area.n_tag - n0, alpha_trace=firsts[:3] + ["..."] + firsts[-1:], dict_size=len(C.hover_fade.get("a", {})))
C.hover = None; rec.clear(); C._draw_err = None; PW._draw_overlay(); res["first_ever_draw_no_hover"] = dict(items_drawn=len(rec.items), draw_error=getattr(C, "_draw_err", None), texts=len([i for i in rec.items if i[0] == "text"]))   # RV63: a draw before any hover
timers0 = (bpy.app.timers.is_registered(PW._watch), bpy.app.timers.is_registered(PW._fade_tick))
res["timers_at_start"] = dict(watch=timers0[0], fade_tick=timers0[1])
C.hover = None; res["idle_300_draws"] = frames(300, label="idle, no hover")
jn = S.names[len(S.names) // 2]; C.hover = jn
r = frames(40, label="hover on %s: 40 draws at 16 ms" % jn); res["hover_start"] = r
res["hover_hold_300"] = frames(300, label="still hovering, 300 draws")
C.hover = None; res["hover_end"] = frames(40, label="hover ended: 40 draws")
res["idle_after_300"] = frames(300, label="idle after the fade, 300 draws")
# first draw after a LONG idle (a real mouse: the draw has not run for 5 s): is the fade-in seen?
clock.t += 5.0; C.hover = jn; n0 = area.n_tag; PW._draw_overlay(); a_first = dict(C.hover_fade.get("a", {})); res["first_draw_after_5s_idle"] = dict(alpha_first_draw=round(list(a_first.values())[0], 3) if a_first else None, tag_redraws=area.n_tag - n0)
res["first_draw_after_5s_idle"]["next_draw_alpha"] = (clock.__setattr__("t", clock.t + 0.016), PW._draw_overlay(), round(list(C.hover_fade["a"].values())[0], 3))[2]
C.hover = None; frames(30)
# the first draw after hover END that follows a long idle (5 s): must not jump, must keep asking for redraws until gone
C.hover = jn; frames(30); clock.t += 5.0; C.hover = None; n0 = area.n_tag; PW._draw_overlay(); a1 = dict(C.hover_fade["a"]); res["hover_end_after_5s_idle"] = dict(alpha_first_draw=round(list(a1.values())[0], 3) if a1 else None, tag_redraws_first=area.n_tag - n0, then=frames(30, label="30 more draws"))
# dict growth: sweep the hover over every joint quickly (3 draws per joint), then settle
mx_ = 0
for i in range(3 * S.N * 2):
    C.hover = S.names[(i // 3) % S.N]; clock.t += 0.016; PW._draw_overlay(); mx_ = max(mx_, len(C.hover_fade.get("a", {})))
res["sweep_dict_size_max_seen"] = mx_; C.hover = None; frames(30); res["sweep_dict_size_after_settle"] = len(C.hover_fade.get("a", {})); res["n_joints"] = S.N
# a fade that is cut: hover on, 3 draws, off
C.hover = jn; frames(3); C.hover = None; res["cut_fade_then_settle"] = frames(30, label="cut: 3 draws in, then off")
# timers
res["timers_now"] = dict(watch=bpy.app.timers.is_registered(PW._watch), fade_tick=bpy.app.timers.is_registered(PW._fade_tick), section_fade_flag=C.fade_timer)
draw34h.uninstall(PW); PW.unregister()
res["after_unregister"] = dict(watch=bpy.app.timers.is_registered(PW._watch), fade_tick=bpy.app.timers.is_registered(PW._fade_tick), handles=len(PW._handle), hover_fade_entries=len(C.hover_fade.get("a", {})), hover_fade_keys=list(C.hover_fade.keys()), puppet_w5_prop=hasattr(bpy.types.WindowManager, "puppet_w5"), classes_left=[c.__name__ for c in PW._classes if hasattr(bpy.types, c.__name__)])
json.dump(res, open(os.path.join(OUT, "hover34_%s.json" % KIND), "w"), indent=1, default=str)
for k, v in res.items(): L(k, json.dumps(v, default=str)[:600])
