import sys
D=sys.argv[1]
def edit(f, pairs):
    p=D+"/"+f; s=open(p,newline='').read(); nl='\r\n' if '\r\n' in s else '\n'
    for a,b in pairs:
        a,b=a.replace('\n',nl),b.replace('\n',nl)
        assert s.count(a)==1,(f,s.count(a),a)
        s=s.replace(a,b)
    open(p,'w',newline='').write(s)
edit("adjust.py",[
('''PICK_PX = 16          # a mouse this close (px) to a handle picks it
''','''PICK_PX = 16          # a mouse this close (px) to a handle picks it
TAP_PX = 3            # BFA #7394 - a press and release within this distance is a click, not a drag
'''),
('''    if (ADJ.get("rig") and rig is None) or gone:
''','''    if ADJ.get("flat_model") is not None:          # BFA #7394 - a flat limb names its pieces in the model, not in objs: a new file left the old character's areas on screen
        gone += [n for n in {p.obj for p in ADJ["flat_model"]["F"].pieces} if n not in bpy.data.objects]
    if (ADJ.get("rig") and rig is None) or gone:
'''),
('''        ADJ["hot"] = self.idx
        return {'RUNNING_MODAL'}
''','''        ADJ["hot"] = self.idx
        ADJ["drag"].update(mouse=(event.mouse_region_x, event.mouse_region_y), shift=event.shift, tap=True)          # BFA #7394
        return {'RUNNING_MODAL'}
'''),
('''        mouse = (event.mouse_region_x, event.mouse_region_y)
        free = event''','''        mouse = (event.mouse_region_x, event.mouse_region_y)
        if ADJ.get("flat_model") is not None and ADJ["drag"]["tap"]:          # BFA #7394 - flat: nothing moves until the mouse does (a click moved the joint to the mouse)
            if (Vector(mouse) - Vector(ADJ["drag"]["mouse"])).length <= TAP_PX * ui_scale():
                return {'RUNNING_MODAL'}
            ADJ["drag"]["tap"] = False
        free = event'''),
('''        ADJ["hot"] = None
        if context.area:
            context.area.tag_redraw()
''','''        if d is not None and d["tap"] and not cancel and ADJ.get("flat_model") is not None:
            # BFA #7394 - a click on a handle is a click on the piece under it (a hand can be covered by its two handles)
            from . import flat_ui
            flat_ui.click(context, *drop.RegionView(context.region, context.region_data).ray_at(d["mouse"]), shift=d["shift"])
        ADJ["hot"] = None
        if context.area:
            context.area.tag_redraw()
'''),
('''    hot = ADJ.get("hot")
    for i, (pi, n) in enumerate(ADJ["flat"]):
''','''    hot = ADJ.get("hot")
    asked = _asked()
    for i, (pi, n) in enumerate(ADJ["flat"]):
'''),
('''(col[0], col[1], col[2], 0.55))''','''(col[0], col[1], col[2], 0.0 if n in asked else 0.55))          # BFA #7394 - a joint still asked for is an empty ring'''),
('''def _draw_pixels():
''','''def _asked():
    """BFA #7394 - names of the joints of a flat limb the artist is still asked for: they must not look like a proposal"""
    if ADJ.get("flat_model") is None:
        return ()
    from . import flat_ui
    return [ADJ["flat_model"]["names"][k] for k in flat_ui.pending()]


def _side_labels(region, rv3d):
    """BFA #7394 - a flat limb that runs up and down: the names stand beside the handles, away from the bend arrow (above and below they ran into each other and the limb).
    -> 1 right, -1 left, None (a limb that runs across: above and below as before)"""
    if ADJ.get("flat_model") is None or len(ADJ["parts"]) != 1:
        return None
    part = ADJ["parts"][0]
    P = [view3d_utils.location_3d_to_region_2d(region, rv3d, part["pos"][n]) for n in part["joint_names"]]
    if None in P or abs(P[0].x - P[-1].x) > 1.5 * abs(P[0].y - P[-1].y):
        return None
    arrow = bend_arrow(part)
    tip = view3d_utils.location_3d_to_region_2d(region, rv3d, arrow[0][1]) if arrow else None
    return -1 if tip is not None and tip.x > P[1].x else 1


def _draw_pixels():
'''),
('''    for i, (pi, n) in enumerate(flat):
''','''    asked, side = _asked(), _side_labels(region, rv3d)          # BFA #7394
    for i, (pi, n) in enumerate(flat):
'''),
('''(" *" if n in part["moved"] else "")
        dy = (22 if i % 2 == 0 else -26) * ui          # the names of neighbouring handles alternate above and below so they do not run into each other
''','''(" *" if n in part["moved"] else "") + (" ?" if n in asked else "")
        dy = (22 if i % 2 == 0 else -26) * ui          # the names of neighbouring handles alternate above and below so they do not run into each other
        if side is not None:          # BFA #7394
            p.x += 14 * ui + (HANDLE_PX + 7) * ui if side > 0 else 14 * ui - (HANDLE_PX + 7) * ui - blf.dimensions(font, txt)[0]
            dy = -5 * ui
'''),
])
