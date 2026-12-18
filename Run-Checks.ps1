param([string]$Root = (Get-Location).Path)
python -m pytest -q
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
