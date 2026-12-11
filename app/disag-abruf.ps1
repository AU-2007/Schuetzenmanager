<#
  Schützenmanager -> DISAG-Laptop
  Holt die Startlisten (Standbelegung) kommender Heimwettkämpfe aus der App und legt sie als CSV in einen Ordner
  (Standard C:\DISAG-Import). In OpticScore-Server dann: Import von Wettkampfdaten -> Datei -> Konfiguration -> Start.

  Einrichten:     powershell -ExecutionPolicy Bypass -File .\disag-abruf.ps1 -Einrichten
  Einstellungen:  powershell -ExecutionPolicy Bypass -File "$env:LOCALAPPDATA\Schuetzenmanager\disag-abruf.ps1" -Einstellungen
  Sofort holen:   powershell -ExecutionPolicy Bypass -File "$env:LOCALAPPDATA\Schuetzenmanager\disag-abruf.ps1" -Anzeigen
  Entfernen:      powershell -ExecutionPolicy Bypass -File "$env:LOCALAPPDATA\Schuetzenmanager\disag-abruf.ps1" -Entfernen

  Einstellungen (werden beim Einrichten abgefragt, Enter übernimmt den Vorschlag; ohne Fragen auch als Parameter):
    -Ziel C:\Ordner         wohin die CSV-Dateien kommen
    -Modus intervall        bei der Anmeldung und danach alle N Minuten (Standard)
           anmeldung        nur einmal nach der Windows-Anmeldung
           manuell          nie von selbst, nur über die Desktop-Verknüpfung oder -Anzeigen
    -Minuten 2              Abstand im Modus intervall (1 bis 1440)
    -Aufraeumen ja|nein     Startlisten löschen, die die App nicht mehr liefert (vorbei oder gelöscht)
    -Verknuepfung ja|nein   Desktop-Verknüpfung „DISAG-Startlisten holen“

  Das Programm lädt nur CSV-Dateien herunter und führt nichts davon aus. Der Geräteschlüssel liegt mit
  Windows-Verschlüsselung (DPAPI) gespeichert und ist nur für diesen Windows-Benutzer lesbar.
#>
param(
    [switch]$Einrichten, [switch]$Einstellungen, [switch]$Entfernen, [switch]$Anzeigen,
    [string]$Ziel, [ValidateSet('intervall', 'anmeldung', 'manuell')][string]$Modus, [int]$Minuten,
    [ValidateSet('ja', 'nein')][string]$Aufraeumen, [ValidateSet('ja', 'nein')][string]$Verknuepfung
)

$ErrorActionPreference = 'Stop'
$Server = '__SERVER__'
$Ordner = Join-Path $env:LOCALAPPDATA 'Schuetzenmanager'
$Programm = Join-Path $Ordner 'disag-abruf.ps1'
$SchluesselDatei = Join-Path $Ordner 'schluessel.dat'
$EinstDatei = Join-Path $Ordner 'einstellungen.json'
$LogDatei = Join-Path $Ordner 'abruf.log'
$Aufgabe = 'Schuetzenmanager DISAG-Abruf'
$LinkDatei = Join-Path ([Environment]::GetFolderPath('Desktop')) 'DISAG-Startlisten holen.lnk'
$NamensMuster = '^\d{4}-\d{2}-\d{2} [\w .,()+-]{1,120}\.csv$'
$Standard = [ordered]@{ Ziel = 'C:\DISAG-Import'; Modus = 'intervall'; Minuten = 2; Aufraeumen = $true; Verknuepfung = $true }

