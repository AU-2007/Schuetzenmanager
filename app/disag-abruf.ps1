<#
  Schützenmanager -> DISAG-Laptop
  Holt die Startlisten (Standbelegung) kommender Heimwettkämpfe aus der App und legt sie als CSV in einen Ordner
  (Standard C:\DISAG-Import). In OpticScore-Server dann: Import von Wettkampfdaten -> Datei -> Konfiguration -> Start.

  Am einfachsten: In der App „Einrichtungsdatei für den Laptop“ herunterladen und doppelklicken. Fertig.
  Einrichten von Hand: powershell -ExecutionPolicy Bypass -File .\disag-abruf.ps1 -Einrichten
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
    -OpticScore ja|nein     neue Startlisten gleich in OpticScore-Server importieren (Konfiguration „Schützenmanager“)

  OpticScore-Import: Das Programm bedient OpticScore wie von Hand (Wettkampf -> Import / Export -> Wettkampfdaten
  importieren -> Konfiguration „Schützenmanager“ -> Start). Es importiert nur, wenn OpticScore läuft, kein Wettkampf
  geöffnet ist und kein anderes Fenster von OpticScore offen ist. Ändert sich eine schon importierte Startliste,
  wird nicht automatisch gelöscht, sondern eine Windows-Meldung gezeigt.

  Das Programm lädt nur CSV-Dateien herunter und führt nichts davon aus. Der Geräteschlüssel liegt mit
  Windows-Verschlüsselung (DPAPI) gespeichert und ist nur für diesen Windows-Benutzer lesbar.
#>
param(
    [switch]$Einrichten, [switch]$Einstellungen, [switch]$Entfernen, [switch]$Anzeigen, [switch]$Einfach,
    [string]$Ziel, [ValidateSet('intervall', 'anmeldung', 'manuell')][string]$Modus, [int]$Minuten,
    [ValidateSet('ja', 'nein')][string]$Aufraeumen, [ValidateSet('ja', 'nein')][string]$Verknuepfung,
    [ValidateSet('ja', 'nein')][string]$OpticScore
)

$ErrorActionPreference = 'Stop'
$Server = '__SERVER__'
$Ordner = Join-Path $env:LOCALAPPDATA 'Schuetzenmanager'
$Programm = Join-Path $Ordner 'disag-abruf.ps1'
$SchluesselDatei = Join-Path $Ordner 'schluessel.dat'
$EinstDatei = Join-Path $Ordner 'einstellungen.json'
$LogDatei = Join-Path $Ordner 'abruf.log'
$ImportDatei = Join-Path $Ordner 'importiert.json'
$OssKonfiguration = 'Schützenmanager'
$Aufgabe = 'Schuetzenmanager DISAG-Abruf'
$LinkDatei = Join-Path ([Environment]::GetFolderPath('Desktop')) 'DISAG-Startlisten holen.lnk'
$NamensMuster = '^\d{4}-\d{2}-\d{2} [\w .,()+-]{1,120}\.csv$'
$Standard = [ordered]@{ Ziel = 'C:\DISAG-Import'; Modus = 'intervall'; Minuten = 2; Aufraeumen = $true; Verknuepfung = $true; OpticScore = $false }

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
    if ($Server -like '*__SERVER*') { throw 'Bitte das Programm aus der App herunterladen (App-Einstellungen -> DISAG-Laptop).' }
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
    $e.OpticScore = [bool]$e.OpticScore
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
    if ($OpticScore) { $e.OpticScore = ($OpticScore -eq 'ja') } else {
        $e.OpticScore = JaNein "Neue Startlisten gleich in OpticScore importieren (Konfiguration „$OssKonfiguration“ muss dort angelegt sein)" $e.OpticScore
    }
    Speichere-Einstellungen $e
}

