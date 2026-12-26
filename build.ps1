#Requires -Version 5.1
[CmdletBinding()]
param(
    [string]$PythonExe,
    [switch]$InstallDeps,
    [switch]$SkipSmoke,
    [switch]$Console
)

$ErrorActionPreference = 'Stop'
$RepoRoot = $PSScriptRoot
Set-Location -LiteralPath $RepoRoot

function Resolve-PythonExe {
    param([string]$Explicit)

    if ($Explicit) {
        if (-not (Test-Path -LiteralPath $Explicit)) {
            throw "PythonExe not found: $Explicit"
        }
        return (Resolve-Path -LiteralPath $Explicit).Path
    }

    $venvPython = Join-Path $RepoRoot '.venv\Scripts\python.exe'
    if (Test-Path -LiteralPath $venvPython) {
        return (Resolve-Path -LiteralPath $venvPython).Path
    }

    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) {
        return $cmd.Source
    }

    throw 'Python not found. Pass -PythonExe explicitly.'
}

$py = Resolve-PythonExe -Explicit $PythonExe
Write-Host "PYTHON_EXE=$py"

& $py -c "import pygame, numpy, pytest; print('PY_MODULES_OK')"
if ($LASTEXITCODE -ne 0) {
    throw 'Selected Python lacks required modules: pygame, numpy, pytest.'
}

& $py -m PyInstaller --version
if (($LASTEXITCODE -ne 0) -or $InstallDeps) {
    Write-Host 'INSTALLING_BUILD_DEPS'
    & $py -m pip install -r requirements-build.txt
    if ($LASTEXITCODE -ne 0) {
        throw 'Failed to install requirements-build.txt.'
    }

    & $py -m PyInstaller --version
    if ($LASTEXITCODE -ne 0) {
        throw 'PyInstaller is still unavailable after installation.'
    }
}

$pyiArgs = @(
    '-m', 'PyInstaller',
    '--noconfirm',
    '--clean',
    '--name', 'CityGame',
    '--distpath', 'dist',
    '--workpath', 'build',
    '--specpath', 'build',
    '--add-data', "$RepoRoot\data;data",
    '--add-data', "$RepoRoot\assets;assets",
    '--icon', "$RepoRoot\assets\icon.ico",
    'run_game.py'
)

if (-not $Console) {
    # ADR-0003: релизная сборка windowed (без консоли); отладочный
    # вывод идёт в logs/citygame.log. -Console — отладочная сборка.
    $pyiArgs += '--windowed'
}

Write-Host 'PYINSTALLER_START'
& $py @pyiArgs
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed with exit code $LASTEXITCODE."
}

$exe = Join-Path $RepoRoot 'dist\CityGame\CityGame.exe'
if (-not (Test-Path -LiteralPath $exe)) {
    throw "Expected executable not found: $exe"
}

$exeItem = Get-Item -LiteralPath $exe
Write-Host "BUILD_OK EXE=$($exeItem.FullName) SIZE=$($exeItem.Length)"

if (-not $SkipSmoke) {
    Write-Host 'SMOKE_START'

    $env:SDL_VIDEODRIVER = 'dummy'
    $env:SDL_AUDIODRIVER = 'dummy'

    $proc = Start-Process -FilePath $exe -WorkingDirectory $RepoRoot -PassThru -WindowStyle Hidden
    Start-Sleep -Seconds 5
    $proc.Refresh()

    if ($proc.HasExited) {
        throw "Smoke failed: executable exited early with code $($proc.ExitCode)."
    }

    Stop-Process -Id $proc.Id -Force
    Write-Host 'SMOKE_OK'
}

Write-Host 'BUILD_SCRIPT_DONE'
