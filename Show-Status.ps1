# Current project status.
param([string]$Project = ".")
& (Join-Path $PSScriptRoot "harness.ps1") status --project $Project @args
exit $LASTEXITCODE
