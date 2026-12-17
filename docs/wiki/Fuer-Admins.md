# Für Admins

Der Admin darf alles, was ein Mannschaftsführer darf, und zwar bei jeder Mannschaft. Dazu kommen Benutzer, Verein und
Wartung. Der Admin ist kein Schütze. Seine Übersicht zeigt statt Terminen den Zustand der App.

## Admin-Übersicht

Solange noch nicht alles eingerichtet ist, steht ganz oben die Liste **Einrichtung**: Vereinsname, Logo, zweiter Faktor,
Mitglieder, Mannschaften mit Mannschaftsführer, Mailversand und erste Sicherung. Jeder Punkt führt zur passenden Seite.
Wenn alles erledigt ist, verschwindet sie.

- Wer gerade online ist und die letzten Anmeldungen mit Zeit, Gerät und IP, auch Fehlversuche
- das Fehlerprotokoll mit Details zu jedem Serverfehler
- offene Aufgaben: Verlegungsanträge, Wettkämpfe ohne Ergebnis, Mannschaften ohne Mannschaftsführer, Mitglieder, die sich
  nie angemeldet haben
- unter *Server & Wartung* den Zustand des Servers und ein Datenbank-Backup zum Herunterladen

Protokolle werden nach 90 Tagen gelöscht.

## Benutzer

- **Viele auf einmal:** In der Liste nach Verein, Rolle, Mannschaft, Gruppe oder „nie angemeldet“ filtern, anhaken und
  sperren, entsperren, die Rolle ändern oder löschen. Zum Löschen muss `LÖSCHEN` eingetippt werden.
- **Sperren:** Der Benutzer ist sofort auf allen Geräten abgemeldet, seine Ergebnisse bleiben. Das ist der richtige Weg
  bei Austritt oder Pause.
- **Vorübergehend gesperrt:** Nach 10 falschen Passwörtern ist ein Konto 10 Minuten gesperrt. In der Liste lässt sich
  die Sperre sofort aufheben.
- **Endgültig löschen:** Zeigt vorher, was mit gelöscht wird. Der Benutzername muss eingetippt werden.
- **Passwort zurücksetzen:** Benutzer öffnen, neues Passwort eintragen. Beim nächsten Login muss er es ändern.
- **2FA zurücksetzen:** Benutzer öffnen, *Zugang → 2FA zurücksetzen*. Nur wenn das Handy weg ist und keine
  Wiederherstellungscodes mehr da sind.

Sich selbst kann der Admin weder sperren noch löschen.

## Import

Unter *Verein → Daten importieren* Schützen (Name, Schützen-ID, Pass-Nr., Verein) oder Gegner aus einer CSV-Datei,
etwa aus dem DISAG-Stammdaten-Export oder Excel. Bei Schützen mit Vereinsspalte fragt die App je Verein, ob sie als
Mitglieder, als Gegnerschützen oder gar nicht übernommen werden.

## Gegner

Oben rechts *Gegner*: Gegnervereine mit Ort, Mannschaften und Schützen. Ein RWK-Import verknüpft passende Gegner
automatisch. Neue Vereine aus dem Import landen unter „Bitte zuordnen“. Doppelte Vereine lassen sich zusammenführen.

## Neue Saison

*Mannschaften → Neue Saison*. Saison prüfen (z. B. 2027/28) und Mannschaften auswählen. Sie werden mit Stamm- und
Ersatzschützen, Mannschaftsführer und Bearbeitern übernommen. Die alten Mannschaften kommen mit allen Ergebnissen ins
Archiv. Danach bei jeder Mannschaft Liga und RWK-Link prüfen und den neuen Plan importieren.

## E-Mail-Versand

*Verein → E-Mail-Versand*: Server, Port, Verschlüsselung (meist STARTTLS auf Port 587), Benutzer, Passwort und Absender
eines Postfachs eintragen, speichern, dann *Test-Mail schicken*. Danach können alle im Profil E-Mail als Weg für
Benachrichtigungen wählen.

