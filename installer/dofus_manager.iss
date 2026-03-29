; Installateur Windows pour Dofus Retro Manager (Inno Setup 6+)
; 1) python -m PyInstaller dofus_manager.spec
; 2) Compiler ce script avec Inno Setup (ou scripts\build_release.bat)
; Mettre a jour MyAppVersion comme dans src/utils/constants.py (APP_VERSION)

#define MyAppName "Dofus Retro Manager"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "DofusManager"
#define MyAppExeName "DofusManager.exe"
[Setup]
; GUID fixe : ne pas changer entre versions (desinstalleur / maj Windows)
AppId={{F7A3B2E1-4C8D-4F0A-9E2B-1D6C8A5F3E70}}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
; Dossier de sortie du Setup.exe (relatif a ce fichier .iss)
OutputDir=..\releases
OutputBaseFilename=DofusManager_Setup_{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
DisableProgramGroupPage=no
UninstallDisplayIcon={app}\{#MyAppExeName}
#if FileExists("..\resources\icons\icon.ico")
SetupIconFile=..\resources\icons\icon.ico
#endif

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; Sortie PyInstaller (dossier complet obligatoire)
Source: "..\dist\DofusManager\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Lancer {#MyAppName}"; Flags: nowait postinstall skipifsilent