function Speichere-Einstellungen($e) {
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
    $oss = ''; if ($e.OpticScore) { $oss = ' Neue Startlisten gehen automatisch in OpticScore.' }
    return "Abruf $wann nach $($e.Ziel), $auf.$oss"
}

# ------------------------------------------------------------------ OpticScore wie von Hand bedienen (UI Automation)
function Melde([string]$Titel, [string]$Text) {
    # Windows-Hinweis unten rechts, damit es auch ohne Blick ins Protokoll auffällt
    try {
        Add-Type -AssemblyName System.Windows.Forms, System.Drawing
        $n = New-Object System.Windows.Forms.NotifyIcon
        $n.Icon = [System.Drawing.SystemIcons]::Information
        $n.Visible = $true
        $n.ShowBalloonTip(15000, $Titel, $Text, [System.Windows.Forms.ToolTipIcon]::Info)
        Start-Sleep -Seconds 15
        $n.Dispose()
    } catch { }
}

function Uia-Laden {
    Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
    if (-not ('Sm.Maus' -as [type])) {
        Add-Type -Namespace Sm -Name Maus -MemberDefinition @'
[DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
[DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
[DllImport("user32.dll")] public static extern void mouse_event(uint f, uint x, uint y, uint d, System.UIntPtr e);
[DllImport("user32.dll")] public static extern bool SetForegroundWindow(System.IntPtr h);
[DllImport("user32.dll")] public static extern bool ShowWindow(System.IntPtr h, int c);
[DllImport("user32.dll")] public static extern bool IsIconic(System.IntPtr h);
[DllImport("kernel32.dll")] public static extern System.IntPtr GetConsoleWindow();
[StructLayout(LayoutKind.Sequential)] public struct LII { public uint cbSize; public uint dwTime; }
[DllImport("user32.dll")] public static extern bool GetLastInputInfo(ref LII p);
public static uint Leerlauf() { LII l = new LII(); l.cbSize = (uint)Marshal.SizeOf(l); GetLastInputInfo(ref l); return ((uint)System.Environment.TickCount - l.dwTime) / 1000; }
'@
    }
    [Sm.Maus]::SetProcessDPIAware() | Out-Null
}

function Uia-Bedingung($Typ, [string]$Name) {
    $AE = [System.Windows.Automation.AutomationElement]
    $c = New-Object System.Windows.Automation.PropertyCondition($AE::ControlTypeProperty, [System.Windows.Automation.ControlType]::$Typ)
    if (-not $Name) { return $c }
    $n = New-Object System.Windows.Automation.PropertyCondition($AE::NameProperty, $Name)
    return New-Object System.Windows.Automation.AndCondition($c, $n)
}

# Sucht ein Element; wartet bis zu $Sekunden, weil Menüs und Fenster kurz brauchen
function Uia-Suche($Wurzeln, $Typ, [string]$Name, [int]$Sekunden = 10) {
    $bed = Uia-Bedingung $Typ $Name
    $ende = (Get-Date).AddSeconds($Sekunden)
    do {
        foreach ($w in @($Wurzeln)) {
            if ($null -eq $w) { continue }
            try { $x = $w.FindFirst([System.Windows.Automation.TreeScope]::Descendants, $bed) } catch { $x = $null }
            if ($x) { return $x }
        }
        Start-Sleep -Milliseconds 250
    } while ((Get-Date) -lt $ende)
    throw "In OpticScore nicht gefunden: $Typ „$Name“"
}

# Alle Fenster des OpticScore-Prozesses (Hauptfenster, Dialoge, aufgeklappte Menüs)
function Oss-Fenster([int]$ProzessId) {
    $AE = [System.Windows.Automation.AutomationElement]
    $c = New-Object System.Windows.Automation.PropertyCondition($AE::ProcessIdProperty, $ProzessId)
    return @($AE::RootElement.FindAll([System.Windows.Automation.TreeScope]::Children, $c))
}

# Klickt wie ein Mensch in die Mitte des Elements – aber nur, wenn dort wirklich OpticScore liegt
function Klick($El, [int]$ProzessId) {
    $r = $El.Current.BoundingRectangle
    if ($r.IsEmpty -or $r.Width -lt 2) { throw "Element „$($El.Current.Name)“ ist nicht sichtbar" }
    $x = [int]($r.Left + $r.Width / 2); $y = [int]($r.Top + $r.Height / 2)
    $dort = [System.Windows.Automation.AutomationElement]::FromPoint((New-Object System.Windows.Point($x, $y)))
    if ($null -eq $dort -or $dort.Current.ProcessId -ne $ProzessId) { throw 'Ein anderes Fenster liegt über OpticScore, nicht geklickt' }
    [Sm.Maus]::SetCursorPos($x, $y) | Out-Null
    Start-Sleep -Milliseconds 100
    [Sm.Maus]::mouse_event(0x0002, 0, 0, 0, [System.UIntPtr]::Zero)   # links drücken
    [Sm.Maus]::mouse_event(0x0004, 0, 0, 0, [System.UIntPtr]::Zero)   # loslassen
    Start-Sleep -Milliseconds 600
}

# Wird das Programm von Hand gestartet, das eigene Fenster während der Klicks wegklappen (es läge sonst über OpticScore)
function Oss-Importieren([string]$Pfad) {
    Uia-Laden
    # Automatischer Lauf: nur klicken, wenn seit einer Minute niemand Maus oder Tastatur benutzt hat
    if (-not $Anzeigen -and [Sm.Maus]::Leerlauf() -lt 60) { return 'Der Rechner wird gerade benutzt' }
    $konsole = [Sm.Maus]::GetConsoleWindow()
    if ($Anzeigen -and $konsole -ne [System.IntPtr]::Zero) { [Sm.Maus]::ShowWindow($konsole, 6) | Out-Null; Start-Sleep -Milliseconds 400 }
    try { return Oss-Importieren-Klicks $Pfad }
    finally { if ($Anzeigen -and $konsole -ne [System.IntPtr]::Zero) { [Sm.Maus]::ShowWindow($konsole, 9) | Out-Null } }
}

function Oss-Importieren-Klicks([string]$Pfad) {
    $AE = [System.Windows.Automation.AutomationElement]
    $p = Get-Process -Name 'OpticScoreServer' -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
    if (-not $p) { return 'OpticScore läuft nicht' }
    $pid_ = $p.Id
    $haupt = $AE::FromHandle($p.MainWindowHandle)
    # Nicht stören: kein offener Wettkampf (Reiter „… (Einzelwettkampf)“ o. Ä.), kein anderes Fenster/Dialog offen
    foreach ($r in $haupt.FindAll([System.Windows.Automation.TreeScope]::Descendants, (Uia-Bedingung 'TabItem' $null))) {
        if ($r.Current.Name -like '*(*)*') { return 'In OpticScore ist ein Wettkampf geöffnet' }
    }
    if ((Oss-Fenster $pid_).Count -gt 1) { return 'In OpticScore ist noch ein anderes Fenster offen' }
    if (-not $haupt.Current.IsEnabled) { return 'OpticScore ist gerade beschäftigt' }

    if ([Sm.Maus]::IsIconic($p.MainWindowHandle)) { [Sm.Maus]::ShowWindow($p.MainWindowHandle, 9) | Out-Null }
    [Sm.Maus]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
    Start-Sleep -Milliseconds 800

    $import = $null
    try {
        Klick (Uia-Suche $haupt 'MenuItem' 'Wettkampf' 5) $pid_
        Klick (Uia-Suche (@($haupt) + (Oss-Fenster $pid_)) 'MenuItem' 'Import / Export' 5) $pid_
        Klick (Uia-Suche (@($haupt) + (Oss-Fenster $pid_)) 'MenuItem' 'Wettkampfdaten importieren' 5) $pid_

        $import = Uia-Suche (@($haupt) + (Oss-Fenster $pid_)) 'Window' 'Import' 10
        $konf = Uia-Suche $import 'ListItem' $OssKonfiguration 5
        try { $konf.GetCurrentPattern([System.Windows.Automation.ScrollItemPattern]::Pattern).ScrollIntoView(); Start-Sleep -Milliseconds 300 } catch { }
        Klick $konf $pid_

        # Felder: oben das Dateinamen-Feld, unten das große Protokollfeld
        $felder = @($import.FindAll([System.Windows.Automation.TreeScope]::Descendants, (Uia-Bedingung 'Edit' $null)))
        $breit = @($felder | Where-Object { $_.Current.BoundingRectangle.Width -gt 300 })
        $datei = $breit | Sort-Object { $_.Current.BoundingRectangle.Top } | Select-Object -First 1
        $proto = $breit | Sort-Object { $_.Current.BoundingRectangle.Height } -Descending | Select-Object -First 1
        if (-not $datei -or -not $proto -or $datei.Equals($proto)) { throw 'Felder im Import-Fenster nicht erkannt' }
        # Konfiguration wirklich geladen? Dann steht in mehreren kleinen Feldern ein Spaltenbuchstabe
        $gefuellt = @($felder | Where-Object { $_.Current.BoundingRectangle.Width -lt 80 } | Where-Object {
            try { $_.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern).Current.Value -match '^\s*[A-Za-z]\s*$' } catch { $false } })
        if ($gefuellt.Count -lt 5) { throw "Konfiguration „$OssKonfiguration“ wurde nicht geladen" }
        $datei.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern).SetValue($Pfad)

        Klick (Uia-Suche $import 'Button' 'Start' 5) $pid_
        $ende = (Get-Date).AddSeconds(60)
        $text = ''
        do {
            Start-Sleep -Milliseconds 500
            try { $text = $proto.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern).Current.Value } catch { }
            # Fehlermeldung von OpticScore (eigenes Fenster)? Dann nicht weiterklicken, Mensch soll schauen
            if ((Oss-Fenster $pid_).Count -gt 2) { throw 'OpticScore zeigt eine Meldung, bitte am Rechner ansehen' }
        } while ($text -notmatch 'Found new competition|Found \d+ Datasets' -and (Get-Date) -lt $ende)
        Start-Sleep -Seconds 2
        try { $text = $proto.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern).Current.Value } catch { }
        if ($text -notmatch 'Found') { throw "Import nicht bestätigt: $($text.Trim())" }
        $zeilen = @($text -split "`r?`n" | Where-Object { $_ })
        try { $import.GetCurrentPattern([System.Windows.Automation.WindowPattern]::Pattern).Close() } catch { }
        $import = $null
        return "OK: $($zeilen[0]), $($zeilen.Count - 2) Schützen"
    } catch [System.UnauthorizedAccessException] {
        return 'OpticScore läuft mit Administratorrechten; dann muss auch der Abruf als Administrator laufen'
    } catch {
        # Import-Fenster nur schließen, wenn keine Meldung von OpticScore offen ist
        if ($import -and (Oss-Fenster $pid_).Count -le 2) { try { $import.GetCurrentPattern([System.Windows.Automation.WindowPattern]::Pattern).Close() } catch { } }
        return "Abgebrochen: $($_.Exception.Message)"
    }
}