[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

function Log([string]$Text) {
    New-Item -ItemType Directory -Force -Path $Ordner | Out-Null
    $zeile = "{0:yyyy-MM-dd HH:mm:ss}  {1}" -f (Get-Date), $Text
    Add-Content -Path $LogDatei -Value $zeile -Encoding UTF8
    if ((Get-Item $LogDatei).Length -gt 512KB) {          # Protokoll klein halten
        $rest = Get-Content $LogDatei -Tail 500
        Set-Content -Path $LogDatei -Value $rest -Encoding UTF8
    }
    if ($Anzeigen) { Write-Host $Text }
}

# Der Schlüssel darf nur verschlüsselt übertragen werden: https, oder http nur im eigenen Netz
function Pruefe-Server {
    if ($Server -like '*__SERVER*') { throw 'Bitte das Programm aus der App herunterladen (App-Konfiguration -> DISAG-Laptop).' }
    $u = [Uri]$Server
    if ($u.Scheme -eq 'https') { return }
    $h = $u.Host
    if ($u.Scheme -eq 'http' -and ($h -eq 'localhost' -or $h -match '^((127|10)(\.\d{1,3}){3}|192\.168(\.\d{1,3}){2}|172\.(1[6-9]|2\d|3[01])(\.\d{1,3}){2})$')) { return }
    throw "Unsichere Adresse $Server. Der Schlüssel wird nur über https:// geschickt (http nur im eigenen Netz). In der App die öffentliche Adresse auf https:// stellen und das Programm neu herunterladen."
}

function Lade-Einstellungen {
    $e = [ordered]@{}
    foreach ($k in $Standard.Keys) { $e[$k] = $Standard[$k] }
    if (Test-Path -LiteralPath $EinstDatei) {
        try {
            $j = Get-Content -LiteralPath $EinstDatei -Raw -Encoding UTF8 | ConvertFrom-Json
            foreach ($k in $Standard.Keys) { if ($null -ne $j.$k) { $e[$k] = $j.$k } }
        } catch { Log "Einstellungen unlesbar, nehme Standardwerte: $($_.Exception.Message)" }
    }
    return $e
}

function Pruefe-Einstellungen($e) {
    if (-not [IO.Path]::IsPathRooted([string]$e.Ziel) -or ([string]$e.Ziel).Length -lt 4) { throw "Ordner bitte vollständig angeben, z. B. C:\DISAG-Import (nicht $($e.Ziel))." }
    if (@('intervall', 'anmeldung', 'manuell') -notcontains $e.Modus) { throw "Unbekannter Modus: $($e.Modus)" }
    $m = 0
    if (-not [int]::TryParse([string]$e.Minuten, [ref]$m) -or $m -lt 1 -or $m -gt 1440) { throw 'Minuten bitte zwischen 1 und 1440.' }
    $e.Minuten = $m
    $e.Aufraeumen = [bool]$e.Aufraeumen
    $e.Verknuepfung = [bool]$e.Verknuepfung
}

function Frage([string]$Text, $Vorschlag) {
    $a = Read-Host -Prompt "$Text [$Vorschlag]"
    if ([string]::IsNullOrWhiteSpace($a)) { return $Vorschlag }
    return $a.Trim()
}

function JaNein([string]$Text, [bool]$Vorschlag) {
    $v = 'j'; if (-not $Vorschlag) { $v = 'n' }
    while ($true) {
        $a = (Frage "$Text (j/n)" $v).ToLower()
        if ($a -in @('j', 'ja', 'y')) { return $true }
        if ($a -in @('n', 'nein')) { return $false }
    }
}

# Parameter vor Fragen; ohne Parameter wird gefragt
function Frage-Einstellungen($e) {
    if ($Ziel) { $e.Ziel = $Ziel } else { $e.Ziel = Frage 'Ordner für die Startlisten' $e.Ziel }
    if ($Modus) { $e.Modus = $Modus } else {
        Write-Host '  1 = bei der Anmeldung und danach regelmäßig'
        Write-Host '  2 = nur einmal nach der Windows-Anmeldung'
        Write-Host '  3 = nur von Hand (Desktop-Verknüpfung)'
        $nr = @{ 'intervall' = '1'; 'anmeldung' = '2'; 'manuell' = '3' }[$e.Modus]
        while ($true) {
            $a = Frage 'Wann abrufen? 1, 2 oder 3' $nr
            $neu = @{ '1' = 'intervall'; '2' = 'anmeldung'; '3' = 'manuell' }[$a]
            if ($neu) { $e.Modus = $neu; break }
        }
    }
    if ($e.Modus -eq 'intervall') {
        if ($Minuten) { $e.Minuten = $Minuten } else { $e.Minuten = Frage 'Alle wie viele Minuten (1 bis 1440)' $e.Minuten }
    }
    if ($Aufraeumen) { $e.Aufraeumen = ($Aufraeumen -eq 'ja') } else { $e.Aufraeumen = JaNein 'Alte Startlisten automatisch löschen' $e.Aufraeumen }
    if ($Verknuepfung) { $e.Verknuepfung = ($Verknuepfung -eq 'ja') } else {
        $e.Verknuepfung = JaNein 'Desktop-Verknüpfung „DISAG-Startlisten holen“ anlegen' ($e.Verknuepfung -or $e.Modus -eq 'manuell')
    }
    Pruefe-Einstellungen $e
    New-Item -ItemType Directory -Force -Path $Ordner | Out-Null
    [pscustomobject]$e | ConvertTo-Json | Set-Content -LiteralPath $EinstDatei -Encoding UTF8
}

function Aufgabe-Anlegen($e) {
    Unregister-ScheduledTask -TaskName $Aufgabe -Confirm:$false -ErrorAction SilentlyContinue
    if ($e.Modus -ne 'manuell') {
        $aktion = New-ScheduledTaskAction -Execute 'powershell.exe' `
            -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$Programm`""
        $anmeldung = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
        $anmeldung.Delay = 'PT1M'                              # Netz nach der Anmeldung kurz hochkommen lassen
        $ausloeser = @($anmeldung)
        if ($e.Modus -eq 'intervall') {
            $ausloeser += New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) `
                -RepetitionInterval (New-TimeSpan -Minutes $e.Minuten) -RepetitionDuration (New-TimeSpan -Days 3650)
        }
        $einst = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 10)
        Register-ScheduledTask -TaskName $Aufgabe -Action $aktion -Trigger $ausloeser -Settings $einst -Force | Out-Null
    }
    if (Test-Path -LiteralPath $LinkDatei) { Remove-Item -LiteralPath $LinkDatei -Force }
    if ($e.Verknuepfung) {
        $sh = New-Object -ComObject WScript.Shell
        $l = $sh.CreateShortcut($LinkDatei)
        $l.TargetPath = 'powershell.exe'
        $l.Arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$Programm`" -Anzeigen"
        $l.WorkingDirectory = $Ordner
        $l.Description = 'Startlisten aus dem Schützenmanager holen'
        $l.Save()
    }
}

function Beschreibung($e) {
    $wann = @{ 'intervall' = "bei der Anmeldung und danach alle $($e.Minuten) Minuten"; 'anmeldung' = 'einmal nach der Windows-Anmeldung'; 'manuell' = 'nur von Hand' }[$e.Modus]
    $auf = 'alte Startlisten werden gelöscht'; if (-not $e.Aufraeumen) { $auf = 'alte Startlisten bleiben liegen' }
    return "Abruf $wann nach $($e.Ziel), $auf."
}

function Schluessel {
    $sicher = Get-Content $SchluesselDatei | ConvertTo-SecureString
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sicher)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
}

