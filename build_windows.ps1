# Build Ikari Warriors for the Mega Drive on Windows 10 / 11, natively (no WSL, no Docker, no compiler).
# Works with Windows PowerShell 5.1 (the one that comes with Windows 10) and with PowerShell 7.
#
#   powershell -ExecutionPolicy Bypass -File .\build_windows.ps1 [-Disk "YOUR_DISK.adf"] [-Arcade ikari.zip] [-Sega "Altered Beast (USA, Europe).zip"] [-Out ikari.md] [-MdPlus] [-Mame "C:\MAME\mame.exe"]
#
# What it does: finds the Python 3.9+ and Java JDK already installed; if one is missing, it shows the exact winget command and asks
# before running it. numpy, scipy and pillow come from your Python or a private .venv in this folder (also asked first). Builds the ROM and prints the
# file sizes and the ROM's MD5. Run it again any time; finished setup steps are skipped.
# Files you do not name are looked for in this folder and recognised by checksum, so with your files in this folder
# no options are needed. -ExecutionPolicy Bypass only lets this one script run on a default Windows; it changes nothing permanently.
param(
    [string]$Disk,
    [string]$Arcade,
    [string]$Sega,
    [string]$Out = 'ikari.md',
    [switch]$Unlimited,
    [switch]$MdPlus,
    [string]$Mame
)

# Native programs write progress to stderr; with 'Stop' Windows PowerShell 5.1 would treat that as an error. Check exit codes ourselves.
$ErrorActionPreference = 'Continue'
$here = $PSScriptRoot
if (-not $here) { $here = (Get-Location).Path }

function Fail([string]$msg) {
    Write-Host ''
    Write-Host ('ERROR: ' + $msg) -ForegroundColor Red
    exit 1
}

function Full([string]$p, [string]$what) {
    if (-not (Test-Path -LiteralPath $p)) { Fail ($what + ' not found: ' + $p) }
    return (Resolve-Path -LiteralPath $p).Path
}

