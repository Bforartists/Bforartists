# RV66 reviewer: launcher dry runs (nothing is written, no Bforartists started). usage: dryruns.ps1 <kit root>
param([string]$Root)
$v = "$env:PUPPET_WORK/variety"
$cases = @(
 "-Rig plain", "-Rig rigify", "-Rig plain -NoSoftLimits", "-Rig plain -Priority", "-Rig plain -Native 1", "-Rig plain -NoSoftLimits -Native 1",
 "-Rig plain -Native shadow", "-Rig plain -Graceful", "-Rig plain -NoSoftLimits -Graceful", "-Rig plain -ExactSolve",
 "-Launch $Root\scenes\launch_biped_steps.json", "-Launch $Root\scenes\launch_tentacle_octopus.json", "-Launch $Root\scenes\launch_tentacle_wall.json")
foreach ($n in "tube","mixamo","quadruped","cloudrig","arp","rigcreator") { $cases += "-Launch $v\$n\launch.json" }
foreach ($c in $cases) {
  "--- $c"
  $env:PUPPET_SOFT_LIMITS = "0.9"   # a stale value in the console: must not reach the window
  $o = & powershell -NoProfile -ExecutionPolicy Bypass -Command "& '$Root\launch_user_window.ps1' $c -DryRun" 2>&1
  $o | ForEach-Object { $s = "$_"; if ($s -match 'soft|DRY|refused|note|Exception|error|not found|launch json') { "   " + $s.Substring(0, [Math]::Min(300, $s.Length)) } }
  Remove-Item Env:\PUPPET_SOFT_LIMITS
}
