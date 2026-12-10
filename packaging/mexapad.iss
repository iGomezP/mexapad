; Inno Setup script for MexaPad. Build the PyInstaller folder first, then:
;   iscc /DAppVersion=0.2.0 packaging\mexapad.iss
; Per-user install: no admin prompt, files in %LOCALAPPDATA%\Programs\MexaPad.

#ifndef AppVersion
  #error Pass the version: iscc /DAppVersion=x.y.z packaging\mexapad.iss
#endif

[Setup]
; Never change AppId: Windows uses it to find the installed copy to upgrade.
AppId={{6B0E8F3A-4C1D-4E7B-9A52-3F1C8D2E7A90}
AppName=MexaPad
AppVersion={#AppVersion}
AppPublisher=Zevaken
AppPublisherURL=https://zevaken.com/en/
DefaultDirName={localappdata}\Programs\MexaPad
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=MexaPad-{#AppVersion}-setup
SetupIconFile=..\mexapad\assets\mexapad.ico
UninstallDisplayIcon={app}\MexaPad.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Files]
Source: "..\dist\MexaPad\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
; The app id must match mexapad.resources.APP_USER_MODEL_ID: it lets toasts name MexaPad.
Name: "{userprograms}\MexaPad"; Filename: "{app}\MexaPad.exe"; AppUserModelID: "Zevaken.MexaPad"
Name: "{userdesktop}\MexaPad"; Filename: "{app}\MexaPad.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Run]
Filename: "{app}\MexaPad.exe"; Description: "Open MexaPad"; Flags: nowait postinstall skipifsilent