function Refresh-Path {
    $m = [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $u = [Environment]::GetEnvironmentVariable('Path', 'User')
    $env:Path = $m + ';' + $u
}

function Test-Python([string]$exe, [string[]]$extra) {
    # Returns the real interpreter path if this program is a working Python 3.9 or newer, else $null.
    try {
        $r = & $exe @extra -c "import sys; print(sys.executable if sys.version_info >= (3, 9) else '')" 2>$null
    } catch { return $null }
    if ($LASTEXITCODE -eq 0 -and $r) {
        $p = ([string]($r | Select-Object -First 1)).Trim()
        if ($p -and (Test-Path -LiteralPath $p)) { return $p }
    }
    return $null
}

function Find-Python {
    # Every python / py on the PATH (not just the first: the Microsoft Store stub in WindowsApps often comes first and does not count),
    # then the usual install folders.
    $cands = @()
    foreach ($n in @('py', 'python', 'python3')) {
        foreach ($c in @(Get-Command $n -All -ErrorAction SilentlyContinue)) {
            if ($c.CommandType -ne 'Application') { continue }
            if ($c.Source -like '*\WindowsApps\*') { continue }
            $e = @(); if ($n -eq 'py') { $e = @('-3') }
            $cands += ,@($c.Source, $e)
        }
    }
    foreach ($root in @((Join-Path $env:LOCALAPPDATA 'Programs\Python'), $env:ProgramFiles, (Join-Path $env:LOCALAPPDATA 'Programs'))) {
        if (-not $root -or -not (Test-Path -LiteralPath $root)) { continue }
        foreach ($d in @(Get-ChildItem -LiteralPath $root -Directory -Filter 'Python3*' -ErrorAction SilentlyContinue | Sort-Object Name -Descending)) {
            $exe = Join-Path $d.FullName 'python.exe'
            if (Test-Path -LiteralPath $exe) { $cands += ,@($exe, @()) }
        }
    }
    foreach ($c in $cands) {
        $p = Test-Python $c[0] $c[1]
        if ($p) { return $p }
    }
    return $null
}

function Find-Javac {
    $c = Get-Command javac -ErrorAction SilentlyContinue
    if ($c) { return $c.Source }
    $roots = @($env:JAVA_HOME, (Join-Path $env:ProgramFiles 'Eclipse Adoptium'), (Join-Path $env:ProgramFiles 'Java'),
               (Join-Path $env:ProgramFiles 'Microsoft'), (Join-Path $env:ProgramFiles 'Zulu'), (Join-Path $env:ProgramFiles 'Amazon Corretto'))
    foreach ($r in $roots) {
        if (-not $r -or -not (Test-Path -LiteralPath $r)) { continue }
        $hit = Get-ChildItem -LiteralPath $r -Recurse -Depth 3 -Filter javac.exe -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($hit) { return $hit.FullName }
    }
    return $null
}

function Ask-Run([string]$what, [string]$cmd, [string]$url) {
    # Shows what is missing, the exact command that would install it and the official download page, then asks.
    # Nothing runs unless the answer is y; on no, the user can run the command (or use the link) and start this script again.
    Write-Host ''
    Write-Host ($what + ' is missing.')
    if ($url) { Write-Host ('  Download page: ' + $url) }
    if ($cmd) {
        Write-Host ('  Command:       ' + $cmd)
        $a = Read-Host 'Run this command now? [y/N]'
        if ($a -match '^[yY]') { return $true }
        Fail 'Nothing was installed. Run the command above yourself, or install from the download page, then run this script again.'
    }
    Fail 'Install it from the download page, then run this script again.'
}

function Winget-Cmd([string]$id) {
    if (Get-Command winget -ErrorAction SilentlyContinue) { return 'winget install -e --id ' + $id }
    return $null
}

# ---- the files you gave (made absolute before we change folder)
$diskP = $null; if ($Disk) { $diskP = Full $Disk 'disk image' }
$arcP = $null; if ($Arcade) { $arcP = Full $Arcade 'arcade file' }
$segP = $null; if ($Sega) { $segP = Full $Sega 'Sega ROM' }
if (-not (Test-Path -LiteralPath (Join-Path $here 'byo\build_ikari.py'))) { Fail 'byo\build_ikari.py is not next to this script: run it from the unzipped release folder.' }
if (-not (Test-Path -LiteralPath (Join-Path $here 'engine\ikari_engine.bin'))) { Fail 'engine\ikari_engine.bin is missing: the release folder is incomplete.' }
if ([System.IO.Path]::IsPathRooted($Out)) { $outP = $Out } else { $outP = Join-Path (Get-Location).Path $Out }
Set-Location -LiteralPath $here

# ---- Python
$py = Find-Python
if (-not $py) {
    if (Ask-Run 'Python 3.9 or newer' (Winget-Cmd 'Python.Python.3.12') 'https://www.python.org/downloads/') {
        & winget install -e --id Python.Python.3.12
        Refresh-Path; $py = Find-Python
    }
}
if (-not $py) { Fail 'Python 3.9 or newer was still not found. Open a new PowerShell window and run this script again.' }
Write-Host ('Python: ' + $py)

# ---- Java (a JDK: javac is needed to compile the tune tool wrapper)
$javac = Find-Javac
if (-not $javac) {
    if (Ask-Run 'A Java JDK (version 8 or newer)' (Winget-Cmd 'EclipseAdoptium.Temurin.21.JDK') 'https://adoptium.net/') {
        & winget install -e --id EclipseAdoptium.Temurin.21.JDK
        Refresh-Path; $javac = Find-Javac
    }
}
if (-not $javac) { Fail 'A Java JDK (javac) was still not found. Open a new PowerShell window and run this script again.' }
$env:Path = (Split-Path -Parent $javac) + ';' + $env:Path
Write-Host ('Java:   ' + $javac)

# ---- Python packages: your Python's own numpy, scipy and pillow if it has them, otherwise a private environment in .venv
& $py -c "import numpy, scipy, PIL" 2>$null
if ($LASTEXITCODE -eq 0) {
    $venvPy = $py
} else {
    $venvPy = Join-Path $here '.venv\Scripts\python.exe'
    $ok = $false
    if (Test-Path -LiteralPath $venvPy) { & $venvPy -c "import numpy, scipy, PIL" 2>$null; $ok = ($LASTEXITCODE -eq 0) }
    if (-not $ok) {
        Write-Host ''
        Write-Host 'numpy, scipy and pillow are missing. They are installed from PyPI into a .venv folder inside this folder, not into your system'
        Write-Host '(delete .venv to remove them). Commands, run in this folder:'
        Write-Host ('  & "' + $py + '" -m venv .venv')
        Write-Host '  .\.venv\Scripts\python.exe -m pip install -r requirements.txt'
        $a = Read-Host 'Run these commands now? [y/N]'
        if ($a -notmatch '^[yY]') { Fail 'Nothing was installed. Run the commands above yourself, then run this script again.' }
        if (-not (Test-Path -LiteralPath $venvPy)) {
            & $py -m venv (Join-Path $here '.venv')
            if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $venvPy)) { Fail 'could not make the Python environment (python -m venv failed).' }
        }
        & $venvPy -m pip install --disable-pip-version-check -r (Join-Path $here 'requirements.txt')
        if ($LASTEXITCODE -ne 0) { Fail 'pip could not install numpy, scipy and pillow (is the computer online?).' }
    }
}

