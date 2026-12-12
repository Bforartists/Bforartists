# Runs ONE live test window (own process, private settings, self-quitting, watchdog on exactly that PID in run_live.ps1) and prints its log.
# Usage: run_one.ps1 -Backend opengl|vulkan -Script live_n1.py -Tag n1 -Blend two_meshes.blend [-Extra a,b] [-Base]   (-Base: the add-on of round 3 from baseline_v3)
param([string]$Backend = "opengl", [string]$Script, [string]$Tag, [string]$Blend = "", [string]$Extra = "", [switch]$Base, [switch]$PreWrite, [int]$WinW = 1300, [int]$WinH = 800)
$W = $PSScriptRoot
$a = @{ Backend = $Backend; Script = $Script; Tag = $Tag; WinW = $WinW; WinH = $WinH }
if ($Blend -ne "") { $a["Blend"] = (Join-Path $W ("blend\" + $Blend)) }
if ($Extra -ne "") { $a["Extra"] = @($Extra) }
if ($Base) { $env:BFA_RIG_BASE = (Join-Path $W "baseline_v3") } else { Remove-Item Env:BFA_RIG_BASE -ErrorAction SilentlyContinue }
if ($PreWrite) {    # the launcher writes the settings folder first so the start splash does not take the first click
    $ur = Join-Path $W ("userres_live\" + $Backend + "_prewritten"); New-Item -ItemType Directory -Force -Path $ur, (Join-Path $W "tmp") | Out-Null
    Remove-Item -Recurse -Force $ur -ErrorAction SilentlyContinue; New-Item -ItemType Directory -Force -Path $ur | Out-Null
    $env:BLENDER_USER_RESOURCES = $ur; $env:TEMP = (Join-Path $W "tmp"); $env:TMP = $env:TEMP
    & "$env:BFORARTISTS" -b --factory-startup --python-expr "import bpy; bpy.ops.wm.save_userpref()" | Out-Null
    $a["UserResName"] = $Backend + "_prewritten"
}
$res = Join-Path $W ("results\live\" + $Tag + "_" + $Backend + ".json")
if (Test-Path $res) { Remove-Item $res }
& (Join-Path $W "run_live.ps1") @a | Out-Null
Remove-Item Env:BFA_RIG_BASE -ErrorAction SilentlyContinue
Get-Content (Join-Path $W ("logs\live_" + $Tag + "_" + $Backend + ".log")) -ErrorAction SilentlyContinue | Select-Object -Last 40
Get-Content (Join-Path $W ("logs\win_" + $Tag + "_" + $Backend + ".out.txt")) -ErrorAction SilentlyContinue | Where-Object { $_ -match "BFA_RIG|Traceback|Error" } | Select-Object -Last 12
