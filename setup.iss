[Setup]
; NOTE: The value of AppId uniquely identifies this application. Do not use the same AppId value in installers for other applications.
AppId={{C6B5F4A8-1234-4321-ABCD-1234567890AB}
AppName=AI Storage Optimizer
AppVersion=1.0.0
AppPublisher=AI Storage Optimizer Team
DefaultDirName={autopf}\AI Storage Optimizer
DefaultGroupName=AI Storage Optimizer
AllowNoIcons=yes
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\AIStorageOptimizer.exe
OutputDir=installer_build
OutputBaseFilename=AIStorageOptimizer_Setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; Since the app requires Admin privileges (from your spec file), the installer should too
PrivilegesRequired=admin

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; The main executable
Source: "dist\AIStorageOptimizer\AIStorageOptimizer.exe"; DestDir: "{app}"; Flags: ignoreversion
; All other dependencies and folders built by PyInstaller
Source: "dist\AIStorageOptimizer\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\AI Storage Optimizer"; Filename: "{app}\AIStorageOptimizer.exe"; IconFilename: "{app}\AIStorageOptimizer.exe"
Name: "{group}\{cm:UninstallProgram,AI Storage Optimizer}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\AI Storage Optimizer"; Filename: "{app}\AIStorageOptimizer.exe"; IconFilename: "{app}\AIStorageOptimizer.exe"; Tasks: desktopicon

[Registry]
; Set the application to always run as administrator via Windows compatibility flags
Root: HKLM; Subkey: "SOFTWARE\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers"; ValueType: string; ValueName: "{app}\AIStorageOptimizer.exe"; ValueData: "RUNASADMIN"; Flags: uninsdeletevalue

[Run]
Filename: "{app}\AIStorageOptimizer.exe"; Description: "{cm:LaunchProgram,AI Storage Optimizer}"; Flags: nowait postinstall skipifsilent shellexec runascurrentuser
