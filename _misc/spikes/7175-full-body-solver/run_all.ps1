# Runs the whole spike from a clean start and writes RESULTS.md. Usage: powershell -File run_all.ps1
# Only runs the existing build in background mode, one process at a time, each with a timeout. Exit codes go to run_status.json.
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$exe = "C:\3D_Stuff\bfa_build_windows_Release_x64_vc17_Release\bin\bforartists.exe"
Set-Location $here
Remove-Item -Force -ErrorAction SilentlyContinue rig.blend, results.json, skeleton.json, bones_dump.txt, run_status.json, RESULTS.md, log_*.txt, err_*.txt
$status = [ordered]@{}
function Run-Bf($script, $blend) {
    $a = @("-b", "--factory-startup"); if ($blend) { $a += $blend }; $a += @("--python", $script)
    $p = Start-Process -FilePath $exe -ArgumentList $a -NoNewWindow -PassThru -RedirectStandardOutput "log_$script.txt" -RedirectStandardError "err_$script.txt"
    $null = $p.Handle      # keeps the process handle so ExitCode is available after exit
    if (-not $p.WaitForExit(600000)) { Stop-Process -Id $p.Id -Force; $script:status[$script] = "timeout"; throw "timeout in $script" }
    $script:status[$script] = $p.ExitCode
    # background-mode Blender exits 0 even after a python exception, so look at stderr too
    if (Select-String -Path "err_$script.txt" -Pattern "Traceback" -Quiet) { $script:status[$script] = "python traceback (exit $($p.ExitCode))"; throw "python error in $script" }
    Write-Host "$script exit $($p.ExitCode)"
}
try {
    Run-Bf "a1_make_rig.py" $null
    Run-Bf "a2_rig_cost.py" "rig.blend"
    Run-Bf "b0_skeleton.py" "rig.blend"
    Run-Bf "b_run.py" $null
    Run-Bf "c_writeback.py" "rig.blend"
} finally {
    $status | ConvertTo-Json | Set-Content -Encoding utf8 run_status.json
}
python report_gen.py
$status["report_gen.py"] = $LASTEXITCODE
$status | ConvertTo-Json | Set-Content -Encoding utf8 run_status.json
Write-Host "report_gen exit $LASTEXITCODE"
