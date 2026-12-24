# Starts ONE test window of this work folder (own process, simulated events, private settings), waits at most 180 s, stops only that PID.
# Usage: run_live.ps1 -Backend opengl|vulkan -Script live_l1.py -Tag l1 [-Blend <file>] [-Extra a,b]
param([ValidateSet("opengl","vulkan")][string]$Backend = "opengl", [string]$Script = "live_l1.py", [string]$Tag = "l1", [string]$Blend = "", [string[]]$Extra = @(), [string]$UserResName = "", [int]$WinW = 1300, [int]$WinH = 800)
$Extra = @($Extra | ForEach-Object { $_ -split "," } | Where-Object { $_ -ne "" })
$Work = $PSScriptRoot; $Rev = Split-Path $PSScriptRoot
$exe = "$env:BFORARTISTS"
$env:BLENDER_USER_RESOURCES = Join-Path $Rev ("userres\live_" + $(if ($UserResName -ne "") { $UserResName } else { $Backend }))
New-Item -ItemType Directory -Force -Path $env:BLENDER_USER_RESOURCES | Out-Null
$env:TEMP = Join-Path $Rev "tmp"; $env:TMP = $env:TEMP; $env:PYTHONDONTWRITEBYTECODE = "1"
$out = Join-Path $Work "logs\win_${Tag}_$Backend.out.txt"; $err = Join-Path $Work "logs\win_${Tag}_$Backend.err.txt"
$a = @("--factory-startup","--enable-event-simulate","--gpu-backend",$Backend,"-p","60","60","$WinW","$WinH")
if ($Blend -ne "") { $a += $Blend }
$a += @("--python", (Join-Path $Work "tests\$Script"), "--", $Backend, $Tag) + $Extra
$p = Start-Process -FilePath $exe -ArgumentList $a -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
"started PID $($p.Id) at $(Get-Date -Format o)"
if (-not $p.WaitForExit(180000)) { "watchdog: stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force }
"exit code: $($p.ExitCode)"
