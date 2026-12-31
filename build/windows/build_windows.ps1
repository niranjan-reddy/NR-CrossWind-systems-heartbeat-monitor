$ErrorActionPreference = "Stop"

$ScriptDirectory = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = (Resolve-Path (Join-Path $ScriptDirectory "..\..")).Path
$ReleaseVersion = "1.0.0"
$Python = (Get-Command python -ErrorAction Stop).Source
$PythonVersion = & $Python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
if ([version]$PythonVersion -lt [version]"3.12") {
    throw "PulseWatch packaging requires Python 3.12 or newer; found $PythonVersion."
}

$IsccCommand = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if ($IsccCommand) {
    $ISCC = $IsccCommand.Source
} else {
    $DefaultIscc = Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"
    if (-not (Test-Path $DefaultIscc)) {
        throw "Inno Setup 6 was not found. Install it or add ISCC.exe to PATH."
    }
    $ISCC = $DefaultIscc
}

$WorkDirectory = Join-Path ([System.IO.Path]::GetTempPath()) "PulseWatch-build-$([guid]::NewGuid().ToString('N'))"
New-Item -ItemType Directory -Path $WorkDirectory | Out-Null

try {
    $Venv = Join-Path $WorkDirectory "venv"
    & $Python -m venv $Venv
    if ($LASTEXITCODE -ne 0) { throw "Unable to create the packaging virtual environment." }

    $BuildPython = Join-Path $Venv "Scripts\python.exe"
    & $BuildPython -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) { throw "Unable to update pip in the packaging environment." }
    & $BuildPython -m pip install --editable $ProjectRoot pyinstaller
    if ($LASTEXITCODE -ne 0) { throw "Unable to install PulseWatch packaging dependencies." }

    & $BuildPython (Join-Path $ProjectRoot "build\make_icon.py") --output-root (Join-Path $ProjectRoot "build")
    if ($LASTEXITCODE -ne 0) { throw "Icon generation failed." }

    $BundleDirectory = Join-Path $WorkDirectory "dist"
    $PyInstallerWork = Join-Path $WorkDirectory "pyinstaller-work"
    $SpecFile = Join-Path $ProjectRoot "build\windows\PulseWatch.spec"
    & $BuildPython -m PyInstaller --clean --noconfirm --distpath $BundleDirectory --workpath $PyInstallerWork $SpecFile
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed to build PulseWatch." }

    $ReleaseDirectory = Join-Path $ProjectRoot "dist"
    New-Item -ItemType Directory -Force -Path $ReleaseDirectory | Out-Null
    $InstallerScript = Join-Path $ProjectRoot "build\windows\installer.iss"
    $InstallerBundle = Join-Path $BundleDirectory "PulseWatch"
    Push-Location $ScriptDirectory
    try {
        & $ISCC "/DAppVersion=$ReleaseVersion" "/DProjectRoot=$ProjectRoot" "/DSourceDir=$InstallerBundle" "/DOutputDir=$ReleaseDirectory" $InstallerScript
        if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed to create the installer." }
    } finally {
        Pop-Location
    }

    Write-Host "Created $(Join-Path $ReleaseDirectory "PulseWatch-Setup-v$ReleaseVersion.exe")"
} finally {
    Remove-Item -LiteralPath $WorkDirectory -Recurse -Force
}