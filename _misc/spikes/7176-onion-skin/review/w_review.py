"""Review, windowed: undo and save with a hidden scene, depsgraph handler feedback, and ghosts of a real character
drawn in a POST_VIEW handler. Quits by itself (failsafe 55 s).
Run: bforartists.exe --factory-startup --gpu-backend <b> --window-geometry 50 50 1280 800 --python w_review.py -- <b>"""
import sys, os, time, json, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, gpu
import numpy as np
from r_common import REAL, find_rig, deps_of, key_motion, world_verts, GHOST_OFFSETS, CUR, med
backend = sys.argv[sys.argv.index("--") + 1]
HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HERE, "img"); os.makedirs(IMG, exist_ok=True)
pc = time.perf_counter
out = dict(backend=backend, reported=gpu.platform.backend_type_get(), renderer=gpu.platform.renderer_get())
S = dict(step=0, dg_post=0, frame_post=[], on=False)
G = {}

def save():
    json.dump(out, open(os.path.join(HERE, "w_review_%s.json" % backend), "w"), indent=1, default=str)

def dgpost(scene, d=None): S["dg_post"] += 1
def fpost(scene, d=None): S["frame_post"].append(scene.name)
bpy.app.handlers.depsgraph_update_post.append(dgpost); bpy.app.handlers.frame_change_post.append(fpost)

def ctx():
    win = bpy.context.window_manager.windows[0]
    for a in win.screen.areas:
        if a.type == 'VIEW_3D':
            return win, a, [r for r in a.regions if r.type == 'WINDOW'][0]
    return win, None, None

def scenes(): return sorted(s.name for s in bpy.data.scenes)

def fill(link, targets):
    s2 = bpy.data.scenes.new("_ghost_tmp")
    for o in link: s2.collection.objects.link(o)
    pos = {}
    for off in GHOST_OFFSETS:
        s2.frame_set(CUR + off); d = s2.view_layers[0].depsgraph
        pos[off] = [world_verts(o.evaluated_get(d)) for o in targets]
    bpy.data.scenes.remove(s2)
    return pos

