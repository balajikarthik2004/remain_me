#define AppName "Desktop Companion"
#ifndef AppVersion
#define AppVersion "1.1.0"
#endif

[Setup]
AppId={{DBEEE325-CA70-4EC5-B174-BF950E010D79}
AppName={#AppName}
AppVersion={#AppVersion}
VersionInfoVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
MinVersion=10.0
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
AppMutex=Local\DesktopCompanionSuite
CloseApplications=no
UninstallDisplayIcon={app}\{#AppName}.exe
SetupIconFile=..\assets\app_icon.ico
OutputDir=..\dist
OutputBaseFilename=DesktopCompanionSetup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "..\.build\dist\Desktop Companion\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\{#AppName}"; Filename: "{app}\{#AppName}.exe"; WorkingDir: "{app}"
Name: "{userdesktop}\{#AppName}"; Filename: "{app}\{#AppName}.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppName}.exe"; Description: "Launch Desktop Companion"; Flags: nowait postinstall skipifsilent
