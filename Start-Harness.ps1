# Advance every eligible task.
param([string]$Project = ".")
& (Join-Path $PSScriptRoot "harness.ps1") start --project $Project @args
exit $LASTEXITCODE
