# Puppet Pose research prototype: starts ONE Bforartists window for you to try by hand.
#   .\launch_user_window.ps1 -Rig rigify                    the Rigify light biped (through its control rig)
#   V54, generic form (any prepared .blend):
#   .\launch_user_window.ps1 -Blend <file.blend> -Map <map.json | auto> [-Armature <object name>] [-Label <short text>] [-Notes <text>] [-FkStart]
#   .\launch_user_window.ps1 -Launch <launch.json>          the same, from a file with the keys: blend, map, armature, label, notes, fk_start (all but blend optional; map defaults to "auto")
#   V64 (item 2): -Native 1 = the C++ solver answers the inner solves; -Native shadow = Python answers, C++ runs beside it (differences in logs\native_*.log); -Native 0 (default) = unchanged start. -NativeDir / -NativeShim / -NativeBoot = folder of puppet_native.pyd / folder of native_shim.py / native_boot.py (defaults: the reviewed build)
# RK1 (graceful limits review, an earlier work folder): -Priority = the window with the prioritised limit solve ON (PUPPET_TUNING=1 and PUPPET_PRIORITY=1 for the window only; every other PUPPET_* tuning
#   variable of the console is hidden from the window, so the solver differs from the normal window ONLY by the level solve). Needs code\solver\solve_priority.py and the RK1 solve_puppet.py. Not with -Graceful or -Native 1.
# R55 (item 4): -DryRun only prints (no copy, no folder, no Bforartists); the environment of the caller's PowerShell session is restored after the window was started.
# What it does: copies the rig file to a fresh working copy in v6_7_window\session\ (the originals are never opened), starts a separate Bforartists
# instance with its own settings folder (--factory-startup), loads the add-on code with --python, and returns. No event simulation, no time limit,
# no watchdog; it never stops or touches any other Bforartists or Blender process. Close the window yourself when you are done.
# -Map auto: the automatic plain-rig map (from the bones alone, Z up, character facing -Y), as the plain biped uses. -FkStart: for a Rigify-like blend stored in IK, start in FK rest.
# The label and the notes text are shown in the title area of the overlay (bottom left of the 3D view).
# Test flag (off by default, for the builder's check only): -SelfTestSeconds N lets the window write a status file, take a screenshot and quit after N seconds.
param([ValidateSet("rigify","rigify_def","")][string]$Rig = "", [string]$Blend = "", [string]$Map = "", [string]$Armature = "", [string]$Label = "", [string]$Notes = "", [switch]$FkStart, [string]$Launch = "", [double]$SelfTestSeconds = 0, [switch]$DryRun, [switch]$Graceful, [switch]$Priority, [switch]$NoSoftLimits,   # V66 (item 5): soft limits are part of the normal start; -NoSoftLimits starts without; -Priority is kept as a no-op
      [switch]$ExactSolve,   # RV66 (finding B1): the fast level solve (PUPPET_L1_FAST=1, same poses within 0.001 mm, about 40 % less time) is the default with soft limits; -ExactSolve starts with the slower exact recursion

      [ValidateSet("0","1","shadow")][string]$Native = "0",                                                                   # V64 (item 2): C++ solver switch, taken from v6_2_window\launch_user_window_native.ps1 (RVS1 finding 9); 0 = unchanged start
      [string]$NativeDir = "",      # the C++ solver experiment is not part of this folder: give the folder of puppet_native.pyd if you have one
      [string]$NativeShim = "",
      [string]$NativeBoot = "")
