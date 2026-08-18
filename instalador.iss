#define MyAppName "LBEn App"
#define MyAppVersion "1.0"
#define MyAppPublisher "e2 Energia Eficiente"
#define MyAppExeName "LBEn_App.exe"
#define MyAppIconFile "C:\Users\Luisa Hernandez\Downloads\favicon.ico"

[Setup]
AppId={{0455BD72-CA35-48A1-8A82-16C1106AC0A0}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\LBEn_App
UninstallDisplayIcon={app}\{#MyAppExeName}
SetupIconFile={#MyAppIconFile}
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes

; LICENCIA EULA
; Convierte el .docx a .rtf desde Word: Archivo -> Guardar como -> Formato RTF
LicenseFile=C:\Users\Luisa Hernandez\Downloads\Acuerdo_de_Licencia_de_Usuario_Final.rtf

OutputDir=C:\Users\Luisa Hernandez\Desktop
OutputBaseFilename=LBEn_App_Setup
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Messages]
LicenseLabel3=Por favor lea el siguiente Acuerdo de Licencia de Usuario Final. Debe aceptar los términos del acuerdo antes de continuar con la instalación.
LicenseAccepted=&Acepto el acuerdo
LicenseNotAccepted=&No acepto el acuerdo

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "C:\Users\Luisa Hernandez\Downloads\LBEn_APP_Resol016\dist\LBEn_App\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "C:\Users\Luisa Hernandez\Downloads\LBEn_APP_Resol016\dist\LBEn_App\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#MyAppIconFile}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\favicon.ico"
Name: "{autodesktop}\{#MyAppName}";  Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\favicon.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
