# Deploy built extension from the server mount (V:) to the Chrome Load unpacked folder (D:).
# Skips if either path is missing. Excludes node_modules, refs, .git, and local junk.

param(
    [string]$Source = "V:\files\temp\extensions-web-chat\booru-web-chat",
    [string]$Dest = "D:\Documents\apps\extension\booru-web-chat",
    [switch]$WhatIf
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $Source)) {
    Write-Host "SKIP: source not available: $Source"
    exit 0
}
if (-not (Test-Path -LiteralPath (Split-Path -Parent $Dest))) {
    Write-Host "SKIP: destination parent not available: $(Split-Path -Parent $Dest)"
    exit 0
}

if (-not (Test-Path -LiteralPath $Dest)) {
    if ($WhatIf) {
        Write-Host "Would create: $Dest"
    } else {
        New-Item -ItemType Directory -Path $Dest -Force | Out-Null
    }
}

$excludeDirs = @("node_modules", "refs", ".git", ".cursor")
$excludeFiles = @(".DS_Store", "Thumbs.db")

# Ensure dist/inject.js exists (required for Chrome)
$inject = Join-Path $Source "dist\inject.js"
if (-not (Test-Path -LiteralPath $inject)) {
    Write-Error "Missing dist\inject.js in source. Run 'npm run build' on the server mount first."
    exit 1
}

$manifest = Join-Path $Source "manifest.json"
if (Test-Path -LiteralPath $manifest) {
    $ver = (Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json).version
    Write-Host "Deploying booru-web-chat v$ver"
} else {
    Write-Host "Deploying booru-web-chat (no manifest version)"
}

Write-Host "  from: $Source"
Write-Host "  to:   $Dest"

$robocopyArgs = @(
    $Source,
    $Dest,
    "/E",
    "/XD", $excludeDirs,
    "/XF", $excludeFiles,
    "/NFL", "/NDL", "/NJH", "/NJS", "/NP"
)
if ($WhatIf) {
    $robocopyArgs += "/L"
}

& robocopy @robocopyArgs
# robocopy exit codes 0–7 are success-ish
$code = $LASTEXITCODE
if ($code -ge 8) {
    Write-Error "robocopy failed with exit code $code"
    exit $code
}

Write-Host "OK. Reload the extension in chrome://extensions (Load unpacked → $Dest)."
exit 0
