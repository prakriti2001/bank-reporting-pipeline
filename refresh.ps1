$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
New-Item -ItemType Directory -Force 'output' | Out-Null
$log = 'output/refresh.log'
Add-Content $log ("[{0}] Starting bank reporting refresh" -f (Get-Date -Format o))
cmd.exe /d /c 'py -3 rebuild.py --reconcile >> output\refresh.log 2>&1'
$code = $LASTEXITCODE
Add-Content $log ("[{0}] Exit code {1}" -f (Get-Date -Format o), $code)
exit $code
