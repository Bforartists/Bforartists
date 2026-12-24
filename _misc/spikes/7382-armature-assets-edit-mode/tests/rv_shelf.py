"""Review live 7: the Rig tab of the tool shelf in Object, Edit and Asset Edit Mode; the wizard finished and saved from there with the tool settings bar hidden (review patch)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try: import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L, live_e as E, bpy
from bfa_rigging import wizard as Z, partedit as P, contract as C
def tab():
    r = L.region(L.area3d()[1], 'TOOLS')
    try: r.active_panel_category = "Rig"
    except Exception as e: L.log("tab", repr(e))
    r.tag_redraw(); return r.active_panel_category
def labels():
    """the operators the tool shelf's Rig panel draws are read from the picture; here only the region's place"""
    r = L.region(L.area3d()[1], 'TOOLS'); return (r.x, r.y, r.width, r.height)
def test():
    yield L.sleep(3); yield from E.escape_splash(); yield from E.escape_splash(); yield L.sleep(.5)
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE'); L.set_selected([rig]); yield from L.frame_on([rig], 'FRONT', height_px=200)
    L.log("tab", tab(), labels()); yield L.sleep(.8); L.screenshot("1_object")
    with L.override(): bpy.ops.object.mode_set(mode='EDIT')
    tab(); yield L.sleep(.8); L.screenshot("2_edit")
    with L.override(): bpy.ops.object.mode_set(mode='OBJECT')
    L.area3d()[1].spaces.active.show_region_tool_header = False
    with L.override(): bpy.ops.bfa_rig.asset_edit_mode()
    tab(); yield L.sleep(.8); L.screenshot("3_wizard_what")
    Z.set_template("arm"); Z.go(1); yield L.sleep(.5); L.screenshot("4_wizard_bend")
    while Z.step() != "name": Z.go(1)
    yield L.sleep(.6); L.screenshot("5_wizard_name")
    import json; pos = json.loads(L.ARGS[2].replace(";", ",")) if len(L.ARGS) > 2 else None
    if pos:
        yield from E.click(pos, settle=1.2); L.check("Save in the Rig tab, by mouse", rig.asset_data is not None and C.has(rig), wizard=Z.active()); L.screenshot("6_saved")
L.run(test, limit=90)
