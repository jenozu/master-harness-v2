param([string]$Root = (Get-Location).Path)
python -m harness.cli --root $Root recover
python -m harness.cli --root $Root status
