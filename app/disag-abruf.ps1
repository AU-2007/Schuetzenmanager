<#
  Schützenmanager -> DISAG-Laptop
  Holt die Startlisten (Standbelegung) kommender Heimwettkämpfe aus der App und legt sie als CSV in
  C:\DISAG-Import ab. In OpticScore-Server dann: Import von Wettkampfdaten -> Datei -> Konfiguration -> Start.

  Einrichten:  powershell -ExecutionPolicy Bypass -File .\disag-abruf.ps1 -Einrichten
  Entfernen:   powershell -ExecutionPolicy Bypass -File .\disag-abruf.ps1 -Entfernen
  Sofort holen: powershell -ExecutionPolicy Bypass -File "$env:LOCALAPPDATA\Schuetzenmanager\disag-abruf.ps1"

  Das Programm lädt nur CSV-Dateien herunter und führt nichts davon aus. Der Geräteschlüssel liegt mit
  Windows-Verschlüsselung (DPAPI) gespeichert und ist nur für diesen Windows-Benutzer lesbar.
#>
param([switch]$Einrichten, [switch]$Entfernen)

$ErrorActionPreference = 'Stop'
$Server = '__SERVER__'
$Ziel = 'C:\DISAG-Import'
$Ordner = Join-Path $env:LOCALAPPDATA 'Schuetzenmanager'
$Programm = Join-Path $Ordner 'disag-abruf.ps1'
$SchluesselDatei = Join-Path $Ordner 'schluessel.dat'
$LogDatei = Join-Path $Ordner 'abruf.log'
$Aufgabe = 'Schuetzenmanager DISAG-Abruf'
$NamensMuster = '^\d{4}-\d{2}-\d{2} [\w .,()+-]{1,120}\.csv$'

[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

function Log([string]$Text) {
    New-Item -ItemType Directory -Force -Path $Ordner | Out-Null
    $zeile = "{0:yyyy-MM-dd HH:mm:ss}  {1}" -f (Get-Date), $Text
    Add-Content -Path $LogDatei -Value $zeile -Encoding UTF8
    if ((Get-Item $LogDatei).Length -gt 512KB) {          # Protokoll klein halten
        $rest = Get-Content $LogDatei -Tail 500
        Set-Content -Path $LogDatei -Value $rest -Encoding UTF8
    }
}

function Schluessel {
    $sicher = Get-Content $SchluesselDatei | ConvertTo-SecureString
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sicher)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
}

function Abruf {
    $kopf = @{ Authorization = "Bearer $(Schluessel)" }
    $liste = Invoke-RestMethod -Uri "$Server/disag/abruf" -Headers $kopf -UseBasicParsing -TimeoutSec 30
    New-Item -ItemType Directory -Force -Path $Ziel | Out-Null
    $aktuell = @()
    foreach ($f in $liste.files) {
        $name = [string]$f.name
        if ($name -notmatch $NamensMuster -or $name.Contains('..')) { Log "Übersprungen (ungültiger Name): $name"; continue }
        $id = [int]$f.id
        $pfad = Join-Path $Ziel $name
        $aktuell += $name
        $alt = ''
        if (Test-Path -LiteralPath $pfad) { $alt = (Get-FileHash -LiteralPath $pfad -Algorithm SHA256).Hash.ToLower() }
        if ($alt -eq [string]$f.sha256) { continue }
        $tmp = "$pfad.neu"
        Invoke-WebRequest -Uri "$Server/disag/abruf/$id" -Headers $kopf -UseBasicParsing -TimeoutSec 30 -OutFile $tmp
        if ((Get-FileHash -LiteralPath $tmp -Algorithm SHA256).Hash.ToLower() -eq [string]$f.sha256) {
            Move-Item -LiteralPath $tmp -Destination $pfad -Force
            Log ("{0}: {1} ({2} Schützen)" -f $(if ($alt) { 'Aktualisiert' } else { 'Neu' }), $name, $f.starter)
        } else {
            Remove-Item -LiteralPath $tmp -Force
            Log "Prüfsumme stimmt nicht, später noch einmal: $name"
        }
    }
    # Startlisten, die die App nicht mehr liefert (vorbei oder gelöscht), wegräumen. Nur eigene Dateien.
    Get-ChildItem -LiteralPath $Ziel -Filter '*.csv' | Where-Object {
        $_.Name -match $NamensMuster -and $aktuell -notcontains $_.Name
    } | ForEach-Object { Remove-Item -LiteralPath $_.FullName -Force; Log "Entfernt: $($_.Name)" }
    return @($liste.files).Count
}

if ($Entfernen) {
    Unregister-ScheduledTask -TaskName $Aufgabe -Confirm:$false -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $SchluesselDatei -Force -ErrorAction SilentlyContinue
    Write-Host "Abruf entfernt. Der Ordner $Ziel bleibt bestehen."
    exit 0
}

if ($Einrichten) {
    if ($Server -like '*__SERVER*') { throw 'Bitte das Programm aus der App herunterladen (App-Konfiguration -> DISAG-Laptop).' }
    New-Item -ItemType Directory -Force -Path $Ordner | Out-Null
    if ($PSCommandPath -ne $Programm) { Copy-Item -LiteralPath $PSCommandPath -Destination $Programm -Force }
    $sicher = Read-Host -Prompt 'Geräteschlüssel aus der App einfügen' -AsSecureString
    $sicher | ConvertFrom-SecureString | Set-Content -Path $SchluesselDatei
    try {
        $n = Abruf
        Write-Host "Verbindung zu $Server klappt. Startlisten im Moment: $n (Ordner $Ziel)."
    } catch {
        Write-Host "Keine Verbindung oder Schlüssel falsch: $($_.Exception.Message)" -ForegroundColor Red
        Write-Host 'Der Abruf wird trotzdem eingerichtet und versucht es alle 2 Minuten wieder.'
    }
    $aktion = New-ScheduledTaskAction -Execute 'powershell.exe' `
        -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$Programm`""
    $ausloeser = @(
        (New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"),
        (New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 2) -RepetitionDuration (New-TimeSpan -Days 3650))
    )
    $einst = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 5)
    Register-ScheduledTask -TaskName $Aufgabe -Action $aktion -Trigger $ausloeser -Settings $einst -Force | Out-Null
    Write-Host "Eingerichtet. Abruf alle 2 Minuten, solange $env:USERNAME angemeldet ist. Protokoll: $LogDatei"
    exit 0
}

try {
    Abruf | Out-Null
} catch {
    $code = $null
    if ($_.Exception.Response) { $code = [int]$_.Exception.Response.StatusCode }
    if ($code -eq 401) { Log 'Schlüssel abgelehnt. In der App einen neuen erzeugen und -Einrichten erneut ausführen.' }
    elseif ($code -eq 404) { Log 'In der App ausgeschaltet oder kein Schlüssel hinterlegt.' }
    else { Log "Keine Verbindung: $($_.Exception.Message)" }
    exit 1
}
