# Unpause, recover interrupted state and continue.
param([string]$Project = ".")
& (Join-Path $PSScriptRoot "harness.ps1") resume --project $Project @args
exit $LASTEXITCODE
