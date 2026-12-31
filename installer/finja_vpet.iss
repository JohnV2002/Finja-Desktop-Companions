; ======================================================================
;          Finja Desktop Companions
; ======================================================================
;   Project: Finja Desktop Companions
;   Module:  installer/finja_vpet.iss
;   Author:  J. Apps (JohnV2002 / Sodakiller1)
;   Version: 0.10.0
;   Description: Inno-Setup-Skript fuer Web- und Offline-Setup.
;   New in v0.9.0: Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.
;   Copyright (c) 2026 J. Apps -- Licensed under the MIT License
; ======================================================================

; Installer fuer die fertige Windows-Version (Inno Setup 6). Wird von build_exe.py gebaut, nie von Hand:
;   ISCC /DAppVersion=0.9.0 /DSourceDir=<dist\Finja Desktop Companions> /DModelsInclude=<erzeugt> [/DWebSetup] [/DWithStt] finja_vpet.iss
;
; - Installation pro Benutzer, ohne Adminrechte: %LOCALAPPDATA%\Programs\Finja Desktop Companions
; - Komponenten: Programm (immer), Stimme (abwaehlbar, ~1,5 GB),
;   Zuhoeren (abwaehlbar): klein = Whisper large-v3-turbo (~0,6 GB) ODER gross = Higgs-STT (~2,4 GB).
; - Web-Setup (/DWebSetup): klein; laedt die gewaehlten Modelle von Hugging Face (feste Version, SHA-256-Pruefung,
;   Liste in installer/models.json). Schon installierte, unveraenderte Modelle werden nicht neu geladen.
;   Offline-Setup: alle Modelle stecken in Setup-*.bin (Teile zu je ~2 GB).
; - Modell-Ordner waehlbar (eigene Seite nach den Komponenten, z. B. eine andere Platte; Standard {app}\models,
;   still: /MODELDIR=<pfad>). Der Pfad steht in {app}\models_location.txt (liest app_paths.models_dir). Wechselt
;   der Ordner bei einem Update, raeumt das Setup die Modelle im alten Ordner weg. Geloescht werden dort immer nur
;   die Modell-Dateien aus installer/models.json und danach leere Ordner -- nie fremde Dateien.
; - Deinstallieren loescht den Programmordner komplett (auch Stimme/Modelle) und fragt, ob Spielstand,
;   Einstellungen, gespeicherte API-Schluessel und Autostart auch weg sollen. Still (/SILENT) loescht es alles,
;   ausser mit /KEEPDATA.

#ifndef AppVersion
  #error AppVersion fehlt (/DAppVersion=...)
#endif
#ifndef SourceDir
  #error SourceDir fehlt (/DSourceDir=...)
#endif
#ifndef ModelsInclude
  #error ModelsInclude fehlt (von build_exe.py erzeugt)
#endif
#ifndef ModelsCode
  #error ModelsCode fehlt (von build_exe.py erzeugt)
#endif
#ifndef OutputDir
  #define OutputDir "."
#endif

#define AppName "Finja Desktop Companions"
#define AppPublisher "J. Apps"
#define AppExe "Finja Desktop Companions.exe"
#define DataDir "{localappdata}\J. Apps\Finja Desktop Companions"
#define ModelsLocationFile "models_location.txt"

