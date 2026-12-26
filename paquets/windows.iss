; Installeur Windows (Inno Setup 6) : par utilisateur, sans droits d'administrateur.
; ISCC /DVersion=x.y.z paquets\windows.iss
#ifndef Version
  #error Version manquante : ISCC /DVersion=x.y.z
#endif

[Setup]
AppId={{7D0E2C0B-5C0F-4E0B-9B55-6C1B0A6F2E41}
AppName=Psychiatre IA
AppVersion={#Version}
AppPublisher=Guillaume Piron (Untelec)
AppPublisherURL=https://github.com/guillaume-piron-dev/psychiatre_ia
VersionInfoVersion={#Version}
DefaultDirName={autopf}\Psychiatre IA
DefaultGroupName=Psychiatre IA
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
LicenseFile=..\LICENSE
SetupIconFile=icones\psychiatre_ia.ico
UninstallDisplayIcon={app}\psychiatre_ia.exe
OutputDir=..\sortie
OutputBaseFilename=psychiatre_ia-{#Version}-windows-x64-installeur
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "bureau"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[InstallDelete]
; une mise à jour ne doit pas laisser d'anciens modules
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\psychiatre_ia\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\Psychiatre IA"; Filename: "{app}\psychiatre_ia.exe"
Name: "{autodesktop}\Psychiatre IA"; Filename: "{app}\psychiatre_ia.exe"; Tasks: bureau

[Run]
Filename: "{app}\psychiatre_ia.exe"; Description: "{cm:LaunchProgram,Psychiatre IA}"; Flags: nowait postinstall skipifsilent
; Le dossier médical (%LOCALAPPDATA%\PsychiatreIA) est volontairement conservé à la désinstallation.
