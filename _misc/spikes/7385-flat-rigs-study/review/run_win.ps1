# Starts ONE self-quitting test window with private settings, waits at most 180 s, stops only the PID it started.
param([ValidateSet("opengl","vulkan")][string]$Backend="opengl",[string]$Script,[string]$Log,[string]$Blend="",[string]$Extra="",[int]$WinW=1300,[int]$WinH=800,[int]$Limit=180)
$R=$PSScriptRoot; $exe="$env:BFORARTISTS"
$env:BLENDER_USER_RESOURCES="$R\userres_live_$Backend"; $env:TEMP="$R\tmp"; $env:TMP="$R\tmp"; $env:PYTHONDONTWRITEBYTECODE="1"
New-Item -ItemType Directory -Force $env:BLENDER_USER_RESOURCES,"$R\logs","$R\screens" | Out-Null
$a=@("--factory-startup","--enable-event-simulate","--gpu-backend",$Backend,"-p","60","60","$WinW","$WinH"); if($Blend){$a+=$Blend}
$a+=@("--python","$R\$Script","--")+@($Extra -split "," | Where-Object {$_})
$p=Start-Process -FilePath $exe -ArgumentList $a -PassThru -RedirectStandardOutput "$R\logs\$Log.out.txt" -RedirectStandardError "$R\logs\$Log.err.txt"
"PID $($p.Id)"; if(-not $p.WaitForExit($Limit*1000)){"watchdog: stopping exactly PID $($p.Id)"; Stop-Process -Id $p.Id -Force}; "exit $($p.ExitCode)"