- Nehmt ein eigenes Vereinspostfach. Bei Gmail, GMX, Web.de und Co. braucht es meist ein App-Passwort.
- Das Passwort wird nie angezeigt. Leer lassen beim Speichern behält das alte.
- Es liegt in der Datenbank, also auch in Sicherungen und im Datenbank-Download. Behandelt die Sicherungen entsprechend.
- Feld *Server* leer speichern schaltet den Versand ab und löscht das Passwort.

## Logo

*Verein → Logo*: PNG oder JPG hochladen, am besten quadratisch. Es erscheint oben in der App, auf der Anmeldeseite, im
Browser-Tab und auf dem Handy-Startbildschirm. Gespeichert wird es nur auf eurem Server unter `data/logo/` und damit auch
in den Sicherungen. *Neutrales Logo verwenden* stellt das Standard-Logo wieder her.

## Handbuch (Anleitungen)

Unter *Profil → Anleitungen* gibt es eine Bibliothek: **Bücher** mit **Kapiteln** und **Seiten**, z. B. „Netzwerk & IT“,
„Meyton“, „DISAG“ oder „Videoüberwachung“. Die eingebaute App-Anleitung steht immer mit dabei.

**Eure Anleitungen bleiben bei euch.** Bücher, Seiten, Bilder und Anhänge liegen nur in eurer Datenbank (`data/`).
Sie sind nicht im Repository und nicht im Docker-Image. Wer die App neu installiert, bekommt nur die App-Anleitung.

**Wer darf was?**

| | Lesen | Seiten und Kapitel bearbeiten | Buch anlegen, löschen, Freigaben ändern |
|---|---|---|---|
| Admins | alle Bücher | alle Bücher | ja |
| Freigabe „Bearbeiten“ | dieses Buch | dieses Buch | nein |
| Freigabe „Lesen“ | dieses Buch | nein | nein |
| alle anderen | je nach Einstellung des Buchs | nein | nein |

Je Buch wählt ihr unter *Buch & Zugriff*, wer es grundsätzlich lesen darf (*Alle Mitglieder*, *Mannschaftsführer,
Trainer und Admins* oder *Nur Admins und freigegebene Personen*), und gebt einzelnen Personen *Lesen* oder *Bearbeiten*.
Neue Bücher sind zuerst nur für Admins sichtbar. Nicht freigegebene Bücher erscheinen weder in der Liste noch in der Suche.

**Schreiben wie in Word:** Symbolleiste mit Überschriften, Fett/Kursiv, Listen, Checklisten, Hinweis-Kasten, Tabellen
(Zeilen und Spalten hinzufügen oder löschen), Links und Bildern. Text aus Word oder Webseiten lässt sich einfügen; die
Formatierung wird dabei bereinigt. Wer mag, schaltet auf *Textmodus* (Markdown). Nicht gespeicherter Text bleibt im
Browser erhalten (z. B. bei abgelaufener Anmeldung) und wird beim nächsten Öffnen zum Wiederherstellen angeboten.

**Bilder und Anhänge (Sandbox):**
- Bilder (PNG, JPG, WEBP, GIF) werden beim Hochladen neu gespeichert und verkleinert; versteckte Inhalte fallen weg.
- Anhänge nur als **PDF** oder **ZIP**. Konfigurationen, Skripte und alles andere bitte als ZIP packen.
- ZIPs werden geprüft (keine Pfade wie `../`, keine Verknüpfungen, keine ZIP-Bomben), aber **nie entpackt**.
- Alles liegt nur in der Datenbank, nie als Datei auf dem Server, und wird nur als Download ausgeliefert; der Browser
  darf darin nichts ausführen. Bis 10 MB je Datei; alles ist in jeder Sicherung enthalten.

