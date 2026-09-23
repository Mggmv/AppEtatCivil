[Setup]
; Informations générales de l'application
AppName=AppEtatCivil
AppVersion=1.0
AppPublisher=MGG Consulting
DefaultDirName={autopf}\AppEtatCivil
DefaultGroupName=AppEtatCivil
; Dossier où sera généré l'installateur et son nom
OutputDir=.\Installateur
OutputBaseFilename=Installation_AppEtatCivil_v1
Compression=lzma
SolidCompression=yes
PrivilegesRequired=admin

[Tasks]
Name: "desktopicon"; Description: "Créer un raccourci sur le bureau"; GroupDescription: "Icônes supplémentaires :"

[Files]
; IMPORTANT : Vérifiez que ce chemin pointe bien vers le dossier "run" créé par PyInstaller dans "dist"
Source: "dist\run\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
; Crée les raccourcis dans le menu Démarrer et sur le Bureau
Name: "{group}\AppEtatCivil"; Filename: "{app}\run.exe"
Name: "{autodesktop}\AppEtatCivil"; Filename: "{app}\run.exe"; Tasks: desktopicon

[Run]
; Propose de lancer l'application à la fin de l'installation
Filename: "{app}\run.exe"; Description: "Lancer AppEtatCivil"; Flags: nowait postinstall skipifsilent
