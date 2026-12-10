# REVIEW dry check: the launch-file part of v5_4_window\launch_user_window.ps1 (lines that read -Launch <file>), copied; no copy of the blend, no Start-Process, no window.
param([string]$Launch)
$ErrorActionPreference = "Stop"
$cfg = @{ blend = ""; map = ""; armature = ""; label = ""; notes = ""; fk_start = $false }
try {
    if (-not (Test-Path -LiteralPath $Launch)) { throw "launch file not found: $Launch" }
    $LaunchFull = (Resolve-Path -LiteralPath $Launch).Path
    $j = Get-Content -LiteralPath $LaunchFull -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($k in "blend","map","armature","label","notes") { if (($j.PSObject.Properties.Name -contains $k) -and ($null -ne $j.$k)) { $cfg[$k] = [string]$j.$k } }
    if ($j.PSObject.Properties.Name -contains "fk_start") { $cfg["fk_start"] = [bool]$j.fk_start }
    $base = Split-Path -Parent $LaunchFull
    foreach ($k in "blend","map") { if ($cfg[$k] -ne "" -and $cfg[$k] -ne "auto" -and -not [System.IO.Path]::IsPathRooted($cfg[$k])) { $cfg[$k] = Join-Path $base $cfg[$k] } }
    if ($cfg["map"] -eq "") { $cfg["map"] = "auto" }
    if ($cfg["blend"] -eq "" -or -not (Test-Path -LiteralPath $cfg["blend"])) { throw "blend file not found: $($cfg['blend'])" }
    if ($cfg["map"] -ne "auto") { if (-not (Test-Path -LiteralPath $cfg["map"])) { throw "map file not found: $($cfg['map'])" } }
    "OK  type=" + $j.GetType().Name + "  blend=" + $cfg["blend"] + "  map=" + $cfg["map"] + "  armature=" + $cfg["armature"] + "  label=" + $cfg["label"] + "  notes chars=" + $cfg["notes"].Length
} catch { "FAIL  " + $_.Exception.Message + "  (type of parsed json: " + $(if ($j) { $j.GetType().Name } else { "-" }) + ")" }
