param([string]$GameDir)
$ErrorActionPreference = 'Stop'
if (!$GameDir) { $GameDir = Read-Host 'Full path to SPT 5.0 game folder' }
$GameDir = (Resolve-Path -LiteralPath $GameDir.Trim('"')).Path
if (!(Test-Path "$GameDir\SPT_Runtime") -or !(Test-Path "$GameDir\BepInEx\plugins\sptushonka") -or !(Test-Path "$GameDir\BepInEx\interop\Assembly-CSharp.dll")) {
    throw 'Not an initialized SPT 5.0 folder. Start SPT once, wait for the main menu, then quit.'
}
if (!(Get-Command dotnet -ErrorAction SilentlyContinue)) { throw 'Install .NET 10 SDK: https://dotnet.microsoft.com/download/dotnet/10.0' }
if (!(dotnet --list-sdks | Select-String '^10\.')) { throw '.NET 10 SDK is missing.' }
$proj = Join-Path $PSScriptRoot 'plugin\Radar.csproj'
Write-Host 'Restoring SPT 5.0 client-mod packages and building...'
dotnet build $proj -c Release
if ($LASTEXITCODE -ne 0) { throw 'Build failed; no mod was installed. Copy the full errors for diagnosis.' }
$dll = Join-Path $PSScriptRoot 'plugin\bin\Release\net10.0\SPTWebRadar.dll'
if (!(Test-Path $dll)) { throw "Build completed but DLL was not found: $dll" }
$dest = Join-Path $GameDir 'BepInEx\plugins\SPTWebRadar'
New-Item -ItemType Directory -Force $dest | Out-Null
Copy-Item $dll $dest -Force
$pdb = Join-Path $PSScriptRoot 'plugin\bin\Release\net10.0\SPTWebRadar.pdb'
if (Test-Path $pdb) { Copy-Item $pdb $dest -Force }
$config = @{ gameDir = $GameDir } | ConvertTo-Json
Set-Content -Path (Join-Path $PSScriptRoot 'config.json') -Value $config -Encoding UTF8
Write-Host "Installed: $dest"
Write-Host "Saved local SPT database path: $(Join-Path $PSScriptRoot 'config.json')"
Write-Host 'Start SPT, enter a solo raid, then run START.cmd from this project folder.'
