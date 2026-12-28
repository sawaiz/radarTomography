# On-demand, fixed simulation only. No recurring trigger or stored password.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$taskName = 'RadarTomography-A16-arm-v2'
$python = (Get-Command python.exe).Source
$task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
if ($task) {
    Write-Output "Existing simulation task $($task.State)"
    exit 0
}
if ((Test-Path 'arm_p128') -or (Test-Path 'arm.log')) { throw 'Existing simulation data. Check progress before submitting.' }
$action = New-ScheduledTaskAction -Execute $python -Argument '-u arm_follow.py' -WorkingDirectory $PSScriptRoot
$account = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $account -LogonType S4U -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Hours 48) -MultipleInstances IgnoreNew -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $taskName -Action $action -Principal $principal -Settings $settings -Description 'Run A16 openEMS arm, empty, muscle once on demand' | Out-Null
Start-ScheduledTask -TaskName $taskName
Start-Sleep -Seconds 4
Get-ScheduledTask -TaskName $taskName | Select-Object TaskName,State
Get-ScheduledTaskInfo -TaskName $taskName | Select-Object LastRunTime,LastTaskResult
if (Test-Path 'queue.log') { Get-Content 'queue.log' -Tail 4 }
if (Test-Path 'arm.log') { Get-Content 'arm.log' -Tail 5 }
