# Armature Asset tool in Armature Edit Mode (#7405)

Research record of the rigging kit's Armature Asset tool. Read in this order:

1. `tool_round/FINDINGS.md`: the asset mode becomes an ordinary tool of Armature Edit Mode; `tool_round/second_check/` is its independent check.
2. `FINDINGS.md`: the tool joined with the 3D drop fixes (binding by default, waiting work kept in the file, Remove, one look); `second_check/` is its independent check with the measured numbers.
3. `finish/FINISH.md`: the last step (stock mirror button, smaller interface script change, corrections to earlier numbers); `finish/second_check/` is its check.
4. `NATIVE_NEEDS.md`: what a script cannot do well and a built-in version would need (entries 39 to 46).
5. `intree/space_view3d.diff`: the change to the 3D View interface script against the round before.
6. `close/CLOSE.md`: the closing round and the state of the code in this branch: two tools (Build Rig from Assets, Make Armature Asset), Build stays in Edit Mode, Snap, test drop and back, asset states, both tools on the tool shelf; `close/SPLIT.md` is the record of the split into two tools, `close/check/` and `close/earlier_checks/` are the independent checks, `close/TRY_ME.md` the hands-on list, `close/icons/` the drawn icons. Where this and an earlier record differ, this one is current.

`tests/` and `sweeptests/` hold the test scripts; the test characters are not part of the record. `TRY_ME.md` lists the hands-on subjects with what to expect. `pictures/` shows the script-made test body only.
