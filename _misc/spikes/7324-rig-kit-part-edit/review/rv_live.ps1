# Review of #7324: starts ONE live test window (own process, simulated events, private settings and temp inside the review folder), waits at most 240 s,
# then stops exactly that PID if it is still running. Never touches any other process.
# Usage: rv_live.ps1 -Backend opengl|vulkan -Script lv_dog.py -Tag dog [-Blend <file>] [-Extra a,b] [-Code builder|patched] [-WinW 1300 -WinH 800]
param([ValidateSet("opengl","vulkan")][string]$Backend = "opengl", [string]$Script, [string]$Tag, [string]$Blend = "", [string]$Extra = "", [string]$Code = "builder", [int]$WinW = 1300, [int]$WinH = 800, [int]$Limit = 240)
$R = $PSScriptRoot
$exe = "$env:BFORARTISTS"
$ur = Join-Path $R ("userres_live\" + $Backend)
New-Item -ItemType Directory -Force -Path $ur, (Join-Path $R "tmp"), (Join-Path $R "logs") | Out-Null
$env:BLENDER_USER_RESOURCES = $ur; $env:TEMP = Join-Path $R "tmp"; $env:TMP = $env:TEMP; $env:PYTHONDONTWRITEBYTECODE = "1"; $env:CODE = $(if ($Code -eq "patched") { "patched" } else { "" })
if (-not (Test-Path (Join-Path $ur "config\userpref.blend"))) { & $exe -b --factory-startup --python-expr "import bpy; bpy.ops.wm.save_userpref()" | Out-Null }
$out = Join-Path $R "logs\win_${Tag}_$Backend.out.txt"; $err = Join-Path $R "logs\win_${Tag}_$Backend.err.txt"
$a = @("--factory-startup","--enable-event-simulate","--gpu-backend",$Backend,"-p","60","60","$WinW","$WinH")
if ($Blend -ne "") { $a += $Blend }
$a += @("--python", (Join-Path $R "tests\$Script"), "--", $Backend, $Tag)
if ($Extra -ne "") { $a += @($Extra -split ",") }
$p = Start-Process -FilePath $exe -ArgumentList $a -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
"started PID $($p.Id)"
if (-not $p.WaitForExit($Limit * 1000)) { "watchdog: stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force }
"exit code: $($p.ExitCode)"
