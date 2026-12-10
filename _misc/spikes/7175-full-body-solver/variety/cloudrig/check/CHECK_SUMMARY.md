# Map check (kit v5.3 check_map.py) per map and file state

Each folder `chk_<map>_<state>/check_map.json` is the kit's own output. `stored` = the unchanged file (every limb and the spine IK), `FK` = `rig/cloudrig__biped_light_FK.blend` (all five switches 0).

Note: the kit's `switch_states` row named `stored` is NOT the file's stored state on this rig: the check sets every limb FK earlier in the run (`reset_pose('fk')`), so the `stored` row equals the `all_fk` row in every run here. The real stored state (all IK) is the `all_ik` row; the warning about overridden controls in the stored state is a separate scan done first.

## chk_LIKOR_FK

- PROBLEM: FK control HipsLower-Spine for joint hips: the deform joint head_end ends 37.4 mm from the puppet (wrong control, gain or axis)
- PROBLEM: hinge joint toe_L: the map axis is 2.3 deg from the axis its control FK-Toes.L turns it about (tolerance 2.0); put "axis": [0.9992, 0.0, -0.04012] in the map
- PROBLEM: FK fit reach: 6.3 mm at clav_L (expect < 1 mm)
- rest vs deform: 0.0009 mm; hinge axes angle: {'farm_L': 0.0, 'shin_L': 0.1, 'toe_L': 2.29, 'farm_R': 0.0, 'shin_R': 0.1, 'toe_R': 0.0}
- fit per switch state (worst joint, mm): stored 6.3, all_fk 6.3, all_ik 2.2, arm_L switch=fk 6.3, arm_L switch=ik 13.6, leg_L switch=fk 6.3, leg_L switch=ik 6.3, arm_R switch=fk 6.3, arm_R switch=ik 10.1, leg_R switch=fk 6.3, leg_R switch=ik 6.3, spine switch=fk 6.3, spine switch=ik 2.2
- overridden controls per state: {'all_ik': ['FK-Spine'], 'spine switch=ik': ['FK-Spine']}

## chk_LIKOR_stored

- PROBLEM: FK control HipsLower-Spine for joint hips: the deform joint head_end ends 37.4 mm from the puppet (wrong control, gain or axis)
- PROBLEM: hinge joint toe_L: the map axis is 2.3 deg from the axis its control FK-Toes.L turns it about (tolerance 2.0); put "axis": [0.9992, 0.0, -0.04012] in the map
- PROBLEM: FK fit reach: 6.3 mm at clav_L (expect < 1 mm)
- WARNING: control FK-Spine is overridden by a constraint in the rig's stored state (location replaced 1.00, rotation replaced 1.00): the tool will not write it there
- rest vs deform: 0.0009 mm; hinge axes angle: {'farm_L': 0.0, 'shin_L': 0.1, 'toe_L': 2.29, 'farm_R': 0.0, 'shin_R': 0.1, 'toe_R': 0.0}
- fit per switch state (worst joint, mm): stored 6.3, all_fk 6.3, all_ik 2.2, arm_L switch=fk 6.3, arm_L switch=ik 13.6, leg_L switch=fk 6.3, leg_L switch=ik 6.3, arm_R switch=fk 6.3, arm_R switch=ik 10.1, leg_R switch=fk 6.3, leg_R switch=ik 6.3, spine switch=fk 6.3, spine switch=ik 2.2
- overridden controls per state: {'all_ik': ['FK-Spine'], 'spine switch=ik': ['FK-Spine']}

## chk_LIKORc_FK

- PROBLEM: FK control HipsLower-Spine for joint hips: the deform joint head_end ends 37.4 mm from the puppet (wrong control, gain or axis)
- PROBLEM: FK fit reach: 6.3 mm at clav_L (expect < 1 mm)
- rest vs deform: 0.0009 mm; hinge axes angle: {'farm_L': 0.0, 'shin_L': 0.1, 'toe_L': 0.0, 'farm_R': 0.0, 'shin_R': 0.1, 'toe_R': 0.0}
- fit per switch state (worst joint, mm): stored 6.3, all_fk 6.3, all_ik 2.2, arm_L switch=fk 6.3, arm_L switch=ik 13.6, leg_L switch=fk 6.3, leg_L switch=ik 6.3, arm_R switch=fk 6.3, arm_R switch=ik 10.1, leg_R switch=fk 6.3, leg_R switch=ik 6.3, spine switch=fk 6.3, spine switch=ik 2.2
- overridden controls per state: {'all_ik': ['FK-Spine'], 'spine switch=ik': ['FK-Spine']}

## chk_LIKORc_stored

- PROBLEM: FK control HipsLower-Spine for joint hips: the deform joint head_end ends 37.4 mm from the puppet (wrong control, gain or axis)
- PROBLEM: FK fit reach: 6.3 mm at clav_L (expect < 1 mm)
- WARNING: control FK-Spine is overridden by a constraint in the rig's stored state (location replaced 1.00, rotation replaced 1.00): the tool will not write it there
- rest vs deform: 0.0009 mm; hinge axes angle: {'farm_L': 0.0, 'shin_L': 0.1, 'toe_L': 0.0, 'farm_R': 0.0, 'shin_R': 0.1, 'toe_R': 0.0}
- fit per switch state (worst joint, mm): stored 6.3, all_fk 6.3, all_ik 2.2, arm_L switch=fk 6.3, arm_L switch=ik 13.6, leg_L switch=fk 6.3, leg_L switch=ik 6.3, arm_R switch=fk 6.3, arm_R switch=ik 10.1, leg_R switch=fk 6.3, leg_R switch=ik 6.3, spine switch=fk 6.3, spine switch=ik 2.2
- overridden controls per state: {'all_ik': ['FK-Spine'], 'spine switch=ik': ['FK-Spine']}

