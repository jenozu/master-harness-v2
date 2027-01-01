# Run every mandatory approved check. No AI involved.
param([string]$Project = ".")
& (Join-Path $PSScriptRoot "harness.ps1") checks run --project $Project @args
exit $LASTEXITCODE
