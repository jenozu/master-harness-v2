param([string]$Root = (Get-Location).Path)
python -m harness.cli --root $Root init
python -m harness.cli --root $Root discover
python -m harness.cli --root $Root status