function Abruf($e) {
    Pruefe-Server
    $kopf = @{ Authorization = "Bearer $(Schluessel)" }
    $liste = Invoke-RestMethod -Uri "$Server/disag/abruf" -Headers $kopf -UseBasicParsing -TimeoutSec 30 -MaximumRedirection 0
    New-Item -ItemType Directory -Force -Path $e.Ziel | Out-Null
    $aktuell = @()
    $neu = 0
    foreach ($f in $liste.files) {
        $name = [string]$f.name
        if ($name -notmatch $NamensMuster -or $name.Contains('..')) { Log "Übersprungen (ungültiger Name): $name"; continue }
        $id = [int]$f.id
        $pfad = Join-Path $e.Ziel $name
        $aktuell += $name
        $alt = ''
        if (Test-Path -LiteralPath $pfad) { $alt = (Get-FileHash -LiteralPath $pfad -Algorithm SHA256).Hash.ToLower() }
        if ($alt -eq [string]$f.sha256) { continue }
        $tmp = "$pfad.neu"
        Invoke-WebRequest -Uri "$Server/disag/abruf/$id" -Headers $kopf -UseBasicParsing -TimeoutSec 30 -MaximumRedirection 0 -OutFile $tmp
        if ((Get-FileHash -LiteralPath $tmp -Algorithm SHA256).Hash.ToLower() -eq [string]$f.sha256) {
            Move-Item -LiteralPath $tmp -Destination $pfad -Force
            $neu++
            Log ("{0}: {1} ({2} Schützen)" -f $(if ($alt) { 'Aktualisiert' } else { 'Neu' }), $name, $f.starter)
        } else {
            Remove-Item -LiteralPath $tmp -Force
            Log "Prüfsumme stimmt nicht, später noch einmal: $name"
        }
    }
    if ($e.Aufraeumen) {
        # Startlisten, die die App nicht mehr liefert (vorbei oder gelöscht), wegräumen. Nur eigene Dateien.
        Get-ChildItem -LiteralPath $e.Ziel -Filter '*.csv' | Where-Object {
            $_.Name -match $NamensMuster -and $aktuell -notcontains $_.Name
        } | ForEach-Object { Remove-Item -LiteralPath $_.FullName -Force; Log "Entfernt: $($_.Name)" }
    }
    if ($Anzeigen) { Write-Host ("Fertig: {0} Startlisten in {1}, davon {2} neu oder geändert." -f @($liste.files).Count, $e.Ziel, $neu) }
    return @($liste.files).Count
}

