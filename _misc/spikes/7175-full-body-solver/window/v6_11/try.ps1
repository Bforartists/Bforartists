# Puppet Pose v6.11: one launcher for the test rigs.   .\try.ps1 -Rig <name>   (-List shows the names)
param([string]$Rig = "body_male", [switch]$List, [switch]$DryRun, [double]$SelfTestSeconds = 0)
$M = Join-Path $PSScriptRoot "maps"; $R = if ($env:PUPPET_RIGS) { $env:PUPPET_RIGS } else { Join-Path $PSScriptRoot "rigs" }   # maps\ is in this folder; the rig files <rig>.blend are in $env:PUPPET_RIGS (default: rigs\ next to this script), see NOT_INCLUDED.md
$rigs = [ordered]@{
  body_male        = @("$R\body_male.blend",   "$M\map_body_male.json",            "Rigify body with face and fingers (stylized man)")
  body_female      = @("$R\body_female.blend", "$M\map_body_female.json", "Rigify body with face and fingers (stylized woman)")
  body_male_real   = @("$R\body_male_real.blend",  "$M\map_body_male_real.json",  "Rigify body with face and fingers (realistic man, heavier mesh)")
  body_female_real = @("$R\body_female_real.blend","$M\map_body_female_real.json","Rigify body with face and fingers (realistic woman, heavier mesh)")
  biped_light      = @("$R\biped_light.blend",          "$M\map_biped_light.json",          "Rigify light biped, simple hands (the rig the body tool grew up on)")
  biped_heavy      = @("$R\biped_heavy.blend",          "$M\map_biped_heavy.json",          "Rigify heavy biped")
  mixamo_light     = @("$R\mixamo_light.blend",          "auto",                             "Plain game skeleton, FK only, no controls: hands the puppet way")
  mixamo_male      = @("$R\mixamo_male.blend",   "auto",                             "Plain game skeleton on the stylized man, with finger bones")
  tube_arm         = @("launch", "$M\launch_tube_arm.json", "Bendy tube arm: two bendy bones and a hand, for Bend mode")
}
if ($List) { $rigs.GetEnumerator() | ForEach-Object { "{0,-18} {1}" -f $_.Key, $_.Value[2] }; return }
if (-not $rigs.Contains($Rig)) { throw "unknown rig '$Rig'. Names: $($rigs.Keys -join ', ')" }
$r = $rigs[$Rig]
if ($env:ANIM_BLEND) { $r = @($env:ANIM_BLEND, $r[1], $r[2]) }   # V611 (AN): the animation pass can start from a file it saved before (the rig, its map and its names stay the same)
if ($r[0] -eq "launch") { & "$PSScriptRoot\launch_user_window.ps1" -Launch $r[1] -DryRun:$DryRun -SelfTestSeconds $SelfTestSeconds }
else { & "$PSScriptRoot\launch_user_window.ps1" -Blend $r[0] -Map $r[1] -FkStart:(($r[1] -ne "auto") -and -not $env:ANIM_BLEND) -Label $Rig -DryRun:$DryRun -SelfTestSeconds $SelfTestSeconds }
