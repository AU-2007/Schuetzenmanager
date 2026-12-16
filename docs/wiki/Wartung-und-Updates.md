# Wartung und Updates

## Einmal einrichten

Das Installationsskript macht das schon. Von Hand:

```bash
cd /opt/schuetzenverein
sudo bash scripts/einrichten.sh
```

Das richtet ein:

- Linux-Sicherheitsupdates jede Nacht, bei Kernel-Updates Neustart um 04:30
- fail2ban gegen SSH-Angriffe: Sperre ab 4 Fehlversuchen, bei Wiederholung bis zu einer Woche
- SSH: höchstens 4 Versuche je Verbindung. Passwort-Anmeldung bleibt erlaubt; nur Schlüssel mit
  `SSH_NUR_SCHLUESSEL=1 bash scripts/einrichten.sh`
- Firewall (ufw) mit offenem SSH und begrenzte Docker-Logs
- Zeitpläne: Sicherung täglich um 03:15, Update-Prüfung täglich um 06:30, Wartung sonntags um 04:00
- den Wartungsdienst, der die Knöpfe der Wartungsseite ausführt

## Wartungsseite

*Menü → App-Einstellungen → Server & Wartung → Wartung & Updates* (`/admin/wartung`). Uhrzeiten und Aufbewahrung der Sicherungen stellst du unter *App-Einstellungen → Zeitpläne & Sicherungen* ein.

- **Alles aktualisieren:** Sicherung, Linux-Updates, neue App-Version, Neubau und Prüfung in einem Lauf
- dieselben Schritte einzeln, dazu *Server neu starten*
- **Zurückrollen** auf eine der letzten 15 App-Versionen (Bestätigung mit „ZURÜCK“)
- **Sicherung einspielen** (Bestätigung mit „EINSPIELEN“, der aktuelle Stand wird vorher gesichert)
- **Caddy (Proxy)** hat eine eigene Seite unter App-Einstellungen → Server & Wartung, siehe [Erreichbarkeit und Caddy](Erreichbarkeit-und-Caddy)
- Versionen aller Pakete; wo es eine neuere gibt, ist sie markiert

Die Ausgabe läuft live mit. Es läuft immer nur ein Auftrag.

Die App führt selbst keine Befehle auf dem Server aus. Sie legt nur einen Auftrag in `data/jobs/queue/` ab, und der
Wartungsdienst prüft ihn noch einmal. Er kennt nur eine feste Liste von Aktionen.

## Befehle auf dem Server

| Befehl | Was es tut |
|---|---|
| `./update.sh` | Neue Version holen, vorher sichern, neu bauen, Start prüfen. Bei einem Fehler geht es automatisch zurück |
| `./update.sh --force` | Neu bauen, auch ohne neue Version |
| `./update.sh --rollback <commit>` | Auf eine frühere Version |
| `./scripts/wartung.sh` | Alles auf einmal: Sicherung, Linux-Updates, Neubau, Aufräumen, Gesundheitscheck |
| `./scripts/status.sh` | Überblick: App, letzte Sicherung, Updates, Neustart nötig, Firewall, fail2ban, SSH |
| `./scripts/backup.sh` | Sicherung jetzt |
| `./scripts/restore.sh` | Sicherungen anzeigen; mit Dateiname zurückspielen |
| `./scripts/linux-updates.sh` | Linux-Updates jetzt installieren |
| `./scripts/pruefen.sh` | Nur prüfen, ob es Updates gibt |

Bei jedem Update werden die Python-Pakete neu installiert, höchstens einmal am Tag. So kommen Sicherheitsupdates von
Flask, Pillow und den anderen Paketen auch wirklich an.

Linux-Pakete lassen sich nicht zurückrollen, nur App-Versionen. Datenbank-Änderungen fügen nur Spalten hinzu, deshalb
laufen ältere Versionen auch mit neueren Daten.

## Sicherungen

Eine Sicherung enthält Datenbank, Profilbilder, Logo und `.env`. Aufbewahrt werden:

| Art | Wie viele | Einstellung in der `.env` |
|---|---|---|
| vor jedem Neubau (Update, Zurückrollen, Wartung) | die letzten 3 | `BACKUP_KEEP_NEUBAU` |
| täglich | 14 Tage | `BACKUP_KEEP_TAGE` |
| von Hand | die letzten 5 | `BACKUP_KEEP_MANUELL` |

Am besten liegen die Sicherungen auf einem eigenen Laufwerk:

```bash
mkfs.ext4 /dev/sdb                      # nur bei einem neuen, leeren Laufwerk!
mkdir -p /mnt/backup
echo "UUID=$(blkid -s UUID -o value /dev/sdb) /mnt/backup ext4 defaults,nofail 0 2" >> /etc/fstab
mount -a
echo "BACKUP_DIR=/mnt/backup" >> /opt/schuetzenverein/.env
```

Kopiert sie trotzdem ab und zu woandershin, etwa auf ein NAS oder den PC (`scp`, `rsync`).

## Überwachung

`https://<DOMAIN>/healthz` antwortet mit `ok`, solange App und Datenbank laufen. Dafür braucht es keine Anmeldung, und
die Seite verrät nichts über den Verein.

1. Kostenloses Konto bei [UptimeRobot](https://uptimerobot.com) anlegen.
2. *New Monitor*, Typ HTTP(s) oder Keyword mit dem Wort `ok`, Adresse `https://<DOMAIN>/healthz`.
3. Eigene E-Mail-Adresse als Alarm eintragen.

Geprüft wird alle 5 Minuten von außen. So fällt auch auf, wenn der ganze Server oder der Tunnel ausfällt.
