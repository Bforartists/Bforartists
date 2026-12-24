#!/bin/bash
# The live set of this round for both backends, one window after the other. usage: run_live_round.sh [opengl vulkan]
cd "$RIG_WORK/7382_asset_entry"
for b in ${@:-opengl vulkan}; do
  echo "## $b"
  bash lv.sh $b live_e1.py e1 mesh__biped_light.blend
  bash lv.sh $b live_e345.py e345 mesh__biped_light.blend
  bash lv.sh $b live_ea.py ea arms_test.blend
  for r in arm tail leg hindleg wing; do bash lv.sh $b live_w.py w_$r wz_$r.blend $r; done
  bash lv.sh $b live_w.py w_neck wz_neck.blend neck,redo
  bash lv.sh $b live_w.py w_insect wz_insect.blend insect
  bash lv.sh $b live_w.py w_propose wz_wing.blend wing,propose
  bash lv.sh $b live_wx.py wx wz_arm.blend
  bash lv.sh $b rv_modes.py rvmodes wz_arm.blend
  bash lv.sh $b rv_edit.py rvedit mesh__biped_light.blend
  bash lv.sh $b rv_sock.py rvsock torso_socket.blend
  bash lv.sh $b rv_shelf.py rvshelf wz_arm.blend "[86;532]"
  bash lv.sh $b rv_fps.py rvfps wz_leg.blend
  bash lv.sh $b rv_first.py rvfirst wz_leg.blend 1
  bash lv.sh $b live_adj.py adj mesh__biped_light.blend "[1038;706]"
  bash lv.sh $b live_hooks.py hooks wz_arm.blend
  bash lv.sh $b live_warn.py warn_two two_arms.blend two_arms
  bash lv.sh $b live_warn.py warn_drv wz_arm_driver.blend wz_arm_driver
  L='$RIG_WORK\7382_asset_entry\userlib_A'
  bash lv.sh $b live_ulib.py ulib mesh__biped_light.blend "$L\plain,lib_menu:33:139,lib_drop:110:215,my_lib:80:239"
  bash lv.sh $b live_ulib.py ulibmv mesh__biped_light.blend "$L\moved\deeper\assets,lib_menu:33:139,lib_drop:110:215,my_lib:80:239"
  bash lv.sh $b live_ab.py ab_on mesh__biped_light.blend "$L\plain,tile:311:245"
  BFA_NO_SWAP=1 bash lv.sh $b live_ab.py ab_off mesh__biped_light.blend "$L\plain,tile:311:245"
  for v in base swap onoff; do BFA_NO_SWAP=1 bash lv.sh $b rv_off.py rvoff_$v mesh__biped_light.blend $v; done
done
echo "live round done"
