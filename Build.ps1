param(
    [switch]$Init,
    [switch]$Run,
    [switch]$Build,
    [switch]$Clean,
    [switch]$UpdatePackages,
    [switch]$Release,
    [string]$AppName = "X4D Engineering Explorer",
    [string]$EntryPoint = "app.py",
    [string]$VenvPath = ".venv"
)

$ErrorActionPreference = "Stop"

function Write-Step($msg) {
    Write-Host ""
    Write-Host ">>> $msg" -ForegroundColor Cyan
}

function Ensure-Folder($path) {
    if (!(Test-Path $path)) {
        New-Item -ItemType Directory -Path $path -Force | Out-Null
    }
}

function Ensure-Venv {
    Write-Step "Checking Python"
    python --version

    if (!(Test-Path $VenvPath)) {
        Write-Step "Creating virtual environment"
        python -m venv $VenvPath
    }

    $script:PythonExe = Join-Path $VenvPath "Scripts\python.exe"
    $script:PipExe = Join-Path $VenvPath "Scripts\pip.exe"

    Write-Step "Upgrading pip"
    & $PythonExe -m pip install --upgrade pip

    Write-Step "Installing requirements"
    & $PipExe install -r requirements.txt
}

function Init-Project {
    Write-Step "Creating project folders"
    $folders = @(
        "core","ui","explorer","preview","converters","reports",
        "resources","plugins","tests","tools","tools\ODA","release"
    )

    foreach ($folder in $folders) {
        Ensure-Folder $folder
    }

    Write-Step "Ensuring Python packages"
    $packages = @("core","ui","explorer","preview","converters","reports","plugins")
    foreach ($pkg in $packages) {
        New-Item -ItemType File -Path "$pkg\__init__.py" -Force | Out-Null
    }

    Ensure-Venv

    Write-Host ""
    Write-Host "Initialization complete." -ForegroundColor Green
}

function Run-App {
    Ensure-Venv
    Write-Step "Running application"
    & $PythonExe $EntryPoint
}

function Clean-Project {
    Write-Step "Cleaning build artifacts"
    Remove-Item "build" -Recurse -Force -ErrorAction SilentlyContinue
    Remove-Item "dist" -Recurse -Force -ErrorAction SilentlyContinue
    Remove-Item "release" -Recurse -Force -ErrorAction SilentlyContinue
    Remove-Item "$AppName.spec" -Force -ErrorAction SilentlyContinue

    Get-ChildItem -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue

    Write-Host "Clean complete." -ForegroundColor Green
}

function Build-App {
    Ensure-Venv

    Write-Step "Building portable app with PyInstaller"
    & $PythonExe -m PyInstaller --onedir --windowed --name $AppName $EntryPoint

    $DistAppFolder = Join-Path "dist" $AppName

    Write-Step "Copying tools"
    if (Test-Path "tools") {
        Copy-Item "tools" $DistAppFolder -Recurse -Force
    }

    Write-Step "Copying settings.json if present"
    if (Test-Path "settings.json") {
        Copy-Item "settings.json" $DistAppFolder -Force
    }

    Ensure-Folder (Join-Path $DistAppFolder "reports_output")

    Write-Host ""
    Write-Host "Build complete: $DistAppFolder" -ForegroundColor Green
}

function Create-Release {
    Build-App

    Write-Step "Creating release ZIP"
    Ensure-Folder "release"

    $Timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $SafeName = $AppName.Replace(" ", "_")
    $ZipPath = Join-Path "release" "$SafeName`_$Timestamp.zip"
    $DistAppFolder = Join-Path "dist" $AppName

    Compress-Archive -Path "$DistAppFolder\*" -DestinationPath $ZipPath -Force

    Write-Host ""
    Write-Host "Release created: $ZipPath" -ForegroundColor Green
}

if ($Clean) { Clean-Project }
if ($Init) { Init-Project }
if ($UpdatePackages) { Ensure-Venv }
if ($Run) { Run-App }
if ($Build) { Build-App }
if ($Release) { Create-Release }

if (-not ($Init -or $Run -or $Build -or $Clean -or $UpdatePackages -or $Release)) {
    Write-Host ""
    Write-Host "Usage:" -ForegroundColor Yellow
    Write-Host ".\Build.ps1 -Init"
    Write-Host ".\Build.ps1 -Run"
    Write-Host ".\Build.ps1 -Build"
    Write-Host ".\Build.ps1 -Release"
    Write-Host ".\Build.ps1 -Clean"
}
