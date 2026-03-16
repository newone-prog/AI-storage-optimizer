[Setup]
; NOTE: The value of AppId uniquely identifies this application. Do not use the same AppId value in installers for other applications.
AppId={{C6B5F4A8-1234-4321-ABCD-1234567890AB}
AppName=Storage Optimizer
AppVersion=1.0.0
AppPublisher=Storage Optimizer Team
DefaultDirName={autopf}\Storage Optimizer
DefaultGroupName=Storage Optimizer
AllowNoIcons=yes
; Uncomment the following line if you have an .ico file for the setup wizard
; SetupIconFile=icon.ico
OutputDir=installer_build
OutputBaseFilename=StorageOptimizer_Setup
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
Source: "dist\StorageOptimizer\StorageOptimizer.exe"; DestDir: "{app}"; Flags: ignoreversion
; All other dependencies and folders built by PyInstaller
Source: "dist\StorageOptimizer\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Storage Optimizer"; Filename: "{app}\StorageOptimizer.exe"
Name: "{group}\{cm:UninstallProgram,Storage Optimizer}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Storage Optimizer"; Filename: "{app}\StorageOptimizer.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\StorageOptimizer.exe"; Description: "{cm:LaunchProgram,Storage Optimizer}"; Flags: nowait postinstall skipifsilent
