param(
  [string]$Output = ""
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Parent = Split-Path -Parent $Root
$Name = Split-Path -Leaf $Root
if (-not $Output) {
  $Output = Join-Path $Parent "$Name.zip"
}

if (Test-Path $Output) {
  Remove-Item -LiteralPath $Output -Force
}

$exclude = @(
  "reports",
  "__pycache__",
  ".pytest_cache"
)

$temp = Join-Path ([System.IO.Path]::GetTempPath()) ("incident-agent-package-" + [System.Guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Force -Path $temp | Out-Null
$stage = Join-Path $temp $Name
New-Item -ItemType Directory -Force -Path $stage | Out-Null

Get-ChildItem -LiteralPath $Root -Force | Where-Object {
  $exclude -notcontains $_.Name
} | ForEach-Object {
  Copy-Item -LiteralPath $_.FullName -Destination $stage -Recurse -Force
}

Compress-Archive -Path $stage -DestinationPath $Output -Force
Remove-Item -LiteralPath $temp -Recurse -Force
Write-Host "Created package: $Output"

