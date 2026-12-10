# Puppet Pose research prototype: starts ONE Bforartists window for you to try by hand.
#   .\launch_user_window.ps1 -Rig plain      the plain biped
#   .\launch_user_window.ps1 -Rig rigify     the Rigify light biped (through its control rig)
# What it does: copies the rig file to a fresh working copy in v5_2_window\session\ (the originals are never opened), starts a separate Bforartists
# instance with its own settings folder (--factory-startup), loads the add-on code with --python, and returns. No event simulation, no time limit,
# no watchdog; it never stops or touches any other Bforartists or Blender process. Close the window yourself when you are done.
# Test flag (off by default, for the builder's check only): -SelfTestSeconds N lets the window write a status file, take a screenshot and quit after N seconds.
param([Parameter(Mandatory=$true)][ValidateSet("plain","rigify")][string]$Rig, [double]$SelfTestSeconds = 0)
$ErrorActionPreference = "Stop"
$Work = "$env:PUPPET_WORK/window/v5_2"
$exe = "$env:BFORARTISTS\bin\bforartists.exe"
if (-not (Test-Path $exe)) { throw "Bforartists not found: $exe" }
if ($Rig -eq "plain") { $Src = "$env:PUPPET_WORK/plain-chains/blends\A.blend" } else { $Src = "$env:PUPPET_RIGS\rigify__biped_light.blend" }
if (-not (Test-Path $Src)) { throw "rig file not found: $Src" }
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$Sess = Join-Path $Work "session"; New-Item -ItemType Directory -Force -Path $Sess | Out-Null
$Blend = Join-Path $Sess ("{0}_{1}.blend" -f $Rig, $stamp)
Copy-Item -LiteralPath $Src -Destination $Blend
$Tmp = Join-Path $Work "tmp"; $Logs = Join-Path $Work "logs"; New-Item -ItemType Directory -Force -Path $Tmp, $Logs | Out-Null
$env:BLENDER_USER_RESOURCES = Join-Path $Work ("userres_user_" + $Rig)
New-Item -ItemType Directory -Force -Path $env:BLENDER_USER_RESOURCES | Out-Null
$env:TEMP = $Tmp; $env:TMP = $Tmp; $env:PYTHONDONTWRITEBYTECODE = "1"
if ($SelfTestSeconds -gt 0) { $env:PUPPET_W5_SELFTEST = "$SelfTestSeconds" } else { Remove-Item Env:\PUPPET_W5_SELFTEST -ErrorAction SilentlyContinue }
# first start with a fresh settings folder: write the settings once in the background so that the first-run "Quick Setup" splash does not cover the window
$cfg = Join-Path $env:BLENDER_USER_RESOURCES "config\userpref.blend"
if (-not (Test-Path $cfg)) { & $exe -b --factory-startup --python-expr "import bpy; bpy.ops.wm.save_userpref()" | Out-Null }
$script = Join-Path $Work "code\launch_user.py"
$a = @("--factory-startup","-p","80","60","1500","900",$Blend,"--python",$script,"--",$Rig,$Tmp,$Logs)
$out = Join-Path $Logs ("user_{0}_{1}.out.txt" -f $Rig, $stamp); $err = Join-Path $Logs ("user_{0}_{1}.err.txt" -f $Rig, $stamp)
$p = Start-Process -FilePath $exe -ArgumentList $a -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
$p.Id | Out-File (Join-Path $Sess ("last_user_pid_{0}.txt" -f $Rig))
"Puppet Pose research prototype: started PID $($p.Id), working copy $Blend"
if ($SelfTestSeconds -gt 0) {                                  # test flag only: wait for the window to quit by itself; stop only this PID if it hangs
    $ok = $p.WaitForExit([int](($SelfTestSeconds + 90) * 1000))
    if (-not $ok) { "self test: still running, stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force }
    "self test finished, exit code $($p.ExitCode)"
}
