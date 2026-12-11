# The reviewer's live scripts (copied into tests\review_copy, paths changed to results\review_rerun) run against the final add-on, one window after the other.
$S = Join-Path $PSScriptRoot "rwin.ps1"
$runs = @(
  @("opengl","r1_stand.py","r1","torso_socket.blend",""), @("vulkan","r1_stand.py","r1","torso_socket.blend",""),
  @("opengl","r5_stand_cases.py","r5","torso_socket.blend",""),
  @("opengl","r6_reregister.py","r6","torso_socket.blend",""),
  @("opengl","r7_bare.py","r7light","mesh__biped_light.blend","light"), @("vulkan","r7_bare.py","r7light","mesh__biped_light.blend","light"),
  @("opengl","r7_bare.py","r7heavy","mesh__biped_heavy.blend","heavy"),
  @("opengl","r7_bare.py","r7female","mesh__body_female_stylized.blend","female"),
  @("opengl","r7_bare.py","r7sculpt","Arm-Sculpt-CC0.blend","sculpt"),
  @("opengl","r9_wheel_f.py","r9","torso_socket.blend","")
)
foreach ($r in $runs) {
  $a = @{ Backend = $r[0]; Script = $r[1]; Tag = $r[2]; Blend = $r[3] }
  if ($r[4] -ne "") { $a["Extra"] = @($r[4]) }
  & $S @a
}
