$W='<work>/threads'
$env:TEMP="$W\tmp"; $env:TMP="$W\tmp"
$exe='<bforartists>/bforartists.exe'
$ths=@('1','2','4','8','0')
$load=@()
for($r=0;$r -lt 3;$r++){
  for($j=0;$j -lt 5;$j++){
    $t=$ths[($j+$r*2) % 5]
    $cpu=(Get-Counter '\Processor(_Total)\% Processor Time' -SampleInterval 1 -MaxSamples 3 | % {$_.CounterSamples.CookedValue} | measure -Average).Average
    $others=@(Get-Process | ? {$_.ProcessName -match 'blender|bforartists'}).Count
    $load += [pscustomobject]@{round=$r;threads=$t;cpu_before_pct=$cpu;other_bfa_blender_procs=$others}
    $env:BLENDER_USER_RESOURCES="$W\userres_r${r}_t$t"
    New-Item -ItemType Directory -Force $env:BLENDER_USER_RESOURCES | out-null
    $p = Start-Process $exe -ArgumentList '-b','-t',$t,'--factory-startup','--python-exit-code','1','--python',"$W\depth_threads.py",'--',"$W\res\r${r}_t$t.json","$r" -RedirectStandardOutput "$W\logs\r${r}_t$t.txt" -NoNewWindow -PassThru -Wait
    "r$r t$t exit $($p.ExitCode) cpu_before $cpu" | Add-Content "$W\logs\runner.txt"
  }
}
$load | ConvertTo-Json | Set-Content "$W\res\load.json"
"ALLDONE" | Add-Content "$W\logs\runner.txt"
