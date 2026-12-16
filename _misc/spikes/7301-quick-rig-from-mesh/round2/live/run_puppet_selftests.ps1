# run_puppet_selftests.ps1 - round 2: Puppet Pose window self-tests (one window at a time) through launch_puppet.ps1 of the hand-over folder, on a COPY of the
# Puppet Pose launcher and code (puppet_copy\), so every file the window writes stays in this work folder. Each window quits itself;
# the Puppet launcher stops exactly its own PID if it hangs. Log: logs\puppet_selftests.log
param([string[]]$Rigs = @("teddy", "octopus"))
$ErrorActionPreference = "Stop"
$R = Split-Path -Parent $PSScriptRoot
$env:QR_PUPPET_LAUNCHER = Join-Path $R "puppet_copy\launch_user_window.ps1"
$lp = Join-Path $R "handover\launch_puppet.ps1"
$log = Join-Path $R "logs\puppet_selftests.log"
foreach ($r in $Rigs) {
  $t0 = Get-Date
  "=== run Rig=$r at $t0" | Out-File -Append $log
  & $lp -Rig $r -SelfTestSeconds 10 2>&1 | Out-File -Append $log
  "=== finished after $([int]((Get-Date) - $t0).TotalSeconds) s" | Out-File -Append $log
}