# ---- build
$buildArgs = @((Join-Path $here 'byo\build_ikari.py'), '--out', $outP)
if ($diskP) { $buildArgs += $diskP }
if ($arcP) { $buildArgs += @('--arcade', $arcP) }
if ($segP) { $buildArgs += @('--sega', $segP) }
if ($Unlimited) { $buildArgs += '--unlimited' }
if ($MdPlus) {
    $mameExe = $null
    if ($Mame) { $mameExe = Full $Mame 'MAME' }
    else {
        $c = Get-Command mame -ErrorAction SilentlyContinue
        if ($c) { $mameExe = $c.Source }
        else {
            foreach ($d in @('C:\MAME\mame.exe', (Join-Path $env:ProgramFiles 'MAME\mame.exe'), (Join-Path $here 'mame\mame.exe'))) {
                if (Test-Path -LiteralPath $d) { $mameExe = $d; break }
            }
        }
    }
    if (-not $mameExe) {
        $mameDir = Join-Path $here 'mame'
        $cmd = Winget-Cmd 'MAMEdev.MAME'
        if ($cmd) { $cmd = $cmd + ' --location "' + $mameDir + '"' }   # MAME's package is a self-extracting download: say where it goes, or winget asks
        if (Ask-Run 'MAME (for -MdPlus; tested with 0.261 and 0.289)' $cmd 'https://www.mamedev.org/') {
            & winget install -e --id MAMEdev.MAME --location $mameDir
            if (Test-Path -LiteralPath (Join-Path $mameDir 'mame.exe')) { $mameExe = Join-Path $mameDir 'mame.exe' }
        }
    }
    if (-not $mameExe) { Fail 'MAME was still not found. If you unpacked it somewhere else, run this again with -Mame "C:\path\to\mame.exe".' }
    $buildArgs += @('--mdplus', '--mame', $mameExe)
}
Write-Host ''
$env:IKARI_WRAPPED = '1'
& $venvPy @buildArgs
if ($LASTEXITCODE -ne 0) { Fail 'the build failed (see the messages above).' }

# ---- result
Write-Host '---'
$dir = Split-Path -Parent $outP
$files = @(Get-Item -LiteralPath $outP)
$files += @(Get-ChildItem -Path (Join-Path $dir 'ikari_mdplus_0*.wav') -ErrorAction SilentlyContinue)
$files += @(Get-ChildItem -Path (Join-Path $dir (([System.IO.Path]::GetFileNameWithoutExtension($outP)) + '.cue')) -ErrorAction SilentlyContinue)
$files | Sort-Object Name | Select-Object Name, Length | Format-Table -AutoSize
$md5 = [System.Security.Cryptography.MD5]::Create()
$fs = [System.IO.File]::OpenRead($outP)
try { $hash = ([BitConverter]::ToString($md5.ComputeHash($fs))).Replace('-', '').ToLower() } finally { $fs.Close() }
Write-Host ('ROM MD5: ' + $hash)
Write-Host ('The folder ' + (Join-Path (Get-Location).Path 'ikari_work') + ' holds data extracted from your disk: do not publish it.')
