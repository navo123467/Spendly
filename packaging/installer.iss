#define AppName "Spendly"
#define AppVersion "1.0.0"
#define AppPublisher "Spendly"
#define AppExeName "Spendly.exe"

[Setup]
AppId={{7A9DA7D2-634C-44E9-AF81-9B6F79A4B0E1}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={localappdata}\Programs\Spendly
DefaultGroupName={#AppName}
OutputBaseFilename=Spendly-Setup
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Files]
Source: "dist\Spendly.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Spendly"; Filename: "{app}\{#AppExeName}"
Name: "{autodesktop}\Spendly"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Additional icons:"

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Launch Spendly"; Flags: nowait postinstall skipifsilent
