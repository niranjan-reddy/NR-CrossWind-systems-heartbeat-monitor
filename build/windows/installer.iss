#define AppVersion "1.0.0"
#define AppVersionInfo "1.0.0.0"
#ifndef ProjectRoot
  #define ProjectRoot "..\.."
#endif
#ifndef SourceDir
  #define SourceDir "..\..\dist\PulseWatch"
#endif
#ifndef OutputDir
  #define OutputDir "{#ProjectRoot}\dist"
#endif

[Setup]
AppId={{E382B947-4E3A-4C3D-AB40-3D2D15130D91}
AppName=PulseWatch
AppVersion={#AppVersion}
AppVerName=PulseWatch {#AppVersion}
AppPublisher=PulseWatch
DefaultDirName={localappdata}\Programs\PulseWatch
DefaultGroupName=PulseWatch
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir={#OutputDir}
OutputBaseFilename=PulseWatch-Setup-v{#AppVersion}
SetupIconFile={#ProjectRoot}\build\windows\pulsewatch.ico
UninstallDisplayIcon={app}\PulseWatch.exe
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
VersionInfoVersion={#AppVersionInfo}
LicenseFile={#ProjectRoot}\LICENSE

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional options:"; Flags: unchecked
Name: "startup"; Description: "Start PulseWatch minimized when I sign in"; GroupDescription: "Additional options:"; Flags: unchecked

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\PulseWatch"; Filename: "{app}\PulseWatch.exe"
Name: "{autodesktop}\PulseWatch"; Filename: "{app}\PulseWatch.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "PulseWatch"; ValueData: """{app}\PulseWatch.exe"" --minimized"; Tasks: startup; Flags: uninsdeletevalue