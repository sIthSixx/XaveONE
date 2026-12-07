; XaveONE - PS1 Save Bridge Tool: Windows installer (Inno Setup 6).
; Build after packaging\build.ps1 (it calls this with -Installer):
;   iscc /DAppVersion=0.7.0 packaging\installer.iss
;
; - Installs for the current user (no administrator prompt) in
;   %LOCALAPPDATA%\Programs\XaveONE, so updates are silent.
; - The automatic update runs it with /SILENT: it closes XaveONE, installs on
;   top and opens it again.
; - Settings, backups and the collection live in %APPDATA%\XaveONE and are
;   never removed by the uninstaller: saves are never lost.

#ifndef AppVersion
  #define AppVersion "dev"
#endif

[Setup]
AppId={{8E2B6C1F-5A4D-4F7B-9C3E-1D0A7B5E3C91}
AppName=XaveONE
AppVersion={#AppVersion}
AppVerName=XaveONE {#AppVersion}
AppPublisher=Cesar Neftali Urena
AppPublisherURL=https://github.com/sIthSixx/XaveONE
AppSupportURL=https://github.com/sIthSixx/XaveONE/issues
AppUpdatesURL=https://github.com/sIthSixx/XaveONE/releases
AppCopyright=Copyright (C) 2026 Cesar Neftali Urena
DefaultDirName={autopf}\XaveONE
DefaultGroupName=XaveONE
DisableProgramGroupPage=yes
DisableDirPage=auto
UninstallDisplayIcon={app}\XaveONE.exe
UninstallDisplayName=XaveONE - PS1 Save Bridge Tool
SetupIconFile=xaveone.ico
LicenseFile=..\LICENSE
OutputDir=..\Output
OutputBaseFilename=XaveONE_v{#AppVersion}_Installer
Compression=lzma2/max
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog commandline
CloseApplications=yes
RestartApplications=no
WizardStyle=modern
VersionInfoVersion={#AppVersion}
VersionInfoProductName=XaveONE - PS1 Save Bridge Tool

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\XaveONE\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; Libraries left over from an older version in the same folder
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{group}\XaveONE"; Filename: "{app}\XaveONE.exe"; AppUserModelID: "sIthSixx.XaveONE"
Name: "{autodesktop}\XaveONE"; Filename: "{app}\XaveONE.exe"; AppUserModelID: "sIthSixx.XaveONE"; Tasks: desktopicon

[Run]
Filename: "{app}\XaveONE.exe"; Description: "{cm:LaunchProgram,XaveONE}"; Flags: nowait postinstall skipifsilent
; After an automatic update (silent install) it opens again by itself
Filename: "{app}\XaveONE.exe"; Flags: nowait postinstall skipifnotsilent
