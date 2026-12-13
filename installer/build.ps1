<#
  Builds the Windows installer for Kundrathur MSW DSS.

    powershell -ExecutionPolicy Bypass -File installer\build.ps1

  Needs: Python 3.11 (64-bit) on PATH (or $env:BUILD_PYTHON), Inno Setup 6.
  Output: dist\KundrathurDSS-Setup-<version>.exe
#>
param(
    [string]$Version = "1.0.0",
    [string]$PyVersion = "3.11.9",
    [switch]$NoInstaller   # only build build\app (portable folder), skip Inno Setup
)
$ErrorActionPreference = "Stop"
$Root  = Split-Path -Parent $PSScriptRoot
$Build = Join-Path $Root "build"
$App   = Join-Path $Build "app"
$Cache = Join-Path $PSScriptRoot "cache"
$Py    = Join-Path $App "python"

function Step($msg) { Write-Host "==> $msg" -ForegroundColor Cyan }

# ---------------------------------------------------------------- tools
$BuildPython = $env:BUILD_PYTHON
if (-not $BuildPython) { $BuildPython = "python" }
$pyVer = & $BuildPython -c "import sys,struct;print('%d.%d-%d' % (sys.version_info[0], sys.version_info[1], struct.calcsize('P')*8))"
if ($pyVer -ne "3.11-64") { throw "Build Python must be 64-bit 3.11 (found $pyVer). Set BUILD_PYTHON." }

$Iscc = @(
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $Iscc -and -not $NoInstaller) { throw "Inno Setup 6 not found. Install it from https://jrsoftware.org/isdl.php" }

# ---------------------------------------------------------------- clean
Step "Cleaning build folder"
if (Test-Path $Build) { Remove-Item $Build -Recurse -Force }
New-Item -ItemType Directory -Force $App, $Cache | Out-Null

# ---------------------------------------------------------------- python
$zip = Join-Path $Cache "python-$PyVersion-embed-amd64.zip"
if (-not (Test-Path $zip)) {
    Step "Downloading Python $PyVersion embeddable package"
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest "https://www.python.org/ftp/python/$PyVersion/python-$PyVersion-embed-amd64.zip" -OutFile $zip -UseBasicParsing
}
Step "Extracting Python"
Expand-Archive $zip -DestinationPath $Py -Force
# Enable site-packages and put the app folder on sys.path
$pth = Get-ChildItem $Py -Filter "python*._pth" | Select-Object -First 1
Set-Content $pth.FullName -Encoding ascii -Value @(
    ($pth.BaseName + ".zip"), ".", "Lib\site-packages", "..", "import site"
)

# ---------------------------------------------------------------- packages
Step "Installing Python packages"
$site = Join-Path $Py "Lib\site-packages"
& $BuildPython -m pip install --disable-pip-version-check --no-warn-script-location `
    --prefer-binary --target $site `
    -r (Join-Path $Root "requirements-desktop.txt") `
    -c (Join-Path $PSScriptRoot "constraints.txt")
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }

Step "Trimming test suites and scripts"
Get-ChildItem $site -Recurse -Directory -Filter "tests" | Remove-Item -Recurse -Force
if (Test-Path "$site\bin") { Remove-Item "$site\bin" -Recurse -Force }

# ---------------------------------------------------------------- app files
Step "Copying application"
robocopy (Join-Path $Root "apps") (Join-Path $App "apps") /E /XD __pycache__ node_modules /XF *.pyc db.sqlite3 gulpfile.js package.json /NFL /NDL /NJH /NJS | Out-Null
robocopy (Join-Path $Root "models") (Join-Path $App "models") /E /XF .gitkeep /NFL /NDL /NJH /NJS | Out-Null
New-Item -ItemType Directory -Force (Join-Path $App "desktop") | Out-Null
Copy-Item (Join-Path $Root "run.py"), (Join-Path $Root "kundrathur.gpkg") $App
Copy-Item (Join-Path $Root "desktop\launcher.py"), (Join-Path $Root "desktop\dss.ico") (Join-Path $App "desktop")
$seed = Join-Path $Root "desktop\seed.sqlite3"
if (Test-Path $seed) { Copy-Item $seed (Join-Path $App "desktop") }
else { Write-Warning "desktop\seed.sqlite3 missing - installer will start with an empty database" }

Step "Pre-compiling Python files"
& (Join-Path $Py "python.exe") -m compileall -q -j 0 $App | Out-Null

# ---------------------------------------------------------------- smoke test
Step "Smoke test (import app)"
$env:DSS_DATA_DIR = Join-Path $Build "smoke"
$env:DATABASE_URL = "sqlite:///" + ((Join-Path $Build "smoke\db.sqlite3") -replace '\\','/')
$env:DEBUG = "False"
New-Item -ItemType Directory -Force $env:DSS_DATA_DIR | Out-Null
Push-Location $App
& (Join-Path $Py "python.exe") -c "import run, waitress, pystray, geopandas, sklearn, h5py; from apps.predict_worker import _load_assets; _load_assets(); print('smoke ok')"
$smoke = $LASTEXITCODE
Pop-Location
Remove-Item Env:DSS_DATA_DIR, Env:DATABASE_URL, Env:DEBUG
Remove-Item (Join-Path $Build "smoke") -Recurse -Force
if ($smoke -ne 0) { throw "Smoke test failed" }

if ($NoInstaller) { Step "Done: portable app in $App"; return }

# ---------------------------------------------------------------- installer
Step "Compiling installer"
& $Iscc "/DAppVersion=$Version" "/DSourceDir=$App" "/O$(Join-Path $Root 'dist')" (Join-Path $PSScriptRoot "DSS.iss")
if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed" }

# Optional code signing: set SIGN_PFX (+ SIGN_PFX_PASSWORD) to sign the setup
$setup = Join-Path $Root "dist\KundrathurDSS-Setup-$Version.exe"
if ($env:SIGN_PFX) {
    Step "Signing installer"
    $signtool = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin" -Recurse -Filter signtool.exe |
        Where-Object FullName -like "*x64*" | Select-Object -Last 1
    & $signtool.FullName sign /f $env:SIGN_PFX /p $env:SIGN_PFX_PASSWORD /fd sha256 `
        /tr http://timestamp.digicert.com /td sha256 $setup
}

$hash = (Get-FileHash $setup -Algorithm SHA256).Hash
"$hash  $(Split-Path $setup -Leaf)" | Set-Content -Encoding ascii "$setup.sha256"
Step "Done: $setup"
Write-Host "SHA256 $hash"