def step():
    try:
        win, area, region = ctx(); s = S["step"]; sc = bpy.context.scene
        ov = dict(window=win, area=area, region=region)
        if s == 0:
            with bpy.data.libraries.load(os.path.join(REAL, "rain.blend"), link=False) as (src, dst):
                dst.objects = list(src.objects)
            for o in bpy.data.objects:
                if not o.users_collection: sc.collection.objects.link(o)
            for n in ("Cube", "Light", "Camera"):
                if n in bpy.data.objects and n in sc.objects: bpy.data.objects.remove(bpy.data.objects[n])
            bpy.context.view_layer.update()
            rig = find_rig(); meshes, others = deps_of(rig)
            vl = bpy.context.view_layer
            targets = [o for o in meshes if o.name in vl.objects and o.visible_get()]
            out["diag"] = dict(meshes=len(meshes), in_vl=sum(o.name in vl.objects for o in meshes),
                               hide_viewport=sum(o.hide_viewport for o in meshes), hide_get=sum(o.hide_get() for o in meshes if o.name in vl.objects))
            if not targets:
                targets = [o for o in meshes if not o.hide_viewport and not o.hide_get()]
            rig.animation_data_create(); rig.animation_data.action = bpy.data.actions.new("review_test")
            key_motion(rig); sc.frame_set(CUR)
            for o in sc.objects: o.select_set(False)
            G.update(rig=rig.name, targets=[o.name for o in targets], link=[o.name for o in [rig] + meshes + others])
            with bpy.context.temp_override(**ov): bpy.ops.ed.undo_push(message="review base")
            out["targets"] = len(targets)
            S["step"] = 1; return 1.0
        if s == 1:
            # (A) fill with a temporary scene from a timer; then let the event loop run
            S["dg0"] = S["dg_post"]; S["fp0"] = len(S["frame_post"])
            a = pc(); G["pos"] = fill([bpy.data.objects[n] for n in G["link"]], [bpy.data.objects[n] for n in G["targets"]]); out["fill_ms"] = (pc() - a) * 1e3
            out["scenes_after_fill"] = scenes()
            S["step"] = 2; return 1.0
        if s == 2:
            out["depsgraph_update_post_calls_after_one_fill_idle_1s"] = S["dg_post"] - S["dg0"]
            out["frame_change_post_scenes_during_fill"] = sorted(set(S["frame_post"][S["fp0"]:]))
            with bpy.context.temp_override(**ov):
                bpy.ops.ed.undo_push(message="after fill")
                bpy.ops.ed.undo()
            out["A_after_undo"] = dict(scenes=scenes(), frame=bpy.context.scene.frame_current, objects=len(bpy.data.objects))
            with bpy.context.temp_override(**ov): bpy.ops.ed.redo()
            S["step"] = 3; return 0.5
        if s == 3:
            # (B) hidden scene kept alive across undo steps
            sc = bpy.context.scene
            rig = bpy.data.objects[G["rig"]]
            keep = bpy.data.scenes.new("_ghost_keep")
            for o in [rig] + [bpy.data.objects[t] for t in G["targets"]]: keep.collection.objects.link(o)
            keep.frame_set(10); G["keep"] = keep
            out["B_keep_users"] = keep.users
            with bpy.context.temp_override(**ov): bpy.ops.ed.undo_push(message="keep created")
            rig.location.x += 0.5
            with bpy.context.temp_override(**ov): bpy.ops.ed.undo_push(message="moved")
            with bpy.context.temp_override(**ov): bpy.ops.ed.undo()
            r = dict(scenes=scenes())
            try: r["python_ref_name"] = G["keep"].name
            except Exception as e: r["python_ref_error"] = "%s: %s" % (type(e).__name__, e)
            try:
                k2 = bpy.data.scenes.get("_ghost_keep")
                if k2: k2.frame_set(15); r["keep_frame_set_after_undo_ok"] = True
            except Exception as e: r["keep_frame_set_error"] = repr(e)
            out["B_undo_one_step"] = r
            with bpy.context.temp_override(**ov): bpy.ops.ed.undo()
            r = dict(scenes=scenes())
            try: r["python_ref_name"] = G["keep"].name
            except Exception as e: r["python_ref_error"] = "%s: %s" % (type(e).__name__, e)
            out["B_undo_past_creation"] = r
            with bpy.context.temp_override(**ov):
                bpy.ops.ed.redo(); bpy.ops.ed.redo()
            out["B_after_redo"] = dict(scenes=scenes(), rig_x=bpy.data.objects[G["rig"]].location.x)
            S["step"] = 4; return 0.5
        if s == 4:
            # (C) saving while a hidden scene exists
            if "_ghost_keep" not in bpy.data.scenes:
                k = bpy.data.scenes.new("_ghost_keep"); k.collection.objects.link(bpy.data.objects[G["rig"]])
            k = bpy.data.scenes["_ghost_keep"]
            out["C_keep_users_before_save"] = k.users
            p = os.path.join(HERE, "w_save_test_%s.blend" % backend)
            bpy.ops.wm.save_as_mainfile(filepath=p, copy=True)
            with bpy.data.libraries.load(p) as (src, dst): saved = list(src.scenes)
            out["C_scenes_in_saved_file"] = saved
            bpy.data.scenes.remove(k)
            out["C_scenes_after_remove"] = scenes()
            S["step"] = 5; return 0.5
        if s == 5:
            # (D) draw ghosts of the real character in POST_VIEW
            rig = bpy.data.objects[G["rig"]]; targets = [bpy.data.objects[t] for t in G["targets"]]
            link = [bpy.data.objects[n] for n in G["link"] if n in bpy.data.objects]
            bpy.context.scene.frame_set(CUR)
            a = pc(); pos = fill(link, targets); out["D_fill_ms"] = (pc() - a) * 1e3
            dg = bpy.context.evaluated_depsgraph_get()
            tris = []; offs = 0; cur = []
            for o in targets:
                e = o.evaluated_get(dg); m = e.to_mesh(); m.calc_loop_triangles()
                t = np.empty(len(m.loop_triangles) * 3, np.int32); m.loop_triangles.foreach_get("vertices", t)
                tris.append(t.reshape(-1, 3) + offs); offs += len(m.vertices); e.to_mesh_clear()
            tris = np.concatenate(tris)
            fmt = gpu.types.GPUVertFormat(); fmt.attr_add(id="pos", comp_type='F32', len=3, fetch_mode='FLOAT')
            G["batches"] = {}
            for off in GHOST_OFFSETS:
                p = np.concatenate(pos[off]).astype(np.float32)
                vb = gpu.types.GPUVertBuf(fmt, len=len(p)); vb.attr_fill(id="pos", data=p)
                G["batches"][off] = gpu.types.GPUBatch(type='TRIS', buf=vb, elem=gpu.types.GPUIndexBuf(type='TRIS', seq=tris))
            out["D_verts"] = offs; out["D_tris"] = len(tris)
            G["sh"] = gpu.shader.from_builtin('UNIFORM_COLOR')
            allp = np.concatenate([world_verts(o.evaluated_get(dg)) for o in targets])
            lo, hi = allp.min(0), allp.max(0); c = (lo + hi) / 2
            from mathutils import Euler, Vector
            sp = area.spaces.active; r3d = sp.region_3d
            r3d.view_perspective = 'PERSP'; r3d.view_location = Vector(c.tolist()); r3d.view_distance = float(np.linalg.norm(hi - lo)) * 1.3
            r3d.view_rotation = Euler((1.40, 0, 0.6), 'XYZ').to_quaternion()
            sp.overlay.show_overlays = True; sp.shading.type = 'SOLID'
            G["h"] = bpy.types.SpaceView3D.draw_handler_add(draw_cb, (), 'WINDOW', 'POST_VIEW')
            S["on"] = True; area.tag_redraw()
            S["step"] = 6; return 1.0
        if s == 6:
            with bpy.context.temp_override(**ov):
                bpy.ops.screen.screenshot_area(filepath=os.path.join(IMG, "w_rain_%s_ghosts.png" % backend))
                res = {"off": [], "on": []}
                for rep in range(3):
                    for on in (False, True):
                        S["on"] = on; bpy.ops.wm.redraw_timer(type='DRAW', iterations=5)
                        a = pc(); bpy.ops.wm.redraw_timer(type='DRAW', iterations=50); res["on" if on else "off"].append((pc() - a) * 1e3 / 50)
            out["D_redraw_ms"] = res
            S["on"] = False; area.tag_redraw(); S["step"] = 7; return 1.0
        if s == 7:
            with bpy.context.temp_override(**ov):
                bpy.ops.screen.screenshot_area(filepath=os.path.join(IMG, "w_rain_%s_noghosts.png" % backend))
            bpy.types.SpaceView3D.draw_handler_remove(G["h"], 'WINDOW')
            out["done"] = True; save()
            bpy.ops.wm.quit_blender(); return None
    except Exception as e:
        out["error"] = traceback.format_exc(); save(); bpy.ops.wm.quit_blender(); return None

def gcol(off):
    base = (0.15, 0.45, 1.0) if off < 0 else (1.0, 0.55, 0.1)
    return base + (0.60 * (1.0 - 0.7 * abs(off) / 15.0),)

def draw_cb():
    if not S["on"]: return
    sh = G["sh"]
    gpu.state.blend_set('ALPHA'); gpu.state.depth_test_set('LESS_EQUAL')
    for o in sorted(GHOST_OFFSETS, key=lambda o: -abs(o)):
        sh.bind(); sh.uniform_float("color", gcol(o))
        gpu.state.color_mask_set(False, False, False, False); gpu.state.depth_mask_set(True); G["batches"][o].draw(sh)
        gpu.state.color_mask_set(True, True, True, True); gpu.state.depth_mask_set(False); G["batches"][o].draw(sh)
    gpu.state.depth_mask_set(True); gpu.state.blend_set('NONE'); gpu.state.depth_test_set('NONE')

def failsafe():
    out["failsafe"] = True; save(); bpy.ops.wm.quit_blender()
bpy.app.timers.register(step, first_interval=2.0)
bpy.app.timers.register(failsafe, first_interval=55.0)
