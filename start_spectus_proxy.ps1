$pythonCommand = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCommand) {
  $pythonCommand = Get-Command py -ErrorAction SilentlyContinue
}

if (-not $pythonCommand) {
  Write-Error "Python was not found. Install Python 3 or add it to PATH, then run this script again."
  exit 1
}

$script = Join-Path $PSScriptRoot "spectus_proxy.py"

Start-Process -FilePath $pythonCommand.Source `
  -ArgumentList $script `
  -WorkingDirectory $PSScriptRoot `
  -WindowStyle Hidden

Write-Host "SpecTUS proxy started at http://127.0.0.1:8787/predict"