**Ordnen und Überblick:** Jedes Buch zeigt ein nummeriertes Inhaltsverzeichnis mit den Überschriften jeder Seite.
Mit *Reihenfolge ändern* werden Seiten und Kapitel per Ziehen (oder mit den Pfeilen, z. B. am Handy) sortiert und
in andere Kapitel verschoben; Bücher ordnen Admins auf der Übersicht. In der Seitenleiste lassen sich Bücher mit dem
Pfeil auf- und zuklappen. Links, E-Mail-Adressen und Telefonnummern in Beschreibungen und Seiten werden klickbar.

**PDF:** *PDF importieren* macht aus dem Text eines PDFs eine neue Seite (Original als Anhang). Das PDF wird dabei in
einem eigenen Prozess mit Zeit- und Speichergrenze gelesen. *Als PDF exportieren* öffnet eine Druckansicht des ganzen
Buchs mit Inhaltsverzeichnis; im Druckfenster „Als PDF speichern“ wählen. Das geht auch für einzelne Seiten und die
App-Anleitung, die im selben Buch-Format mit Suche angezeigt wird.

**Versionen:** Jedes Speichern mit Änderungen hebt die vorherige Fassung auf, höchstens 3 zurück; ansehen und
wiederherstellen per Knopf. Speichern zwei Personen gleichzeitig, wird das erkannt und nichts überschrieben.

**Sicherungen:** Unter *Versionen* legt jeder, der die Seite bearbeiten darf, eine **Sicherung mit Namen** an
(z. B. „Stand vor Umbau Mai“). Sicherungen werden nie automatisch gelöscht (bis 50 je Seite), lassen sich jederzeit
wiederherstellen und nur von Hand löschen.

### UniFi-Abgleich (Live-Stand Netzwerk)

Admins finden auf der Handbuch-Übersicht *UniFi-Abgleich*. Die App holt **einmal am Abend** (Uhrzeit wählbar, 16–23 Uhr)
Netzwerkgeräte, Ports und verbundene Geräte über die offizielle UniFi-API und schreibt sie auf die Seite
„Live-Stand Netzwerk“ im gewählten Buch. Diese Seite behält **30 Versionen**, damit man Änderungen nachvollziehen kann;
eine neue Version entsteht nur, wenn sich wirklich etwas geändert hat.

1. In <https://unifi.ui.com> → *Settings → API Keys* einen Schlüssel erstellen.
2. Adresse eintragen: `https://api.ui.com/v1/connector/consoles/<Konsolen-ID>/proxy/network/integration`
   (die Konsolen-ID steht in der Adresszeile von unifi.ui.com). Über LTE ist die Konsole von außen nicht direkt
   erreichbar, der Cloud-Weg funktioniert trotzdem. Im selben Netz geht auch `https://<IP>/proxy/network/integration`
   (dann „Zertifikat prüfen“ ausschalten).
3. Unter *Netzwerke* nur die Netze eintragen, die in die Doku sollen, eine Zeile je Netz: `Kameras = 192.168.40.0/24`.
   Netze, die fehlen (z. B. internes WLAN), tauchen nicht auf. *Nur Kabel-Geräte* und *Gäste weglassen* filtern
   WLAN-Handys und Gastzugang heraus; Teleport/VPN wird immer weggelassen.
4. *Verbindung testen*, dann *Jetzt abgleichen*.

Der Schlüssel liegt nur in der Datenbank und wird nie wieder angezeigt. Er sollte nur lesen dürfen. Die Seite selbst
nicht von Hand bearbeiten: Der nächste Abgleich überschreibt sie (die alte Fassung bleibt als Version erhalten).
Eigene Erklärungen gehören auf eine eigene Seite.

Passwörter gehören nicht ins Handbuch, sondern in einen Passwort-Tresor.

## App-Einstellungen

*Menü (oben rechts auf deinen Namen) → App-Einstellungen* bündelt alles in einer Seitenleiste, nach Themen geordnet:

