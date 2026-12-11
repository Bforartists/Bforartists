# Runs the whole live set for ONE backend, one window after the other (each its own process, self-quitting, watchdog on its PID in run_live.ps1).
# Usage: run_live_set.ps1 -Backend opengl|vulkan
param([ValidateSet("opengl","vulkan")][string]$Backend = "opengl")
$W = $PSScriptRoot
$B = Join-Path $W "blend"
$runs = @(
  @("live_l1.py","l1","torso_socket.blend",""),
  @("live_l2.py","l2","torso_socket.blend",""),
  @("live_l3.py","l3_light_front","mesh__biped_light.blend","light,front"),
  @("live_l3.py","l3_light_q34","mesh__biped_light.blend","light,q34"),
  @("live_l3.py","l3_apose","mesh__body_female_stylized.blend","apose,front"),
  @("live_l3.py","l3_light_hand","mesh__biped_light.blend","light,front,hand"),
  @("live_l3.py","l3_apose_hand","mesh__body_female_stylized.blend","apose,front,hand"),
  @("live_l3.py","l3_sculpt","Arm-Sculpt-CC0.blend","sculpt,front"),
  @("live_l4.py","l4","mesh__biped_light.blend",""),
  @("live_l5.py","l5","torso_socket.blend",""),
  @("live_rereg.py","rereg","mesh__biped_light.blend","keep"),
  @("live_l7.py","l7","mesh__body_female_stylized.blend","")
)
foreach ($r in $runs) {
  $args = @{ Backend = $Backend; Script = $r[0]; Tag = $r[1]; Blend = (Join-Path $B $r[2]) }
  if ($r[3] -ne "") { $args["Extra"] = @($r[3]) }
  & (Join-Path $W "run_live.ps1") @args
}
