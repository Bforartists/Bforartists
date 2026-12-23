# The live matrix of the study, one window after the other (each self-quits; run_live.ps1 has the watchdog on its own PID).
$W = $PSScriptRoot
$runs = @()
foreach ($b in "opengl", "vulkan") {
    foreach ($f in "image", "mesh", "gp") { $runs += , @($b, "today", "flat_$f") }
    foreach ($f in "image", "mesh", "gp", "gp_onearm", "image_onepiece") { $runs += , @($b, "flat", "flat_$f") }
}
foreach ($r in $runs) {
    $b, $mode, $file = $r
    $tag = "${file}_$mode"
    & "$W\run_one.ps1" -Backend $b -Script live_flat.py -Tag $tag -Blend "$file.blend" -Extra $mode | Out-Null
    $res = "$W\results\live\${tag}_$b.json"
    $tb = @(Select-String -Path "$W\logs\win_${tag}_$b.err.txt" -Pattern "Traceback" -ErrorAction SilentlyContinue).Count
    if (Test-Path $res) { $j = Get-Content $res -Raw | ConvertFrom-Json; "$b $tag all_ok=$($j.all_ok) elapsed=$($j.elapsed_s) tracebacks=$tb" } else { "$b $tag NO RESULT tracebacks=$tb" }
}
"batch done"
