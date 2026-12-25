$ErrorActionPreference = 'Stop'
$script = Join-Path $PSScriptRoot 'refresh.ps1'
$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument ('-NoProfile -File "' + $script + '"')
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At 9am
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName 'Bank Reporting Refresh' -Action $action -Trigger $trigger -Settings $settings -Description 'Validate bank-quarter CSV and refresh Power BI data' -ErrorAction Stop
