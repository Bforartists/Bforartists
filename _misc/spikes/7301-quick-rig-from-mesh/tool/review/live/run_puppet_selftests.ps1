# run_puppet_selftests.ps1 - review: Puppet Pose window self-tests (one window at a time) through the PATCHED launch_puppet.ps1, on a COPY of the
# Puppet Pose launcher and code (review\puppet_copy), so every file the window writes stays in the review folder. Each window quits itself;
# the Puppet launcher stops exactly its own PID if it hangs. Log: logs\puppet_selftests.log
$ErrorActionPreference = "Stop"
$R = Split-Path -Parent $PSScriptRoot
$env:QR_PUPPET_LAUNCHER = Join-Path $R "puppet_copy\launch_user_window.ps1"
$lp = Join-Path $R "code_patched\launch_puppet.ps1"
$log = Join-Path $R "logs\puppet_selftests.log"
$builderRigs = Join-Path (Split-Path -Parent $R) "blend\rigged"
$runs = @(
  @{ Blend = (Join-Path $builderRigs "teddy_biped_rig.blend"); Armature = "teddy_biped Rig" },
  @{ Blend = (Join-Path $builderRigs "tentacle_rig.blend"); Armature = "tentacle Rig" },
  @{ Rig = "teddy" },
  @{ Rig = "tentacle" }
)
foreach ($r in $runs) {
  $t0 = Get-Date
  "=== run $(($r.GetEnumerator() | ForEach-Object { $_.Key + '=' + $_.Value }) -join ' ') at $t0" | Out-File -Append $log
  & $lp @r -SelfTestSeconds 10 2>&1 | Out-File -Append $log
  "=== finished after $([int]((Get-Date) - $t0).TotalSeconds) s" | Out-File -Append $log
}