function Fehler-Text($err) {
    $code = $null
    if ($err.Exception.Response) { $code = [int]$err.Exception.Response.StatusCode }
    if ($code -eq 401) { return 'Schlüssel abgelehnt. In der App einen neuen erzeugen und -Einrichten erneut ausführen.' }
    if ($code -eq 404) { return 'In der App ausgeschaltet oder kein Schlüssel hinterlegt.' }
    if ($code -ge 300 -and $code -lt 400) { return 'Der Server leitet um. Adresse im Programm prüfen (in der App neu herunterladen).' }
    return "Keine Verbindung: $($err.Exception.Message)"
}

# ------------------------------------------------------------------------------------------------------------
if ($Entfernen) {
    Unregister-ScheduledTask -TaskName $Aufgabe -Confirm:$false -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $SchluesselDatei, $LinkDatei -Force -ErrorAction SilentlyContinue
    $e = Lade-Einstellungen
    Write-Host "Abruf entfernt. Der Ordner $($e.Ziel) bleibt bestehen."
    exit 0
}

if ($Einrichten -or $Einstellungen) {
    if ($Einstellungen -and -not (Test-Path -LiteralPath $SchluesselDatei)) { throw 'Noch nicht eingerichtet. Bitte zuerst mit -Einrichten starten.' }
    Pruefe-Server
    New-Item -ItemType Directory -Force -Path $Ordner | Out-Null
    if ($PSCommandPath -ne $Programm) { Copy-Item -LiteralPath $PSCommandPath -Destination $Programm -Force }
    if ($Einrichten) {
        $sicher = Read-Host -Prompt 'Geräteschlüssel aus der App einfügen' -AsSecureString
        $sicher | ConvertFrom-SecureString | Set-Content -Path $SchluesselDatei
    }
    $e = Lade-Einstellungen
    Frage-Einstellungen $e
    try {
        $n = Abruf $e
        Write-Host "Verbindung zu $Server klappt. Startlisten im Moment: $n (Ordner $($e.Ziel))."
    } catch {
        Write-Host (Fehler-Text $_) -ForegroundColor Red
        Write-Host 'Die Einstellungen sind trotzdem gespeichert.'
    }
    Aufgabe-Anlegen $e
    Write-Host "Eingerichtet: $(Beschreibung $e)"
    Write-Host "Ändern: powershell -ExecutionPolicy Bypass -File `"$Programm`" -Einstellungen   Protokoll: $LogDatei"
    exit 0
}

# Normaler Lauf (Aufgabenplanung oder Verknüpfung). Nach der Anmeldung ist das Netz manchmal noch nicht da:
# im Modus „anmeldung“ deshalb einige Versuche, sonst einer (der nächste Lauf kommt ja bald).
$e = Lade-Einstellungen
try { Pruefe-Einstellungen $e } catch { Log $_.Exception.Message; exit 1 }
$versuche = 1; if ($e.Modus -eq 'anmeldung' -and -not $Anzeigen) { $versuche = 6 }
for ($i = 1; $i -le $versuche; $i++) {
    try {
        Abruf $e | Out-Null
        break
    } catch {
        $text = Fehler-Text $_
        if ($i -lt $versuche -and $text -like 'Keine Verbindung*') { Start-Sleep -Seconds 30; continue }
        Log $text
        if ($Anzeigen) { Write-Host $text -ForegroundColor Red; Read-Host 'Enter zum Schließen' | Out-Null }
        exit 1
    }
}
if ($Anzeigen) { Read-Host 'Enter zum Schließen' | Out-Null }