## chk_LIKORfix_stored

- PROBLEM: FK control HipsLower-Spine for joint hips: the deform joint head_end ends 37.4 mm from the puppet (wrong control, gain or axis)
- PROBLEM: FK fit reach: 6.3 mm at clav_L (expect < 1 mm)
- WARNING: control FK-Spine is overridden by a constraint in the rig's stored state (location replaced 1.00, rotation replaced 1.00): the tool will not write it there
- rest vs deform: 0.0009 mm; hinge axes angle: {'farm_L': 0.0, 'shin_L': 0.1, 'toe_L': 0.0, 'farm_R': 0.0, 'shin_R': 0.1, 'toe_R': 0.0}
- fit per switch state (worst joint, mm): stored 6.3, all_fk 6.3, all_ik 2.2, arm_L switch=fk 6.3, arm_L switch=ik 13.6, leg_L switch=fk 6.3, leg_L switch=ik 6.3, arm_R switch=fk 6.3, arm_R switch=ik 10.1, leg_R switch=fk 6.3, leg_R switch=ik 6.3, spine switch=fk 6.3, spine switch=ik 2.2
- overridden controls per state: {'all_ik': ['FK-Spine'], 'spine switch=ik': ['FK-Spine']}

## chk_T_FK

- PROBLEM: FK control HipsLower-Spine for joint hips: the deform joint farm_L ends 27.0 mm from the puppet (wrong control, gain or axis)
- PROBLEM: FK control FK-Spine for joint spine1: the deform joint clav_L ends 27.0 mm from the puppet (wrong control, gain or axis)
- PROBLEM: FK control FK-Chest for joint spine2: the deform joint clav_R ends 18.9 mm from the puppet (wrong control, gain or axis)
- PROBLEM: FK fit reach: 6.3 mm at uarm_L (expect < 1 mm)
- PROBLEM: IK fit reach with stretch off: 13.6 mm at farm_L (check the target joint, the pole and Local Location)
- PROBLEM: switch state spine switch=ik: the fit is 118.2 mm off (head_end) with the limbs as found there
- rest vs deform: 0.0026 mm; hinge axes angle: {'farm_L': 0.0, 'shin_L': 0.07, 'toe_L': 0.0, 'farm_R': 0.0, 'shin_R': 0.1, 'toe_R': 0.18}
- fit per switch state (worst joint, mm): stored 6.3, all_fk 6.3, all_ik 13.6, arm_L switch=fk 6.3, arm_L switch=ik 13.6, leg_L switch=fk 6.3, leg_L switch=ik 6.3, arm_R switch=fk 6.3, arm_R switch=ik 10.0, leg_R switch=fk 6.3, leg_R switch=ik 6.3, spine switch=fk 6.3, spine switch=ik 118.2
- overridden controls per state: {'spine switch=ik': ['FK-Chest', 'FK-Spine']}

## chk_T_stored

- PROBLEM: FK control HipsLower-Spine for joint hips: the deform joint farm_L ends 27.0 mm from the puppet (wrong control, gain or axis)
- PROBLEM: FK control FK-Spine for joint spine1: the deform joint clav_L ends 27.0 mm from the puppet (wrong control, gain or axis)
- PROBLEM: FK control FK-Chest for joint spine2: the deform joint clav_R ends 18.9 mm from the puppet (wrong control, gain or axis)
- PROBLEM: FK fit reach: 6.3 mm at uarm_L (expect < 1 mm)
- PROBLEM: IK fit reach with stretch off: 13.6 mm at farm_L (check the target joint, the pole and Local Location)
- PROBLEM: switch state spine switch=ik: the fit is 118.2 mm off (head_end) with the limbs as found there
- WARNING: control FK-Chest is overridden by a constraint in the rig's stored state (location replaced 1.00, rotation replaced 1.00): the tool will not write it there
- WARNING: control FK-Spine is overridden by a constraint in the rig's stored state (location replaced 1.00, rotation replaced 1.00): the tool will not write it there
- rest vs deform: 0.0026 mm; hinge axes angle: {'farm_L': 0.0, 'shin_L': 0.07, 'toe_L': 0.0, 'farm_R': 0.0, 'shin_R': 0.1, 'toe_R': 0.18}
- fit per switch state (worst joint, mm): stored 6.3, all_fk 6.3, all_ik 13.6, arm_L switch=fk 6.3, arm_L switch=ik 13.6, leg_L switch=fk 6.3, leg_L switch=ik 6.3, arm_R switch=fk 6.3, arm_R switch=ik 10.0, leg_R switch=fk 6.3, leg_R switch=ik 6.3, spine switch=fk 6.3, spine switch=ik 118.2
- overridden controls per state: {'spine switch=ik': ['FK-Chest', 'FK-Spine']}