- **Verein:** Vereinsdaten & Logo, E-Mail-Versand, Darstellung (Standardfarbe und -modus für neue Benutzer)
- **Mitglieder:** Benutzer, Trainingsgruppen, Mitglieder importieren
- **Sportbetrieb:** Gegner, Trainingszeiten, Saisonauswertung, neue Saison
- **Schießstand:** DISAG-Laptop
- **Daten & Protokoll:** Aufbewahrung (Handbuch-Versionen, Protokolle), Protokoll
- **Server & Wartung:** Wartung & Updates, Zeitpläne & Sicherungen, Caddy (Proxy), UniFi-Abgleich

Die Startseite *Alle Bereiche* zeigt alles auf einen Blick. Mannschaftsführer und Trainer sehen im Menü stattdessen
*Verwaltung* mit ihren Bereichen (Gegner und Saisonauswertung bzw. Trainingszeiten). Die Wartung steht nicht mehr in der
Leiste oben.

### Probetraining-Formular (Webseite)

Auf der Vereinswebseite (WordPress) fragen Interessierte über ein Formular ein Probetraining an. Jede Anfrage landet in
der App unter *Menü → Probetraining*. Probetraining gibt es zu festen Zeiten (Standard: mittwochs 17 Uhr, einstellbar,
dazu gesperrte Tage wie Feiertage); auf der Webseite wählt man einen dieser Tage. Trainer, Mannschaftsführer und Admins
sagen in der App zu oder ab; beim Zusagen lässt sich nur die Uhrzeit ändern (z. B. 18 statt 17 Uhr). Die Telefonnummer
ist Pflicht, die E-Mail freiwillig: mit E-Mail geht die Antwort per Mail raus (E-Mail-Versand muss eingerichtet sein),
sonst ruft man an. Zugesagte Gäste stehen auf der Seite der Trainings an diesem Tag.

1. *App-Einstellungen → Webseite → Probetraining-Formular*: einschalten, Disziplinen und Adresse eintragen,
   **Schlüssel erzeugen**.
2. In WordPress das Plugin **SV Roland Probetraining** hochladen und aktivieren, unter *Einstellungen → Probetraining*
   die Adresse der App und den Schlüssel eintragen, **Verbindung testen**. Das Plugin legt die Seite *Probetraining* an.
3. Datenschutzerklärung der Webseite ergänzen (Vorschlag steht auf der Einstellungsseite des Plugins).

Gespeichert werden nur Name, Telefon, E-Mail (freiwillig), Altersgruppe, Disziplin, Wunschtermin und Nachricht.
Anfragen werden nach der eingestellten Frist (Standard 90 Tage nach dem Termin) automatisch gelöscht. Spam-Schutz:
unsichtbares Feld, Mindestzeit zum Ausfüllen, höchstens 3 Anfragen pro Stunde je Besucher und 40 pro Tag. Ist die App
nicht erreichbar, schickt die Webseite die Anfrage per E-Mail an die Ersatz-Adresse.

### DISAG-Laptop

Der Laptop der DISAG-Anlage holt sich die Startlisten (mit Standbelegung) kommender Heimwettkämpfe selbst ab:

1. *App-Einstellungen → DISAG-Laptop*: einschalten, **Schlüssel erzeugen**, **Programm für den Laptop** herunterladen.
2. Am Laptop (normaler Benutzer): `powershell -ExecutionPolicy Bypass -File .\disag-abruf.ps1 -Einrichten`, Schlüssel einfügen
   und die Fragen beantworten (Enter übernimmt den Vorschlag):

   | Frage | Vorschlag | Möglich |
   |---|---|---|
   | Ordner für die Startlisten | `C:\DISAG-Import` | jeder vollständige Pfad |
   | Wann abrufen? | 1 = regelmäßig | 1 = bei der Anmeldung und alle N Minuten, 2 = nur einmal nach der Anmeldung, 3 = nur von Hand |
   | Alle wie viele Minuten | 2 | 1 bis 1440 (nur bei 1) |
   | Alte Startlisten löschen | ja | ja/nein |
   | Desktop-Verknüpfung „DISAG-Startlisten holen“ | ja | ja/nein |

   Später ändern, ohne den Schlüssel neu einzugeben:
   `powershell -ExecutionPolicy Bypass -File "$env:LOCALAPPDATA\Schuetzenmanager\disag-abruf.ps1" -Einstellungen`.
   Ohne Fragen, z. B. für mehrere Laptops: `-Einrichten -Ziel D:\Import -Modus intervall -Minuten 5 -Aufraeumen ja -Verknuepfung nein`.
   Die Einstellungen stehen in `%LOCALAPPDATA%\Schuetzenmanager\einstellungen.json`, das Protokoll in `abruf.log` daneben.
