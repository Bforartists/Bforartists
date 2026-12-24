# Runs the whole live set of round 4 for ONE backend, one window after the other (each its own process, self-quitting, watchdog on its PID in run_live.ps1).
# Usage: run_live_set.ps1 -Backend opengl|vulkan [-Only n1,n2]
param([ValidateSet("opengl","vulkan")][string]$Backend = "opengl", [string]$Only = "")
$W = $PSScriptRoot
$runs = @(
  @("live_l1.py","l1","torso_socket.blend",""),
  @("live_l2.py","l2","torso_socket.blend",""),
  @("live_l3.py","l3_light_front","mesh__biped_light.blend","light,front"),
  @("live_l3.py","l3_light_q34","mesh__biped_light.blend","light,q34"),
  @("live_l3.py","l3_apose","mesh__body_female_stylized.blend","apose,front"),
  @("live_l3.py","l3_light_hand","mesh__biped_light.blend","light,front,hand"),
  @("live_l3.py","l3_apose_hand","mesh__body_female_stylized.blend","apose,front,hand"),
  @("live_l3.py","l3_sculpt","Arm-Sculpt-CC0.blend","sculpt,front"),
  @("live_l3.py","l3_sculpt198k","Arm-Sculpt-CC0.blend","sculpt198k,front"),
  @("live_l4.py","l4","mesh__biped_light.blend",""),
  @("live_l5.py","l5","torso_socket.blend",""),
  @("live_rereg.py","rereg","mesh__biped_light.blend","keep"),
  @("live_l7.py","l7","mesh__body_female_stylized.blend",""),
  @("live_n1.py","n1","two_meshes.blend",""),
  @("live_n2.py","n2","two_meshes.blend",""),
  @("live_n3.py","n3","Arm-Sculpt-CC0.blend",""),
  @("live_n4.py","n4","Arm-Sculpt-CC0.blend",""),
  @("live_n5.py","n5","mesh__biped_light.blend",""),
  @("live_n6.py","n6","mesh__biped_light.blend","light"),
  @("live_n6.py","n7","mesh__body_female_stylized.blend","apose"),
  @("live_stale.py","stale_v4","Arm-Sculpt-CC0.blend",""),
  @("live_first4.py","first4","mesh__biped_light.blend","PRE")
)
$sel = @($Only -split "," | Where-Object { $_ -ne "" })
foreach ($r in $runs) {
  if ($sel.Count -gt 0 -and ($sel -notcontains $r[1])) { continue }
  $res = Join-Path $W ("results\live\" + $r[1] + "_" + $Backend + ".json")
  if (Test-Path $res) { Remove-Item $res }
  $a = @{ Backend = $Backend; Script = $r[0]; Tag = $r[1]; Blend = (Join-Path $W ("blend\" + $r[2])) }
  if ($r[3] -eq "PRE") {
    $ur = Join-Path $W ("userres_live\" + $Backend + "_prewritten"); Remove-Item -Recurse -Force $ur -ErrorAction SilentlyContinue; New-Item -ItemType Directory -Force -Path $ur | Out-Null
    $env:BLENDER_USER_RESOURCES = $ur; $env:TEMP = (Join-Path $W "tmp"); $env:TMP = $env:TEMP
    & "$env:BFORARTISTS" -b --factory-startup --python-expr "import bpy; bpy.ops.wm.save_userpref()" | Out-Null
    $a["UserResName"] = $Backend + "_prewritten"
  } elseif ($r[3] -ne "") { $a["Extra"] = @($r[3]) }
  & (Join-Path $W "run_live.ps1") @a | Out-Null
  $ok = "missing"
  if (Test-Path $res) { $j = Get-Content $res -Raw | ConvertFrom-Json; $ok = $j.all_ok }
  "{0,-16} {1,-7} all_ok={2}" -f $r[1], $Backend, $ok
}