[Setup]
AppId={{BCD2EA66-F1C8-45EA-A359-BA0528D5C33B}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL=https://jappshome.de
AppSupportURL=https://buymeacoffee.com/J.Apps
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir={#OutputDir}
UninstallDisplayIcon={app}\{#AppExe}
SetupIconFile={#SourceDir}\_internal\assets\finja_vpet.ico
Compression=lzma2/fast
SolidCompression=no
#ifdef WebSetup
OutputBaseFilename=Finja-Desktop-Companions-{#AppVersion}-Setup
DiskSpanning=no
#else
OutputBaseFilename=Finja-Desktop-Companions-{#AppVersion}-Setup-Offline
; Modelle sind zusammen ueber 4 GB: Setup-Offline.exe plus Setup-Offline-1.bin, -2.bin ... zu je ~2 GB
; (gut hochzuladen, passt auch auf FAT32-Sticks).
DiskSpanning=yes
DiskSliceSize=2000000000
#endif
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
de.CompMain=Programm (Pflicht)
en.CompMain=Program (required)
#ifdef WebSetup
de.CompTts=Stimme (Sprachausgabe, läuft lokal, lädt ca. 1,5 GB von Hugging Face)
en.CompTts=Voice (speech output, runs locally, downloads about 1.5 GB from Hugging Face)
de.CompStt=Zuhören (Spracheingabe über das Mikrofon, läuft lokal, Modell wird von Hugging Face geladen)
en.CompStt=Listening (speech input from the microphone, runs locally, model is downloaded from Hugging Face)
#else
de.CompTts=Stimme (Sprachausgabe, läuft lokal, ca. 1,5 GB)
en.CompTts=Voice (speech output, runs locally, about 1.5 GB)
de.CompStt=Zuhören (Spracheingabe über das Mikrofon, läuft lokal)
en.CompStt=Listening (speech input from the microphone, runs locally)
#endif
de.CompSttSmall=Klein und schnell: Whisper (ca. 0,6 GB, empfohlen)
en.CompSttSmall=Small and fast: Whisper (about 0.6 GB, recommended)
de.CompSttLarge=Groß und genauer: Higgs (ca. 2,4 GB, braucht eine stärkere Grafikkarte)
en.CompSttLarge=Large and more accurate: Higgs (about 2.4 GB, needs a stronger graphics card)
de.DownloadFailed=Der Download hat nicht geklappt:%n%1%n%nNochmal versuchen? Mit „Abbrechen“ kommst du zurück und kannst Stimme oder Zuhören abwählen.
en.DownloadFailed=The download did not work:%n%1%n%nTry again? "Cancel" takes you back, where you can deselect voice or listening.
de.CheckingModels=Prüfe schon installierte Modelle ...
en.CheckingModels=Checking models that are already installed ...
de.DeleteData=Auch Spielstand, Einstellungen, gespeicherte API-Schlüssel und den Autostart löschen?%n%nNein behält sie für eine spätere Installation.
en.DeleteData=Also delete save game, settings, stored API keys and autostart?%n%nNo keeps them for a later installation.
de.DesktopIcon=Verknüpfung auf dem Desktop
en.DesktopIcon=Desktop shortcut
de.ModelDirCaption=Speicherort für KI-Modelle
en.ModelDirCaption=Location for AI models
de.ModelDirDesc=Wo sollen Stimme und Zuhören ihre Modelle ablegen?
en.ModelDirDesc=Where should voice and listening keep their models?
de.ModelDirSub=Die Modelle sind groß (je nach Auswahl ca. 0,6 bis 4 GB). Du kannst sie auf eine andere Festplatte oder SSD legen, das Programm selbst bleibt im Installationsordner.%n%nWähle einen Ordner und klicke auf „Weiter“.
en.ModelDirSub=The models are large (about 0.6 to 4 GB, depending on your choice). You can put them on another hard drive or SSD; the program itself stays in the installation folder.%n%nChoose a folder and click "Next".
de.ModelDirMemo=Speicherort für KI-Modelle:
en.ModelDirMemo=Location for AI models:
de.ModelDirEmpty=Bitte einen Ordner für die KI-Modelle wählen.
en.ModelDirEmpty=Please choose a folder for the AI models.
de.ModelDirNotSaved=Der Speicherort der KI-Modelle konnte nicht gespeichert werden:%n%1%n%nStimme und Zuhören finden ihre Modelle dann nicht. Installiere bitte noch einmal.
en.ModelDirNotSaved=The location of the AI models could not be saved:%n%1%n%nVoice and listening will not find their models. Please run the installation again.

[Types]
#ifdef WithStt
Name: "full"; Description: "{cm:CompMain} + {cm:CompTts} + {cm:CompStt}"
#else
Name: "full"; Description: "{cm:CompMain} + {cm:CompTts}"
#endif
Name: "compact"; Description: "{cm:CompMain}"
Name: "custom"; Description: "Custom"; Flags: iscustom

[Components]
Name: "main"; Description: "{cm:CompMain}"; Types: full compact custom; Flags: fixed
Name: "tts"; Description: "{cm:CompTts}"; Types: full
#ifdef WithStt
Name: "stt"; Description: "{cm:CompStt}"; Types: full
Name: "stt\small"; Description: "{cm:CompSttSmall}"; Types: full; Flags: exclusive
Name: "stt\large"; Description: "{cm:CompSttLarge}"; Flags: exclusive
#endif

[Tasks]
Name: "desktopicon"; Description: "{cm:DesktopIcon}"; Flags: unchecked

[InstallDelete]
; Programm-Teile neben der exe kommen bei jeder Installation frisch (klein). Die grossen Modelle raeumt die
; erzeugte Liste einzeln weg, nur wenn ihre Komponente abgewaehlt ist, damit ein Update sie nicht neu laedt.
Type: filesandordirs; Name: "{app}\runtime"

[Files]
Source: "{#SourceDir}\{#AppExe}"; DestDir: "{app}"; Components: main; Flags: ignoreversion
Source: "{#SourceDir}\_internal\*"; DestDir: "{app}\_internal"; Components: main; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#SourceDir}\NOTICE.md"; DestDir: "{app}"; Components: main; Flags: ignoreversion
Source: "{#SourceDir}\licenses\*"; DestDir: "{app}\licenses"; Components: main; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#SourceDir}\runtime\tts\*"; DestDir: "{app}\runtime\tts"; Components: tts; Flags: ignoreversion recursesubdirs createallsubdirs
#ifdef WithStt
Source: "{#SourceDir}\runtime\stt\*"; DestDir: "{app}\runtime\stt"; Components: stt; Flags: ignoreversion recursesubdirs createallsubdirs
#endif

; Modelle: [Files]- und [InstallDelete]-Eintraege aus installer/models.json (von build_exe.py erzeugt), Ziel
; {code:ModelDir}\tts bzw. \stt.
#include ModelsInclude

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Alles, was im Programmordner nachtraeglich entstanden ist (z. B. __pycache__), geht mit.
Type: filesandordirs; Name: "{app}"

[Code]
const
  RunKey = 'Software\Microsoft\Windows\CurrentVersion\Run';
  KeyService = 'finja_vpet_keys';
  { Uninstall-Eintrag (AppId aus [Setup]; pro Benutzer, darum HKCU). Dort merkt sich das Setup den Modell-Ordner. }
  UninstallKey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{BCD2EA66-F1C8-45EA-A359-BA0528D5C33B}_is1';

function HasParam(const Name: String): Boolean;
var
  I: Integer;
begin
  Result := False;
  for I := 1 to ParamCount do
    if CompareText(ParamStr(I), Name) = 0 then
      Result := True;
end;

{ Komponente abgewaehlt -> ihr Modell beim Installieren loeschen (Check in den erzeugten [InstallDelete]-Zeilen). }
function ComponentOff(const Name: String): Boolean;
begin
  Result := not WizardIsComponentSelected(Name);
end;

var
  ModelDirPage: TInputDirWizardPage;
  ModelDirDefault: String;     // zuletzt vorgeschlagener Standard; unveraendert folgt er dem Installationsordner
#ifdef WebSetup
  DownloadPage: TDownloadWizardPage;
#endif

// Ordner der KI-Modelle (Unterordner tts, stt). Leer oder ohne Seite (still) = Programmordner\models.
function ModelDir(Param: String): String;
begin
  Result := '';
  if ModelDirPage <> nil then
    Result := Trim(ModelDirPage.Values[0]);
  if Result = '' then
    Result := ExpandConstant('{app}\models');
  Result := RemoveBackslashUnlessRoot(Result);
end;

function SameDir(const A, B: String): Boolean;
begin
  Result := CompareText(RemoveBackslashUnlessRoot(Trim(A)), RemoveBackslashUnlessRoot(Trim(B))) = 0;
end;

{ Liegt das Modell schon mit der richtigen Pruefsumme im Modell-Ordner (Update, Reparatur)? }
function ModelInstalled(const RelPath, Sha256: String): Boolean;
var
  Path: String;
begin
  Path := AddBackslash(ModelDir('')) + RelPath;
  Result := False;
  if FileExists(Path) then
    try
      Result := CompareText(GetSHA256OfFile(Path), Sha256) = 0;
    except
      Result := False;
    end;
end;

{ Erzeugt aus installer/models.json: DeleteModelFiles(Dir) und (Web-Setup) AddModelDownloads(Page). }
#include ModelsCode

function AnyModelComponent: Boolean;
begin
  Result := WizardIsComponentSelected('tts');
#ifdef WithStt
  Result := Result or WizardIsComponentSelected('stt');
#endif
end;

procedure InitializeWizard;
begin
  ModelDirPage := CreateInputDirPage(wpSelectComponents, CustomMessage('ModelDirCaption'),
    CustomMessage('ModelDirDesc'), CustomMessage('ModelDirSub'), False, '');
  ModelDirPage.Add('');
  ModelDirPage.Values[0] := ExpandConstant('{param:MODELDIR|}');
  if ModelDirPage.Values[0] = '' then
    ModelDirPage.Values[0] := GetPreviousData('ModelDir', '');
#ifdef WebSetup
  DownloadPage := CreateDownloadPage(SetupMessage(msgWizardPreparing), SetupMessage(msgPreparingDesc), nil);
  DownloadPage.ShowBaseNameInsteadOfUrl := True;
#endif
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := (PageID = ModelDirPage.ID) and not AnyModelComponent;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID <> ModelDirPage.ID then
    exit;
  { Standard neben dem Programm vorschlagen; folgt einem geaenderten Installationsordner, solange unveraendert. }
  if (ModelDirPage.Values[0] = '') or SameDir(ModelDirPage.Values[0], ModelDirDefault) then
  begin
    ModelDirDefault := ExpandConstant('{app}\models');
    ModelDirPage.Values[0] := ModelDirDefault;
  end;
end;

// Zusammenfassung vor dem Installieren: wie Inno sie baut, plus der Modell-Ordner nach dem Ziel-Ordner.
function UpdateReadyMemo(Space, NewLine, MemoUserInfoInfo, MemoDirInfo, MemoTypeInfo, MemoComponentsInfo,
  MemoGroupInfo, MemoTasksInfo: String): String;
begin
  Result := '';
  if MemoUserInfoInfo <> '' then Result := Result + MemoUserInfoInfo + NewLine + NewLine;
  if MemoDirInfo <> '' then Result := Result + MemoDirInfo + NewLine + NewLine;
  if AnyModelComponent then
    Result := Result + CustomMessage('ModelDirMemo') + NewLine + Space + ModelDir('') + NewLine + NewLine;
  if MemoTypeInfo <> '' then Result := Result + MemoTypeInfo + NewLine + NewLine;
  if MemoComponentsInfo <> '' then Result := Result + MemoComponentsInfo + NewLine + NewLine;
  if MemoGroupInfo <> '' then Result := Result + MemoGroupInfo + NewLine + NewLine;
  if MemoTasksInfo <> '' then Result := Result + MemoTasksInfo + NewLine + NewLine;
end;

procedure RegisterPreviousData(PreviousDataKey: Integer);
begin
  SetPreviousData(PreviousDataKey, 'ModelDir', ModelDir(''));
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Lines: TArrayOfString;
  OldDir: String;
begin
  if CurStep <> ssPostInstall then
    exit;
  SetArrayLength(Lines, 1);
  Lines[0] := ModelDir('');
  if not SaveStringsToUTF8FileWithoutBOM(ExpandConstant('{app}\{#ModelsLocationFile}'), Lines, False) then
    SuppressibleMsgBox(FmtMessage(CustomMessage('ModelDirNotSaved'), [ExpandConstant('{app}\{#ModelsLocationFile}')]),
                       mbError, MB_OK, IDOK);
  { Ordner gewechselt (Update): die Modelle im alten Ordner wegraeumen, nur unsere Dateien. }
  OldDir := GetPreviousData('ModelDir', ExpandConstant('{app}\models'));
  if not SameDir(OldDir, ModelDir('')) then
    DeleteModelFiles(OldDir);
end;

function NextButtonClick(CurPageID: Integer): Boolean;
#ifdef WebSetup
var
  Done: Boolean;
#endif
begin
  Result := True;
  if (CurPageID = ModelDirPage.ID) and (Trim(ModelDirPage.Values[0]) = '') then
  begin
    MsgBox(CustomMessage('ModelDirEmpty'), mbError, MB_OK);
    Result := False;
    exit;
  end;
#ifdef WebSetup
  if CurPageID <> wpReady then
    exit;
  DownloadPage.Clear;
  DownloadPage.SetText(CustomMessage('CheckingModels'), '');
  DownloadPage.Show;
  try
    if AddModelDownloads(DownloadPage) = 0 then
      exit;
    Done := False;
    repeat
      try
        DownloadPage.Download;   // laedt in den Temp-Ordner und prueft die SHA-256 jeder Datei
        Done := True;
      except
        if DownloadPage.AbortedByUser then begin
          Result := False;
          Done := True;
        end else if SuppressibleMsgBox(FmtMessage(CustomMessage('DownloadFailed'), [
                      DownloadPage.LastBaseNameOrUrl + ': ' + GetExceptionMessage]),
                      mbError, MB_RETRYCANCEL, IDCANCEL) = IDCANCEL then begin
          Result := False;
          Done := True;
        end;
      end;
    until Done;
  finally
    DownloadPage.Hide;
  end;
#endif
end;

procedure DeleteCredential(const Target: String);
var
  Code: Integer;
begin
  Exec(ExpandConstant('{sys}\cmdkey.exe'), '/delete:' + Target, '', SW_HIDE, ewWaitUntilTerminated, Code);
end;

procedure DeleteStoredKey(const Name: String);
begin
  { keyring (WinVaultKeyring) speichert unter dem Dienstnamen und aeltere Eintraege als "<Name>@<Dienst>" }
  DeleteCredential(KeyService);
  DeleteCredential(Name + '@' + KeyService);
end;

{ Gewaehlter Modell-Ordner dieser Installation (Setup-Merker im Uninstall-Eintrag), sonst leer. }
function InstalledModelDir: String;
begin
  Result := '';
  if not RegQueryStringValue(HKEY_CURRENT_USER, UninstallKey, 'Inno Setup CodeFile: ModelDir', Result) then
    Result := '';
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Dir: String;
begin
  if CurUninstallStep = usUninstall then
  begin
    { Modelle ausserhalb des Programmordners: nur unsere Dateien und leere Ordner loeschen. Im Programmordner
      erledigt das [UninstallDelete]. }
    Dir := InstalledModelDir;
    if (Dir <> '') and not SameDir(Dir, ExpandConstant('{app}\models')) then
      DeleteModelFiles(Dir);
    exit;
  end;
  if (CurUninstallStep <> usPostUninstall) or HasParam('/KEEPDATA') then
    exit;
  if UninstallSilent or
     (MsgBox(ExpandConstant('{cm:DeleteData}'), mbConfirmation, MB_YESNO or MB_DEFBUTTON1) = IDYES) then
  begin
    DelTree(ExpandConstant('{#DataDir}'), True, True, True);
    RemoveDir(ExpandConstant('{localappdata}\J. Apps'));   { nur, wenn sonst nichts von J. Apps drin ist }
    RegDeleteValue(HKEY_CURRENT_USER, RunKey, '{#AppName}');
    DeleteStoredKey('OPENROUTER_API_KEY');
  end;
end;
