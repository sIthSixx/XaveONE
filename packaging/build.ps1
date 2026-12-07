# XaveONE - PS1 Save Bridge Tool: build XaveONE.exe with PyInstaller (Windows).
#
# From the repository folder, with the virtual environment ready:
#   .\.venv\Scripts\python -m pip install -e ".[gui]" pyinstaller pillow
#   .\packaging\build.ps1
# Optional: -Installer also builds the Inno Setup installer and the portable zip.
#
# The version comes from src/xaveone/__init__.py (__version__).
# Result: dist\XaveONE\XaveONE.exe (+ Output\ and the zip with -Installer).
param([switch]$Installer, [string]$Python = '')

$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root
if (-not $Python) {
    $Python = if (Test-Path '.venv\Scripts\python.exe') { '.venv\Scripts\python.exe' } else { 'python' }
}

$m = Select-String -Path 'src\xaveone\__init__.py' -Pattern '^__version__ = "(.+)"'
if (-not $m) { throw 'No encontre __version__ en src\xaveone\__init__.py' }
$Version = $m.Matches[0].Groups[1].Value
$nums = @($Version -split '[^0-9]+' | Where-Object { $_ -ne '' } | Select-Object -First 4)
while ($nums.Count -lt 4) { $nums += '0' }
$tuple = $nums -join ', '
Write-Host "XaveONE $Version"

# Details Windows shows in Properties > Details of the .exe
$versionInfo = @"
VSVersionInfo(
  ffi=FixedFileInfo(filevers=($tuple), prodvers=($tuple), mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'Cesar Neftali Urena'),
      StringStruct('FileDescription', 'XaveONE - PS1 Save Bridge Tool'),
      StringStruct('FileVersion', '$Version'),
      StringStruct('InternalName', 'XaveONE'),
      StringStruct('LegalCopyright', 'Copyright (C) 2026 Cesar Neftali Urena - GPL-3.0-or-later'),
      StringStruct('OriginalFilename', 'XaveONE.exe'),
      StringStruct('ProductName', 'XaveONE - PS1 Save Bridge Tool'),
      StringStruct('ProductVersion', '$Version')])]),
    VarFileInfo([VarStruct('Translation', [0x0409, 1200])])
  ]
)
"@
New-Item -ItemType Directory -Force build | Out-Null
[IO.File]::WriteAllText((Join-Path $root 'build\version_info.txt'), $versionInfo, (New-Object Text.UTF8Encoding($false)))

# PyInstaller writes its log to stderr; check $LASTEXITCODE instead of stopping on it.
$ErrorActionPreference = 'Continue'
& $Python packaging\make_icon.py
if ($LASTEXITCODE -ne 0) { throw 'No se pudo crear el icono' }

& $Python -m PyInstaller packaging\launcher.py `
    --name XaveONE --windowed --onedir --noconfirm --clean `
    --icon packaging\xaveone.ico `
    --version-file build\version_info.txt `
    --paths src `
    --collect-submodules xaveone `
    --add-data "src\xaveone\gui\resources;xaveone\gui\resources" `
    --exclude-module tkinter `
    --exclude-module PySide6.QtQml --exclude-module PySide6.QtQuick `
    --exclude-module PySide6.QtPdf --exclude-module PySide6.QtOpenGL `
    --exclude-module PySide6.QtQuickWidgets --exclude-module PySide6.QtOpenGLWidgets
if ($LASTEXITCODE -ne 0) { throw "PyInstaller fallo (codigo $LASTEXITCODE)" }
$ErrorActionPreference = 'Stop'

# Trim what XaveONE never uses: software OpenGL, QML/Quick/PDF and Qt's
# translations other than qtbase in Spanish (the self-test below checks it).
$qt = 'dist\XaveONE\_internal\PySide6'
foreach ($f in 'opengl32sw.dll', 'Qt6Quick.dll', 'Qt6Qml.dll', 'Qt6QmlModels.dll', 'Qt6QmlMeta.dll',
               'Qt6QmlWorkerScript.dll', 'Qt6Pdf.dll', 'Qt6VirtualKeyboard.dll') {
    Remove-Item (Join-Path $qt $f) -ErrorAction SilentlyContinue
}
Get-ChildItem (Join-Path $qt 'translations') -File -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -notmatch '^qtbase_es' } | Remove-Item
Get-ChildItem (Join-Path $qt 'plugins') -Directory -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -notin 'platforms', 'imageformats', 'iconengines', 'styles', 'tls', 'networkinformation' } |
    Remove-Item -Recurse

Copy-Item LICENSE dist\XaveONE\LICENSE.txt
Copy-Item README.md dist\XaveONE\README.md

# Quick self-test: the window opens, loads everything and closes by itself.
$env:XAVEONE_SELFTEST = '1'
$p = Start-Process 'dist\XaveONE\XaveONE.exe' -PassThru
if (-not $p.WaitForExit(60000)) { $p.Kill(); throw 'XaveONE.exe no se cerro solo en la prueba' }
Remove-Item Env:\XAVEONE_SELFTEST
if ($p.ExitCode -ne 0) { throw "La prueba de XaveONE.exe fallo (codigo $($p.ExitCode))" }
Write-Host 'Prueba del .exe: OK'

if ($Installer) {
    $iscc = (Get-Command iscc -ErrorAction SilentlyContinue).Source
    foreach ($c in "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
                   "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 7\ISCC.exe",
                   "${env:ProgramFiles(x86)}\Inno Setup 7\ISCC.exe", "$env:LOCALAPPDATA\Programs\Inno Setup 7\ISCC.exe") {
        if (-not $iscc -and (Test-Path $c)) { $iscc = $c }
    }
    if (-not $iscc) { throw 'No encontre Inno Setup (ISCC.exe)' }
    & $iscc "/DAppVersion=$Version" packaging\installer.iss
    if ($LASTEXITCODE -ne 0) { throw 'Inno Setup fallo' }
    $zip = "Output\XaveONE_v${Version}_Portable.zip"
    if (Test-Path $zip) { Remove-Item $zip }
    # The portable copy keeps its data next to the .exe (see "portable.txt").
    Set-Content -Path 'dist\XaveONE\portable.txt' -Encoding ascii -Value 'XaveONE portable: settings, backups and collection are kept in the "XaveONE-data" folder next to XaveONE.exe.'
    Compress-Archive -Path 'dist\XaveONE' -DestinationPath $zip
    Remove-Item 'dist\XaveONE\portable.txt'
    Get-ChildItem Output | Select-Object Name, @{n='MB'; e={[math]::Round($_.Length / 1MB, 1)}} | Format-Table -AutoSize
}
