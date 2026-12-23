# the window tests one after the other: trial code and patched code. Every window quits itself; run_win.ps1 stops only the PID it started.
param([string]$Backend="opengl",[string]$Cases="",[string]$Code="repro")
foreach($c in $Cases -split ","){ $env:BFA_RIG_BASE="$PSScriptRoot\$Code"; $t="$(if($Code -eq 'repro'){'trial'}else{'patched'})_$c"
  "$t $Backend"; & "$PSScriptRoot\run_win.ps1" -Backend $Backend -Script "hard\live_hard.py" -Log "live_${t}_$Backend" -Blend "$PSScriptRoot\hard\blend\$c.blend" -Extra "$Backend,$t" -Limit 180 }