# Merkt sich, welche Startliste mit welcher Prüfsumme schon in OpticScore ist
function Lade-Importiert {
    $h = @{}
    if (Test-Path -LiteralPath $ImportDatei) {
        try { (Get-Content -LiteralPath $ImportDatei -Raw -Encoding UTF8 | ConvertFrom-Json).PSObject.Properties | ForEach-Object { $h[$_.Name] = $_.Value } } catch { }
    }
    return $h
}

function Oss-Abgleich($e, $Dateien) {
    $stand = Lade-Importiert
    $neu = @{}
    foreach ($f in $Dateien) {
        $name = [string]$f.name
        $pfad = Join-Path $e.Ziel $name
        if (-not (Test-Path -LiteralPath $pfad)) { continue }
        $sha = [string]$f.sha256
        $alt = $stand[$name]
        if ($alt -and [string]$alt.sha256) {
            # schon in OpticScore: nur melden, wenn sich die Startliste danach geändert hat (einmal je Änderung)
            $neu[$name] = $alt
            if ([string]$alt.sha256 -ne $sha -and [string]$alt.gemeldet -ne $sha) {
                $neu[$name] = [pscustomobject]@{ sha256 = $alt.sha256; gemeldet = $sha; fehl = 0 }
                Log "OpticScore: $name hat sich nach dem Import geändert – dort Wettkampf und Durchgang löschen, dann neu importieren"
                Melde 'Startliste geändert' "$($name -replace '\.csv$','') hat sich nach dem Import geändert. In OpticScore Wettkampf und Durchgang löschen, dann neu importieren."
            }
            continue
        }
        $fehl = 0; if ($alt) { $fehl = [int]$alt.fehl }
        if ($fehl -ge 3 -and -not $Anzeigen) { $neu[$name] = $alt; continue }   # aufgegeben; von Hand (-Anzeigen) geht es wieder
        try { $erg = Oss-Importieren $pfad } catch { $erg = "Abgebrochen: $($_.Exception.Message)" }
        if ($erg -like 'OK*') {
            Log "OpticScore: $name importiert ($erg)"
            $neu[$name] = [pscustomobject]@{ sha256 = $sha; gemeldet = $sha; fehl = 0 }
        } elseif ($erg -like 'Abgebrochen*' -or $erg -like '*Administrator*') {
            $fehl++
            Log "OpticScore: $name nicht importiert, Versuch $fehl von 3 ($erg)"
            if ($fehl -eq 3) { Melde 'Import in OpticScore klappt nicht' "$($name -replace '\.csv$','') bitte von Hand importieren. Grund: $erg" }
            $neu[$name] = [pscustomobject]@{ sha256 = ''; gemeldet = ''; fehl = $fehl }
        } else {
            # harmlos (OpticScore zu, Wettkampf offen …): beim nächsten Abruf wieder versuchen, ohne Protokollflut
            if ($Anzeigen) { Write-Host "OpticScore: $name später ($erg)" }
            if ($alt) { $neu[$name] = $alt }
        }
    }
    New-Item -ItemType Directory -Force -Path $Ordner | Out-Null
    [pscustomobject]$neu | ConvertTo-Json | Set-Content -LiteralPath $ImportDatei -Encoding UTF8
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
    if ($e.OpticScore) { Oss-Abgleich $e @($liste.files) }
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
        if ($env:SM_KEY) {
            # aus der Einrichtungsdatei der App (nur über die Umgebung weitergereicht, nie als Datei)
            $sicher = ConvertTo-SecureString $env:SM_KEY -AsPlainText -Force
            Remove-Item Env:SM_KEY -ErrorAction SilentlyContinue
        } else {
            $sicher = Read-Host -Prompt 'Geräteschlüssel aus der App einfügen' -AsSecureString
        }
        $sicher | ConvertFrom-SecureString | Set-Content -Path $SchluesselDatei
    }
    $e = Lade-Einstellungen
    if ($Einfach) {
        # Ein Klick: sinnvolle Vorgaben, keine Fragen
        $Anzeigen = $true
        $e.Modus = 'intervall'; $e.Minuten = 2; $e.Aufraeumen = $true; $e.Verknuepfung = $true; $e.OpticScore = $true
        Speichere-Einstellungen $e
        Write-Host 'Richte den DISAG-Abruf ein ...'
    } else {
        Frage-Einstellungen $e
    }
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