$ErrorActionPreference = "Stop"
# V66 (item 5): soft limits (the level solve, PUPPET_TUNING=1 PUPPET_PRIORITY=1 for the window only) are on at every normal start. -NoSoftLimits = the window as before. -Priority is accepted and does nothing (it is the default now).
if ($Priority) { Write-Host "note: -Priority does nothing any more: the soft limits solver is on at every normal start (use -NoSoftLimits to start without)" }
$Priority = -not $NoSoftLimits
if ($Priority -and $Graceful) { throw "-Graceful is the older experiment for the same thing; soft limits are on by default now. Start with -NoSoftLimits -Graceful to try it" }
if ($Priority -and $Native -eq "1") { throw "-Native 1 is refused together with soft limits: they are a Python level solve that the native (C++) solver does not have, so it would answer only part of the solve. Start with -NoSoftLimits -Native 1, or use -Native shadow" }   # RK1; V66 (item 5)
if ($Priority -and -not (Test-Path -LiteralPath (Join-Path $PSScriptRoot "code\solver\solve_priority.py"))) { throw "soft limits: code\solver\solve_priority.py is missing in $PSScriptRoot (copy it and the RK1 solve_puppet.py from an earlier work folder)" }   # RK1
$Work = $PSScriptRoot   # R54 (review of v5.4, finding 8): derived from the script's own folder (the folder may have spaces or be copied elsewhere); it was a hard-coded path
$exe = if ($env:PUPPET_BFA_EXE) { $env:PUPPET_BFA_EXE } else { $cmd = Get-Command bforartists.exe -ErrorAction SilentlyContinue; if ($cmd) { $cmd.Source } else { "" } }   # BFA build: set $env:PUPPET_BFA_EXE to its bforartists.exe, or put the folder on PATH
if ($exe -eq "" -or -not (Test-Path $exe)) { throw "Bforartists not found: set `$env:PUPPET_BFA_EXE to the full path of bforartists.exe (or put its folder on PATH)" }
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$Sess = Join-Path $Work "session"   # R55 (item 4): the folder is made after the dry-run check below (a dry run must not write anything)
$LaunchJson = ""
if ($Rig -ne "" -and ($Blend -ne "" -or $Launch -ne "")) { throw "use either -Rig rigify or the generic form (-Blend / -Launch), not both" }
if ($Rig -eq "" -and $Blend -eq "" -and $Launch -eq "") { throw "give -Rig rigify, or -Blend <file.blend> -Map <map.json|auto>, or -Launch <launch.json>" }
if ($Rig -ne "") {
    $Kind = $Rig; $Tag = $Rig
    $RigDir = if ($env:PUPPET_RIGS) { $env:PUPPET_RIGS } else { Join-Path $PSScriptRoot "rigs" }   # folder with the rig files (see NOT_INCLUDED.md); -Rig rigify opens biped_light.blend from it
    $Src = Join-Path $RigDir "biped_light.blend"   # R54 (finding G): rigify = the map that reads the ORG bones, rigify_def = the v5.4 map (deform bones); same rig file
} else {
    $Kind = "custom"
    $cfg = @{ blend = $Blend; map = $Map; armature = $Armature; label = $Label; notes = $Notes; fk_start = [bool]$FkStart; default_pins = $false }
    if ($Launch -ne "") {
        if (-not (Test-Path -LiteralPath $Launch)) { throw "launch file not found: $Launch" }
        $LaunchFull = (Resolve-Path -LiteralPath $Launch).Path
        $j = Get-Content -LiteralPath $LaunchFull -Raw -Encoding UTF8 | ConvertFrom-Json
        foreach ($k in "blend","map","armature","label","notes") { if (($j.PSObject.Properties.Name -contains $k) -and ($null -ne $j.$k)) { $cfg[$k] = [string]$j.$k } }
        if ($j.PSObject.Properties.Name -contains "fk_start") { $cfg["fk_start"] = [bool]$j.fk_start }
        if ($j.PSObject.Properties.Name -contains "default_pins") { $cfg["default_pins"] = [bool]$j.default_pins }   # R54 (finding 8): true = start with the map's default pins (quadruped: the four paws)
        $base = Split-Path -Parent $LaunchFull                                          # relative paths in the file are relative to the file
        foreach ($k in "blend","map") { if ($cfg[$k] -ne "" -and $cfg[$k] -ne "auto" -and -not [System.IO.Path]::IsPathRooted($cfg[$k])) { $cfg[$k] = Join-Path $base $cfg[$k] } }
    }
    if ($cfg["map"] -eq "") { $cfg["map"] = "auto" }
    if ($cfg["blend"] -eq "" -or -not (Test-Path -LiteralPath $cfg["blend"])) { throw "blend file not found: $($cfg['blend'])" }
    if ($cfg["map"] -ne "auto") { if (-not (Test-Path -LiteralPath $cfg["map"])) { throw "map file not found: $($cfg['map'])" }; $cfg["map"] = (Resolve-Path -LiteralPath $cfg["map"]).Path }
    $Src = (Resolve-Path -LiteralPath $cfg["blend"]).Path
    $stem = [System.IO.Path]::GetFileNameWithoutExtension($Src) -replace '[^A-Za-z0-9_-]', '_'
    $Tag = "custom_" + $stem
    $LaunchJson = Join-Path $Sess ("launch_{0}_{1}.json" -f $stem, $stamp)
}
if (-not (Test-Path -LiteralPath $Src)) { throw "rig file not found: $Src" }
$Blendcopy = Join-Path $Sess ("{0}_{1}.blend" -f $Tag, $stamp)
$Tmp = Join-Path $Work "tmp"; $Logs = Join-Path $Work "logs"
$ResName = if ($Kind -eq "custom") { "generic" } else { $Rig }
$UserRes = Join-Path $Work ("userres_user_" + $ResName)                                     # own settings folder
$script = Join-Path $Work "code\launch_user.py"
$a = @("--factory-startup","--disable-autoexec","-p","80","60","1500","900",$Blendcopy)
if ($Native -ne "0") {                                                                                          # V64 (item 2): the shim is imported before the window's script registers the add-on
    if ($NativeDir -eq "" -or $NativeShim -eq "" -or $NativeBoot -eq "") { throw "-Native needs -NativeDir, -NativeShim and -NativeBoot: the C++ solver is not part of this folder" }
    if (-not (Test-Path -LiteralPath (Join-Path $NativeDir "puppet_native.pyd"))) { throw "puppet_native.pyd not found in $NativeDir" }
    if (-not (Test-Path -LiteralPath (Join-Path $NativeShim "native_shim.py"))) { throw "native_shim.py not found in $NativeShim" }
    $a += @("--python",$NativeBoot)
}
$a += @("--python",$script,"--",$Kind,$Tmp,$Logs)
if ($LaunchJson -ne "") { $a += $LaunchJson }
# R54 (finding 8): every argument that has a space or a quote is quoted (Start-Process joins an array with spaces and no quotes: a folder with spaces broke the paths)
if ($env:MARRY_TEST) { $a = @("--enable-event-simulate") + $a }   # v6.8 builder's check only
$argLine = ($a | ForEach-Object { if ($_ -match '[\s"]') { '"' + ($_ -replace '"','\"') + '"' } else { $_ } }) -join " "
if ($DryRun) { "DRY RUN would start: $exe $argLine"; "working copy: $Blendcopy"; "launch json: $LaunchJson"; "native: $Native ($NativeDir)"; "soft limits (level solve): $(if ($Priority) { 'ON: the window gets PUPPET_TUNING=1 PUPPET_PRIORITY=1' + $(if ($ExactSolve) { ' (exact solve: -ExactSolve)' } else { ' PUPPET_L1_FAST=1 (fast solve; -ExactSolve for the exact one)' }) + ', no other PUPPET_* tuning variable (-NoSoftLimits starts without)' } else { 'off (-NoSoftLimits): no PUPPET_PRIORITY, PUPPET_SOFT_LIMITS removed' })"; return }   # RV66 (finding B1): the fast/exact line   # RK1: -Priority line   # V64 (item 2): native line as in the v6.2 native launcher   # R55 (item 4): the dry run comes BEFORE anything is written (v5.5 copied the blend, wrote the launch json, made the settings folder and ran one Bforartists first)
New-Item -ItemType Directory -Force -Path $Sess, $Tmp, $Logs, $UserRes | Out-Null
Copy-Item -LiteralPath $Src -Destination $Blendcopy
if ($LaunchJson -ne "") { $cfg["blend"] = $Blendcopy; [System.IO.File]::WriteAllText($LaunchJson, ($cfg | ConvertTo-Json), (New-Object System.Text.UTF8Encoding($false))) }
# R55 (item 4): remember the caller's environment and restore it once the window was started (v5.5 left BLENDER_USER_RESOURCES, TEMP and TMP set in the console: a Bforartists started later from it used the puppet's settings folder)
$envNames = "BLENDER_USER_RESOURCES","TEMP","TMP","PYTHONDONTWRITEBYTECODE","PUPPET_W5_SELFTEST","PUPPET_CHEST_HOLD_W","PUPPET_TUNING","PUPPET_GRACEFUL","PUPPET_NATIVE","PUPPET_NATIVE_DIR","PUPPET_NATIVE_LOG","PUPPET_NATIVE_CODE","PUPPET_SHIM","PUPPET_NATIVE_BUDGET","PUPPET_RMB"  # V63 (item 2): PUPPET_TUNING/GRACEFUL only with -Graceful; V64 (item 2): the native switch variables; PUPPET_RMB restored too
$envNames += "PUPPET_PRIORITY"   # RK1: restored too
$envNames += "PUPPET_SOFT_LIMITS"   # V66 (item 5): restored too
$envNames += "PUPPET_L1_FAST"   # RV66 (finding B1): set for the window below, restored too
if ($Priority) { $extra = @(Get-ChildItem Env: | Where-Object { $_.Name -like "PUPPET_*" -and $envNames -notcontains $_.Name } | ForEach-Object { $_.Name }); if ($extra.Count -gt 0) { $envNames += $extra } }   # RK1: every PUPPET_* of the console is remembered and put back after the start
$envOld = @{}; foreach ($n in $envNames) { $envOld[$n] = [System.Environment]::GetEnvironmentVariable($n, "Process") }
try {
    $env:BLENDER_USER_RESOURCES = $UserRes
    $env:TEMP = $Tmp; $env:TMP = $Tmp; $env:PYTHONDONTWRITEBYTECODE = "1"
    if ($Priority) {   # RK1: with PUPPET_TUNING=1 the solver reads every PUPPET_* tuning variable; the window must differ from the normal one ONLY by the level solve, so all of them are hidden from it (also
                       # PUPPET_CHEST_HOLD_W=0.01 of the line below, which the normal window ignores because it has no PUPPET_TUNING; -Graceful does pass it on). Kept: the launcher's own and the window switches.
        $keep = "PUPPET_BFA_EXE","PUPPET_RMB","PUPPET_W5_SELFTEST","PUPPET_NATIVE","PUPPET_NATIVE_DIR","PUPPET_SHIM","PUPPET_NATIVE_CODE","PUPPET_NATIVE_LOG","PUPPET_NATIVE_BUDGET"   # RV66 (finding A2): PUPPET_SOFT_LIMITS no longer kept: the window sets it itself (slider default 0.5)
        Get-ChildItem Env: | Where-Object { $_.Name -like "PUPPET_*" -and $keep -notcontains $_.Name } | ForEach-Object { Remove-Item ("Env:\" + $_.Name) }
        $env:PUPPET_TUNING = "1"; $env:PUPPET_PRIORITY = "1"
        if (-not $ExactSolve) { $env:PUPPET_L1_FAST = "1" }   # RV66 (finding B1): fast level solve by default (needs PUPPET_TUNING=1, set just above)
    } elseif (-not $env:PUPPET_CHEST_HOLD_W) { $env:PUPPET_CHEST_HOLD_W = "0.01" }  # RV60: reviewer-recommended chest hold (less head throw)  # RK1: not with -Priority (see above)
    if (-not $Priority) { Remove-Item Env:\PUPPET_SOFT_LIMITS -ErrorAction SilentlyContinue }   # RV66 (finding A2): any PUPPET_SOFT_LIMITS in the console switches the level solve ON in solve_puppet.py (line 81), also with -NoSoftLimits: never handed to that window
    if ($Graceful) { $env:PUPPET_TUNING = "1"; $env:PUPPET_GRACEFUL = "1" }  # V63 (item 2): -Graceful starts the window with the experimental graceful limits ON (off by default: see FIX_REPORT_V6_3W.md); without it the solver is the v6.2 solver
    if ($Native -ne "0") {                                                                                      # V64 (item 2)
        $env:PUPPET_NATIVE = $Native; $env:PUPPET_NATIVE_DIR = $NativeDir; $env:PUPPET_SHIM = $NativeShim; $env:PUPPET_NATIVE_CODE = Join-Path $Work "code"
        $nativeLog = Join-Path $Logs ("native_{0}_{1}.log" -f $Tag, $stamp); $env:PUPPET_NATIVE_LOG = $nativeLog; $env:PUPPET_NATIVE_BUDGET = "none"
    } else { foreach ($n in "PUPPET_NATIVE","PUPPET_NATIVE_DIR","PUPPET_SHIM","PUPPET_NATIVE_CODE","PUPPET_NATIVE_LOG","PUPPET_NATIVE_BUDGET") { Remove-Item "Env:\$n" -ErrorAction SilentlyContinue } }   # V64 (item 2): -Native 0 is exactly the old start
    if ($SelfTestSeconds -gt 0) { $env:PUPPET_W5_SELFTEST = "$SelfTestSeconds" } else { Remove-Item Env:\PUPPET_W5_SELFTEST -ErrorAction SilentlyContinue }
    # first start with a fresh settings folder: write the settings once in the background so that the first-run "Quick Setup" splash does not cover the window
    $userpref = Join-Path $UserRes "config\userpref.blend"
    if (-not (Test-Path $userpref)) { & $exe -b --factory-startup --python-expr "import bpy; bpy.ops.wm.save_userpref()" | Out-Null }
    $out = Join-Path $Logs ("user_{0}_{1}.out.txt" -f $Tag, $stamp); $err = Join-Path $Logs ("user_{0}_{1}.err.txt" -f $Tag, $stamp)
    $p = Start-Process -FilePath $exe -ArgumentList $argLine -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
} finally {
    foreach ($n in $envNames) { [System.Environment]::SetEnvironmentVariable($n, $envOld[$n], "Process") }   # R55 (item 4): the started window keeps its own copy of the environment
}
$p.Id | Out-File (Join-Path $Sess ("last_user_pid_{0}.txt" -f $Tag))
"Puppet Pose research prototype: started PID $($p.Id), working copy $Blendcopy" + $(if ($Native -ne "0") { " (native solver: $Native, log $nativeLog)" } else { "" }) + $(if ($Priority) { " (soft limits: level solve ON)" } else { "" })   # RK1   # V64 (item 2)
if ($SelfTestSeconds -gt 0) {                                  # test flag only: wait for the window to quit by itself; stop only this PID if it hangs
    $ok = $p.WaitForExit([int](($SelfTestSeconds + 90) * 1000))
    if (-not $ok) { "self test: still running, stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force }
    "self test finished, exit code $($p.ExitCode)"
}
