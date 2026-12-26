# Developer command. Build on Windows 10 or 11 x64 from clean, private inputs.
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
function Invoke-BuildStep {
    param([string]$Program, [Parameter(ValueFromRemainingArguments=$true)][string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program failed with exit code $LASTEXITCODE" }
}
if ($env:OS -ne 'Windows_NT' -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64') {
    throw 'Use a 64-bit Windows build machine.'
}
$buildNumber = [int](Get-ItemPropertyValue 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' 'CurrentBuildNumber')
if ($buildNumber -lt 10240) { throw 'Windows 10 or 11 is required.' }
Write-Host "Building FarmPulses for Windows 10 and 11 x64 on build $buildNumber"
foreach ($source in 'backend','frontend') {
    if (!(Test-Path ".private/$source/.git")) { throw "Missing source checkout in .private/$source" }
}
$env:PYTHONUTF8 = '1'
$env:NEXT_PUBLIC_API_URL = '/api'
$env:NEXT_TELEMETRY_DISABLED = '1'
$env:CSC_IDENTITY_AUTO_DISCOVERY = 'false'
Invoke-BuildStep py '-3.12' '-m' venv .private/venv
$python = (Resolve-Path .private/venv/Scripts/python.exe).Path
Invoke-BuildStep $python '-m' pip install '-r' requirements.txt
Invoke-BuildStep npm.cmd ci
Invoke-BuildStep npm.cmd test
Invoke-BuildStep $python scripts/stage.py
Invoke-BuildStep $python tests/smoke.py
Invoke-BuildStep $python scripts/freeze.py
Invoke-BuildStep $python tests/smoke.py stage/api/farm-api.exe
Push-Location stage/web
try {
    Invoke-BuildStep npm.cmd install 'next@15.5.31' '--save-exact' '--no-audit'
    Invoke-BuildStep npm.cmd run build
} finally { Pop-Location }
Invoke-BuildStep $python scripts/site.py
$env:CHROMIUM_PATH = "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe"
if (!(Test-Path $env:CHROMIUM_PATH)) {
    $env:CHROMIUM_PATH = "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe"
}
Invoke-BuildStep node tests/browser.cjs
Invoke-BuildStep npm.cmd run installer
Invoke-BuildStep node tests/browser.cjs dist/win-unpacked/FarmPulses.exe