3. In OpticScore-Server einmal *Wettkampf → Import / Export → Wettkampfdaten importieren* öffnen, die Spalten eintragen
   und mit **Speichern** als Konfiguration „Schützenmanager“ ablegen:

   | Feld | Spalte | | Feld | Spalte |
   |---|---|---|---|---|
   | Vorname | E | | Wettkampfname | A |
   | Nachname | D | | Durchgang | B |
   | Vereinsname | F | | Stand | C |
   | Passnummer | L | | Disziplin | K |
   | Jahrgang | H | | Feldtrenner | `;` |
   | Geschlecht | I | | Haken | „Erste Zeile ignorieren“, „Anführungszeichen entfernen“ |

#### Einen Wettkampf in OpticScore übernehmen

1. *Wettkampf → Import / Export → Wettkampfdaten importieren*
2. Bei *Konfigurationen* **Schützenmanager** anklicken (eventuell nach unten scrollen). Alle Felder füllen sich.
3. **Durchsuchen** → die Datei des Wettkampfs doppelklicken. Der Ordner `C:\DISAG-Import` öffnet sich direkt.
4. **Start**. Unten erscheint „Found new competition …“ und eine Zeile je Schütze. Fenster schließen.
5. *Wettkampf → Öffnen* → Reiter **Einzelwettbewerbe** → der Wettkampf steht ganz oben (Datum = Zeitpunkt des Imports) → Öffnen.
6. Die Stände stehen unter *Wettkampf → Standbelegung* beim Durchgang mit Datum und Uhrzeit des Wettkampfs.

Aufstellung nach dem Import geändert? Wettkampf in OpticScore löschen (*Öffnen → Einzelwettbewerbe → Löschen*), in der
*Standbelegung* den alten Durchgang mit dem Papierkorb entfernen und neu importieren. Der Durchgang bleibt beim Löschen
des Wettkampfs sonst stehen.

OpticScore legt importierte Wettkämpfe immer als *Einzelwettbewerb* an. Einen Import als Rundenwettkampf oder einen
Import ganz ohne Klick bietet OpticScore (Stand Version 1.70) nicht an.

Der Schlüssel wird nur über HTTPS geschickt; `http://` lassen App und Programm nur für Adressen im eigenen Netz
(192.168.x.x, 10.x.x.x usw.) zu. Der Laptop braucht nur HTTPS zur Adresse der App (in UniFi gezielt freigeben, wenn er sonst kein Internet hat).
Der Schlüssel darf nur diese Startlisten lesen; in der App liegt nur sein SHA-256, am Laptop ist er per Windows (DPAPI)
verschlüsselt. Ein neuer Schlüssel macht den alten ungültig.

## Zwei-Faktor-Anmeldung

Für Admins ist ein zweiter Faktor Pflicht. Ohne ihn leitet die App auf die Seite *Sicherheit & Anmeldung* um. Den
letzten Faktor kann ein Admin nicht entfernen.

Wer als Admin ausgesperrt ist und keine Wiederherstellungscodes mehr hat:

```bash
cd /opt/schuetzenverein
docker compose exec -w /srv/app mannschaften flask --app app reset-2fa BENUTZERNAME
```

Danach mit Passwort anmelden und sofort neu einrichten.
