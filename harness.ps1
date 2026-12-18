# Any harness command:  .\harness.ps1 status -C C:\path\to\project
$python = if (Get-Command python -ErrorAction SilentlyContinue) { 'python' } else { 'py' }
& $python (Join-Path $PSScriptRoot 'harness_run.py') @args
exit $LASTEXITCODE
