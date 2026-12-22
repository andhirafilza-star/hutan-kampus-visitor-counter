; Inno Setup - jalankan SETELAH build_exe.bat
[Setup]
AppName=Hutan Kampus Visitor Counter
AppVersion=1.0
DefaultDirName={autopf}\HutanKampusVisitor
DefaultGroupName=Hutan Kampus Visitor Counter
OutputBaseFilename=HutanKampusVisitor_Setup
PrivilegesRequired=lowest
Compression=lzma2
SolidCompression=yes

[Files]
Source: "dist\HutanKampusVisitor\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Hutan Kampus Visitor Counter"; Filename: "{app}\HutanKampusVisitor.exe"
Name: "{autodesktop}\Hutan Kampus Visitor Counter"; Filename: "{app}\HutanKampusVisitor.exe"

[Run]
Filename: "{app}\HutanKampusVisitor.exe"; Description: "Jalankan aplikasi"; Flags: nowait postinstall skipifsilent
