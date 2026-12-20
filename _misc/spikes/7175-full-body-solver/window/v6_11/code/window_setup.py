"""W5 NEW FILE. Gets a Bforartists window ready for the Puppet Pose tool: armature active in Pose Mode, tool selected, Puppet sidebar tab open, view framed on the character,
solid shading. Used by launch_user.py (the animator's window) and by win_test.py (the automated window runs). Must run from an app timer (needs a window)."""
import os, sys, json, math
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path: sys.path.insert(0, HERE)
import numpy as np
import bpy
from mathutils import Vector, Euler


def win_area():  # W5
    win = bpy.context.window_manager.windows[0]
    for a in win.screen.areas:
        if a.type == 'VIEW_3D':
            r = [r for r in a.regions if r.type == 'WINDOW'][0]
            return win, a, r, a.spaces.active
    raise RuntimeError("no 3D view")


def override():  # W5
    win, a, r, sp = win_area(); return bpy.context.temp_override(window=win, area=a, region=r)


def frame_view(R, yaw_deg=28.0, pitch_deg=6.0):  # W5
    """camera in front of the character (the map's forward direction), a little to the side, framed on the mesh"""
    win, area, region, space = win_area(); rv3d = space.region_3d
    pts = []
    for n in R.map["meshes"]:
        ob = bpy.data.objects[n]; Mo = np.array(ob.matrix_world)
        for c in ob.bound_box: pts.append(Mo[:3, :3] @ np.array(c) + Mo[:3, 3])
    pts = np.array(pts); lo, hi = pts.min(0), pts.max(0); center = (lo + hi) / 2; height = float((hi - lo) @ np.abs(R.up))
    fwd = np.array(R.fwd, float); up = np.array(R.up, float); lat = np.cross(up, fwd)
    y = math.radians(yaw_deg); p = math.radians(pitch_deg)
    d = fwd * math.cos(y) + lat * math.sin(y); d = d * math.cos(p) + up * math.sin(p); d = d / np.linalg.norm(d)
    rv3d.view_perspective = 'PERSP'; rv3d.view_location = Vector(center); rv3d.view_rotation = Vector(d).to_track_quat('Z', 'Y')
    # distance so that the character is about 65 % of the visible height (room for the header above and the legend below) of the region (sensor 36 mm fits the longer side)
    sensor = 72.0; lens = space.lens           # the 3D view's sensor is 72 mm wide (measured: 36 gave a character half the expected size)
    vis = (sensor / lens) * (region.height / max(region.width, 1)) if region.width >= region.height else (sensor / lens)
    rv3d.view_distance = float(height * 1.7 / max(vis, 1e-3))     # M51: a little smaller (1.5 before) and shifted up, so that the feet stay above the three text lines and the legend at the bottom
    rv3d.view_location = Vector(center - up * 0.13 * height)


