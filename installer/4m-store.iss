; Inno Setup script. Build with:  ISCC /DAppVersion=2.0.0 installer\4m-store.iss
; Installs for the current user, so it needs no administrator password.
; The shop's data is in %LOCALAPPDATA%\4M Store and is never touched here.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6C0E3B0A-4C1D-4B8E-9E63-4D3A5B2F7C11}
AppName=4M Store
AppVersion={#AppVersion}
AppPublisher=Saad Khamis
AppPublisherURL=https://github.com/saad-khamis/clothing-store-pos
DefaultDirName={localappdata}\Programs\4M Store
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\4M Store.exe
OutputDir=..\dist
OutputBaseFilename=4M-Store-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Files]
Source: "..\dist\4M Store\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autodesktop}\4M Store"; Filename: "{app}\4M Store.exe"
Name: "{autoprograms}\4M Store"; Filename: "{app}\4M Store.exe"

[Run]
Filename: "{app}\4M Store.exe"; Description: "Open 4M Store"; Flags: nowait postinstall skipifsilent
