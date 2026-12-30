$ErrorActionPreference='Stop'
$root=(Get-Location).Path
$task='RadarTomography-Rust915-H32'
$old=Get-ScheduledTask -TaskName RadarTomography-1230-night_ring
$act=New-ScheduledTaskAction -Execute $old.Actions[0].Execute -Argument '-u sub_ring.py' -WorkingDirectory $root
$settings=New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Hours 24) -RestartCount 2 -RestartInterval (New-TimeSpan -Minutes 3) -MultipleInstances IgnoreNew -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
$principal=New-ScheduledTaskPrincipal -UserId $old.Principal.UserId -LogonType S4U -RunLevel Limited
if (!(Get-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue)) {
    Register-ScheduledTask -TaskName $task -Action $act -Principal $principal -Settings $settings | Out-Null
}

Start-ScheduledTask -TaskName $task
Start-Sleep -Seconds 4
Get-ScheduledTask -TaskName $task | select TaskName,State
Get-Content rust915/worker.log -Tail 6