def prepare(kind, tmp_dir, mode="keep", solver="PUPPET", first_fk=True, bones_visible=True, map_path=None, armature=None, label="", notes="", default_pins=False):  # W5, V54 (bones_visible now True: the tool hides the bones itself while it is active and gives them back; kind "custom" with map_path / armature / label / notes for the generic launcher)
    import puppet_window as PW
    mute_msg = ""   # V611 (R-S2)
    win, area, region, space = win_area()
    if os.environ.get("V611A_MOVE_OBJ") == "1":   # V611 (R-S6, R-S9 test): the character is moved to (1.5, -2, 0) and turned 70 degrees about Z before anything is read from it (every top-level object, so the skin follows)
        from mathutils import Matrix
        T_ = Matrix.Translation((1.5, -2.0, 0.0)) @ Matrix.Rotation(math.radians(70.0), 4, 'Z')
        for ob_ in bpy.data.objects:
            if ob_.parent is None: ob_.matrix_world = T_ @ ob_.matrix_world
        bpy.context.view_layer.update(); print("V611A_MOVE_OBJ: all top-level objects moved to (1.5, -2, 0) and turned 70 degrees")
    if kind == "plain":
        import automap  # V58 (item 2): the kit v6 automatic map (was plain5.auto_map)
        arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
        m = automap.auto_map(arm, meshes); mp = os.path.join(tmp_dir, "plain_map.json"); json.dump(m, open(mp, "w"), indent=1)
    elif kind == "custom":  # V54: any prepared blend with a map file (or "auto": the automatic plain-rig map, from the bones alone)
        if map_path in (None, "", "auto"):
            import automap  # V58 (item 2): the kit v6 automatic map (was plain5.auto_map)
            arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
            arm = bpy.data.objects[armature] if armature else arms[0]
            meshes = [o.name for o in bpy.data.objects if o.type == 'MESH' and any(md.type == 'ARMATURE' and md.object == arm for md in o.modifiers)] or [o.name for o in bpy.data.objects if o.type == 'MESH']
            import v611a_plain; n_mute_, mute_msg = v611a_plain.mute_deform_constraints(arm); print("V611 (A1, R-S2): muted %d control-rig duplicate constraints on deform bones" % n_mute_); bpy.context.view_layer.update()  # V611 (A1)  # V611 (R-S2): narrow rule, recorded on the armature, restored on save and exit; the message goes to the HUD below: a rig with a control layer (the Mixamo add-on rigs) is a plain skeleton for the automap: the replacing constraints would override every write
            m = automap.auto_map(arm, meshes); import v611a_hands as VH_; print("V611 (M7): %d finger joints made one-sided hinges" % VH_.hinge_plain_fingers(m, arm)); mp = os.path.join(tmp_dir, "auto_map.json"); json.dump(m, open(mp, "w"), indent=1)
        else:
            m = json.load(open(map_path)); mp = map_path
            import v611a_hands; nf_ = 0 if os.environ.get("V611_NO_FINGERS") else v611a_hands.add_fingers(m, bpy.data.objects[m["armature"]])   # V611 (A3): finger joints for a Rigify body (in memory; the json file is not edited, the changed map goes to the session folder)
            if nf_: mp = os.path.join(tmp_dir, "fingers_map.json"); json.dump(m, open(mp, "w"), indent=1); print("V611 (A3): %d finger joints added to the map" % nf_)
            if armature and m.get("armature") != armature:
                m["armature"] = armature; mp = os.path.join(tmp_dir, "custom_map.json"); json.dump(m, open(mp, "w"), indent=1)
            arm = bpy.data.objects[m["armature"]]
    else:
        # R54 (finding G): "rigify" uses the map that reads the ORG bones (pin offset 0.0 mm, far fewer unfollowed moves); "rigify_def" is the old map that reads the deform bones
        mp = os.path.join(HERE, "maps", "rigify__biped_light__readorg.json" if kind == "rigify" else "rigify__biped_light.json"); arm = bpy.data.objects[json.load(open(mp))["armature"]]
    # V54: the other armatures are no longer hidden here: the tool hides them while it is the active tool and gives them back (puppet_window.tool_sync)
    with override():
        for ob in bpy.context.view_layer.objects: ob.select_set(False)
        bpy.context.view_layer.objects.active = arm; arm.select_set(True)
        if arm.mode != 'POSE': bpy.ops.object.mode_set(mode='POSE')
    ts = bpy.context.scene.tool_settings; ts.use_keyframe_insert_auto = False
    info = PW.register(mp, tmp_dir, mode=mode, solver=solver)
    R = PW.CORE.R; PW.CORE.label = label or ""; PW.CORE.notes = notes or ""  # V54
    if mute_msg:   # V611 (R-S2): say once on screen what was muted
        try: PW.CORE.say(mute_msg)
        except Exception as e: print("V611 (R-S2): HUD message failed:", repr(e))
        info["constraints_muted"] = mute_msg
    if (kind in ("rigify", "rigify_def") and first_fk) or (kind == "custom" and first_fk == "fk"):  # V54: custom: only when the launch file says fk_start
        R.reset_pose("fk"); R.vl.update()            # the Rigify test file is stored in IK: start the working copy in FK rest, the state the kit was measured in
    PW.CORE.init_snap = PW.CORE.snap_all(); PW.CORE.dirty = True
    if default_pins: info["default_pins"] = PW.CORE.apply_default_pins()  # R54 (finding 8): a launch file with "default_pins": true gets the map's pins.default (quadruped: the four paws), as the kit does for its own sessions
    space.shading.type = 'SOLID'; space.overlay.show_bones = bones_visible  # V54: show_extras is left as it is (the demo switched it off and nothing gave it back)
    space.show_region_ui = True; space.show_region_toolbar = True
    try: space.show_region_asset_shelf = False
    except Exception: pass
    with override():
        try: bpy.ops.wm.tool_set_by_id(name="puppet.tool")
        except Exception as e: info["tool_set_error"] = repr(e)
    frame_view(R)
    with override(): bpy.ops.ed.undo_push(message="Puppet ready")
    area.tag_redraw()
    info.update(kind=kind, armature=arm.name, mode_now=arm.mode, map=mp, joints=int(R.S.N))
    return info


def select_category():  # W5
    """open the Puppet tab of the sidebar. The tab list exists only after the region was drawn once, so this runs a moment after prepare()"""
    win, area, region, space = WS_area()
    for r in area.regions:
        if r.type == 'UI':
            try: r.active_panel_category = "Tool"; return True   # V611 (G1): the Puppet panel lives in the Tool tab now
            except Exception as e: print("category:", repr(e)); return False
    return False


WS_area = win_area
