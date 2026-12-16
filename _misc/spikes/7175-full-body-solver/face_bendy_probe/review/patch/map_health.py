"""REVIEW PATCH PROPOSAL (not applied to the kit): a start-up check of a map against the rig, so a map that cannot work says so at load instead of after a drag.
Uses only what the kit already has (Rig.S.parent, check_map.override_scan). Meant to be called once after PW.register / window_setup.prepare, and its text shown
with CORE.say(...) and in the sidebar. About 15 lines in the kit (a guess). Tested headless by review/scripts/r_health.py on 8 rig + map pairs."""


def map_health(R, max_roots=1, max_overridden_share=0.25):
    """returns (ok, text). R = puppet.Rig. Three plain checks:
    1. separate trees: the puppet skeleton has more than one root (the automatic map on a control rig: 98 on the generated Rigify human, 2 on the Stretch To arm)
    2. written controls that a constraint fully replaces (Copy Transforms, Stretch To, ...): the tool writes them and nothing moves
    3. nothing written at all"""
    import check_map
    S = R.S; roots = [S.names[i] for i in range(S.N) if S.parent[i] < 0]
    written = check_map.written_all(R); over = check_map.override_scan(R)
    msgs = []
    if len(roots) > max_roots:
        msgs.append("the map has %d separate skeletons (%s%s): a drag moves only the part it starts in" % (len(roots), ", ".join(roots[:3]), " ..." if len(roots) > 3 else ""))
    if written and len(over) / len(written) > max_overridden_share:
        msgs.append("%d of the %d bones the map writes are driven by constraints, so writing them moves nothing: this map writes the wrong bones (use a map for this rig's controls)" % (len(over), len(written)))
    if not written:
        msgs.append("the map writes no bone at all")
    return (not msgs), ("map check: " + "; ".join(msgs)) if msgs else "map check: ok"
