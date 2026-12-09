#ifndef AppVersion
  #define AppVersion "0.1.0"
#endif

#define AppName "SnapTranslate"
#define AppExeName "SnapTranslate.exe"

[Setup]
AppId={{A0A0B0B1-4F77-4B45-9E91-8B1A57D90E11}}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=SnapTranslate
DefaultDirName={localappdata}\Programs\SnapTranslate
DefaultGroupName=SnapTranslate
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
OutputDir=..\dist\installer
OutputBaseFilename=SnapTranslate-Setup-{#AppVersion}-x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=assets\SnapTranslate.ico
UninstallDisplayIcon={app}\{#AppExeName}
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "chinesesimplified"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加快捷方式："; Flags: unchecked

[Files]
; The PyInstaller one-folder application and all collected runtime libraries.
Source: "..\dist\SnapTranslate\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

; Install the default 418M model into the same per-user data root used by
; QStandardPaths::AppLocalDataLocation. Preserve it when the app is uninstalled.
Source: "payload\models\translation\m2m100-418m-int8\*"; DestDir: "{localappdata}\SnapTranslate\SnapTranslate\models\translation\m2m100-418m-int8"; Flags: ignoreversion recursesubdirs createallsubdirs uninsneveruninstall

; Pre-seed the PaddleX model cache so the first OCR run needs no network.
; PaddleX treats an existing model directory as cached and skips every download.
; Inno Setup has no user-profile-root constant, and {userpf} is the user Program
; Files folder, so the path is resolved from USERPROFILE in [Code].
Source: "payload\models\ocr\PP-OCRv5_mobile_det\*"; DestDir: "{code:PaddleXModelDir}\PP-OCRv5_mobile_det"; Flags: ignoreversion recursesubdirs createallsubdirs uninsneveruninstall
Source: "payload\models\ocr\PP-OCRv5_mobile_rec\*"; DestDir: "{code:PaddleXModelDir}\PP-OCRv5_mobile_rec"; Flags: ignoreversion recursesubdirs createallsubdirs uninsneveruninstall

[Icons]
Name: "{autoprograms}\SnapTranslate"; Filename: "{app}\{#AppExeName}"; IconFilename: "{app}\{#AppExeName}"
Name: "{autodesktop}\SnapTranslate"; Filename: "{app}\{#AppExeName}"; IconFilename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "启动 SnapTranslate"; Flags: nowait postinstall skipifsilent

[Code]
function PaddleXModelDir(Param: String): String;
begin
  Result := GetEnv('USERPROFILE') + '\.paddlex\official_models';
end;
