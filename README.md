<p align="center">
  <img src="app/static/img/icon-192.png" alt="Logo" width="110">
</p>

<h1 align="center">Mannschaftsverwaltung für den Schützenverein</h1>

<p align="center">
  Termine, Zu- und Absagen, Aufstellungen und Ringergebnisse – an einem Ort, für Handy, Tablet und PC.<br>
  <a href="https://github.com/AU-2007/Scheutzen-app/actions/workflows/tests.yml"><img src="https://github.com/AU-2007/Scheutzen-app/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
</p>

---

Schluss mit Terminlisten in der WhatsApp-Gruppe und Ergebniszetteln am Schießstand: Diese Web-App bündelt alles, was eine
Rundenwettkampf-Saison ausmacht. Mannschaftsführer sehen auf einen Blick, wer zugesagt hat, stellen die Mannschaft auf und
tragen die Ringe ein – Summe, Sieg oder Niederlage und Schnitte rechnet die App selbst. Schützen sagen mit einem Tipp zu,
bekommen eine Erinnerung aufs Handy und haben ihre Termine im eigenen Kalender.

Die App läuft auf eurem eigenen Server (Proxmox, VPS oder ein kleiner Rechner im Vereinsheim), kostet nichts und gibt keine
Daten an Dritte weiter.

> ⚠️ Nutzung auf eigene Gefahr – siehe [Haftungsausschluss](#haftungsausschluss).

**Das kann sie**

- 📅 **Termine** – Wettkämpfe und Trainings im Kalender, Import des Wettkampfplans aus dem RWK-Onlinemelder
- ✅ **Rückmeldungen** – Zusage, Vielleicht, Absage; Abwesenheiten (Urlaub) sagen automatisch ab
- 🎯 **Aufstellung & Ergebnisse** – Stamm- und Ersatzschützen, Ringe, Gegnerschützen, Standplan, DISAG-Dateien
- 📏 **RWK-Ordnung** – Einsätze und Bindung an höhere Mannschaften werden geprüft und gewarnt
- 📈 **Statistik** – Schnitt, Bestwert und Verlauf je Schütze, Disziplin und Saison
- 🔔 **Benachrichtigungen** – Push aufs Handy und Abo für Google-, Samsung-, Apple- und Outlook-Kalender
- 🔐 **Sicherheit** – Passkeys und Authenticator-App, Rollen, Schutz gegen gängige Angriffe
- 🛠️ **Wartung per Knopfdruck** – Updates, Sicherungen, Zurückrollen und Proxy direkt aus der App

## Inhalt

1. [Ablaufplan auf einen Blick](#ablaufplan-auf-einen-blick)
2. [Installation](#1-installation)
3. [Erste Einrichtung](#2-erste-einrichtung)
4. [Die Saison im Alltag](#3-die-saison-im-alltag)
5. [Von außen erreichbar machen](#4-von-außen-erreichbar-machen)
6. [Betrieb: Wartung, Sicherung, Updates](#5-betrieb-wartung-sicherung-updates)
7. [Rollen](#rollen)
8. [Funktionen im Detail](#funktionen-im-detail)
9. [Sicherheit](#sicherheit)
10. [Hilfe bei Problemen](#hilfe-bei-problemen)
11. [Für Entwickler](#für-entwickler)
12. [Haftungsausschluss](#haftungsausschluss)

## Ablaufplan auf einen Blick

```mermaid
flowchart LR
    A["1 · Installation<br/>ein Befehl"] --> B["2 · Erste Einrichtung<br/>Admin + 2FA, Verein,<br/>Mitglieder, Mannschaften"]
    B --> C["3 · Saison<br/>Plan importieren"]
    C --> D["Zu-/Absagen"] --> E["Aufstellung"] --> F["Ergebnis &<br/>RWK melden"]
    F -->|nächster Wettkampf| D
    F -->|Saisonende| G["Neue Saison<br/>anlegen"] --> C
    B --> H["4 · Von außen erreichbar<br/>Tunnel oder Caddy"]
    H --> I["5 · Betrieb<br/>Updates, Sicherungen,<br/>Überwachung"]
```

| Schritt | Wer | Dauer | Ergebnis |
|---|---|---|---|
| 1. Installation | Admin am Server | 10 Min. | Ein Befehl – App läuft, Startpasswort steht auf dem Bildschirm |
| 2. Erste Einrichtung | Admin in der App | 30–60 Min. | Mitglieder und Mannschaften angelegt |
| 3. Saison | Mannschaftsführer & Schützen | laufend | Termine, Aufstellungen, Ergebnisse |
| 4. Von außen erreichbar | Admin | 15 Min. | App über `https://eure-domain.de` erreichbar |
| 5. Betrieb | Admin | einmal einrichten | Updates, Sicherungen und Überwachung laufen von selbst |

## 1. Installation

**Voraussetzungen:** Ein Linux-Server mit Debian oder Ubuntu (Proxmox-LXC, VM oder VPS). Ein kleiner Server reicht.

### Mit einer Zeile installieren

```bash
curl -fsSL https://raw.githubusercontent.com/AU-2007/Scheutzen-app/main/install.sh | sudo bash
```

Das Skript fragt nach dem **Vereinsnamen** und danach, **wie die App erreichbar sein soll** (nur Heimnetz, Cloudflare
Tunnel oder eigene Domain mit HTTPS). Danach erledigt es alles selbst: Docker installieren (falls nötig), App nach
`/opt/schuetzenverein` holen, `.env` mit sicheren Zufallswerten anlegen, starten, Wartung, Sicherungen und automatische
Updates einrichten. Am Ende stehen **Adresse und Startpasswort** auf dem Bildschirm.

> Wer Skripte aus dem Internet nicht ungelesen ausführen möchte: erst ansehen, dann starten –
> `curl -fsSLO https://raw.githubusercontent.com/AU-2007/Scheutzen-app/main/install.sh && less install.sh && sudo bash install.sh`

<details>
<summary><b>Ohne Rückfragen installieren (z. B. für eigene Skripte)</b></summary>

```bash
curl -fsSL https://raw.githubusercontent.com/AU-2007/Scheutzen-app/main/install.sh | \
  sudo VEREIN_NAME="SV Musterdorf" MODUS=domain DOMAIN=app.sv-musterdorf.de EMAIL=admin@sv-musterdorf.de bash
```

`MODUS`: `heimnetz`, `tunnel` oder `domain`. Weitere Variablen: `INSTALL_DIR` (Standard `/opt/schuetzenverein`),
`BRANCH`, `SKIP_EINRICHTEN=1`.

</details>

<details>
<summary><b>Von Hand installieren</b></summary>

```bash
# 1. Code holen
git clone https://github.com/AU-2007/Scheutzen-app.git /opt/schuetzenverein
cd /opt/schuetzenverein

# 2. Einstellungen anlegen
cp .env.example .env
nano .env          # Vereinsname, SECRET_KEY (openssl rand -hex 32), Admin-Passwort und BIND_IP setzen

# 3. Datenordner anlegen (der Container läuft als Benutzer 1000)
mkdir -p data && chown 1000:1000 data && chmod 700 data

# 4. Starten
docker compose up -d --build

# 5. Wartung, Sicherungen und automatische Updates einrichten (einmalig, als root)
bash scripts/einrichten.sh
```

Danach ist die App unter `http://<BIND_IP>:8000` erreichbar. Melde dich mit dem Admin aus der `.env` an. Ist kein
`ADMIN_PASSWORD` gesetzt, steht ein zufälliges Startpasswort im Log: `docker compose logs | grep Startpasswort`.

</details>

> **Proxmox-LXC:** Für Docker im Container muss unter *Optionen → Features* die Option **Nesting** aktiviert sein.

<details>
<summary><b>Alle Einstellungen in der <code>.env</code></b></summary>

| Variable | Bedeutung |
|---|---|
| `VEREIN_NAME` | Name oben in der App |
| `SECRET_KEY` | Geheimer Schlüssel für Sitzungen, z. B. `openssl rand -hex 32` |
| `ADMIN_USER`, `ADMIN_PASSWORD` | Erster Admin; leer = Startpasswort im Log |
| `BIND_IP` | Auf welcher Adresse Port 8000 lauscht. `127.0.0.1`, wenn Tunnel oder Proxy auf demselben Server laufen |
| `COOKIE_SECURE` | `1`, sobald die App nur über HTTPS läuft |
| `TRUST_PROXY` | `1` hinter Cloudflare Tunnel oder Reverse Proxy (echte IP-Adressen im Protokoll) |
| `BACKUP_DIR` | Ziel der Sicherungen (Standard `/opt/backup`) |
| `BACKUP_KEEP_NEUBAU`, `BACKUP_KEEP_MANUELL`, `BACKUP_KEEP_TAGE` | Wie viele Sicherungen bleiben |
| `ALLOWED_HOSTS` | Nur diese Domains annehmen; setzt die Wartung bei Caddy „direkt“ automatisch |

</details>

## 2. Erste Einrichtung

1. **Admin absichern:** Beim ersten Login ein eigenes Passwort festlegen. Danach verlangt die App einen zweiten Faktor –
   einen **Passkey** (Fingerabdruck, Gesicht, Handy-PIN) oder eine **Authenticator-App**. Die Wiederherstellungscodes aufschreiben.
2. **Verein:** Unter *Verein* Name, Vereins-ID, Ort, Verband, Stände (LG/KK) und Minuten pro Durchgang eintragen und
   das eigene Vereinslogo hochladen.
3. **Mitglieder:** Unter *Benutzer* anlegen oder per CSV importieren (z. B. DISAG-Stammdaten-Export). Jeder bekommt ein
   Startpasswort und muss es beim ersten Login ändern.
4. **Mannschaften:** Anlegen, Disziplin wählen (LG, LP, KK …) und einen Mannschaftsführer zuweisen.
5. **Schützen zuordnen:** In der Mannschaft Stamm- und Ersatzschützen hinzufügen.
6. **Training (optional):** Unter *Termine → Trainingszeiten* feste Termine mit Anzahl der Stände anlegen.
7. **Mitglieder einladen:** Link zur App weitergeben. Tipp für alle: Unter *Profil* Push-Benachrichtigungen einschalten
   und den Kalender verbinden.

## 3. Die Saison im Alltag

```mermaid
sequenceDiagram
    participant MF as Mannschaftsführer
    participant App
    participant S as Schützen
    MF->>App: Wettkampfplan (.ics) aus dem RWK-Onlinemelder importieren
    App->>S: Termine im Kalender, Erinnerung bei offener Rückmeldung
    S->>App: Zusage / Vielleicht / Absage
    MF->>App: Aufstellung anhaken
    App->>S: „Du bist aufgestellt“
    MF->>App: Ringe eintragen (eigene + Gegner)
    App->>MF: Summe, Sieg/Niederlage, Ergebnis fertig zum Melden
```

| Wann | Wer | Was |
|---|---|---|
| Saisonbeginn | Admin | *Mannschaften → Neue Saison*: Mannschaften mit Schützen übernehmen, alte ins Archiv |
| Saisonbeginn | Mannschaftsführer | Wettkampfplan aus dem RWK-Onlinemelder importieren, RWK-Link hinterlegen |
| Vor jedem Wettkampf | Schützen | Zu- oder absagen (Erinnerung kommt automatisch 5 und 2 Tage vorher) |
| Vor jedem Wettkampf | Mannschaftsführer | Aufstellung festlegen – die App warnt bei Verstößen gegen die RWK-Ordnung |
| Am Wettkampftag | Mannschaftsführer | Standplan und DISAG-Dateien herunterladen |
| Nach dem Wettkampf | Mannschaftsführer | Ringe eintragen und das Ergebnis im RWK-Onlinemelder melden |
| Terminänderung | Mannschaftsführer | Verlegung beantragen, nach Zustimmung bestätigen – alle sagen neu zu |

## 4. Von außen erreichbar machen

Stellt die App **nie ohne HTTPS** ins Internet. Drei Wege, alle kostenlos:

| Weg | Wann sinnvoll | Einrichtung |
|---|---|---|
| **Cloudflare Tunnel** (empfohlen) | Server zu Hause, kein offener Port | Tunnel auf `http://localhost:8000` zeigen lassen, `BIND_IP=127.0.0.1`, `TRUST_PROXY=1`, `COOKIE_SECURE=1` |
| **Caddy hinter dem Tunnel** | Zusätzliche Regeln (z. B. Wartung nur aus dem Vereinsnetz) | In der App unter *Wartung → Caddy*, Tunnel-Ziel auf `http://localhost:8080` |
| **Caddy direkt** | VPS ohne Tunnel | In der App unter *Wartung → Caddy*: Domains + Zertifikat (Let's Encrypt automatisch) |

<details>
<summary><b>VPS mit Caddy von Hand einrichten</b></summary>

1. DNS: Einen A-Eintrag (z. B. `mannschaft.meinverein.de`) auf die IP des VPS setzen.
2. Firewall: Nur die Ports 22, 80 und 443 öffnen (`ufw allow OpenSSH; ufw allow 80; ufw allow 443/tcp; ufw allow 443/udp; ufw enable`).
3. Den [Einzeiler](#mit-einer-zeile-installieren) ausführen und **3 (eigene Domain)** wählen – fertig. Oder von Hand installieren und
4. in der App unter *Wartung → Caddy (Proxy)*: **Caddy benutzen**, **Direkt aus dem Internet**, Domain eintragen, Zertifikat
   **Automatisch** → *Übernehmen*. Nach etwa einer Minute ist die App unter `https://<DOMAIN>` erreichbar.

Im Modus „direkt“ ist die App nur über HTTPS und die eingetragenen Domains erreichbar: Aufrufe per IP werden abgebrochen,
Port 8000 lauscht nur noch lokal (`BIND_IP=127.0.0.1`) und die App nimmt nur die Domains an (`ALLOWED_HOSTS`).

</details>

## 5. Betrieb: Wartung, Sicherung, Updates

`scripts/einrichten.sh` (siehe [Installation](#1-installation)) richtet einmalig ein:

- **Automatische Linux-Sicherheitsupdates** jede Nacht, Neustart bei Kernel-Updates um 04:30
- **fail2ban** gegen SSH-Angriffe (Sperre ab 4 Fehlversuchen, bei Wiederholung bis 1 Woche)
- **Firewall** (ufw), begrenzte Docker-Logs
- **Zeitpläne:** Sicherung täglich 03:15, Update-Prüfung täglich 06:30, Wartung sonntags 04:00
- **Wartungsdienst**, der die Knöpfe der Wartungsseite ausführt

### Wartungsseite in der App

Admins finden unter **Menü → Wartung** (`/admin/wartung`):

- **Alles aktualisieren** – Sicherung, Linux-Updates, neue App-Version, Neubau und Prüfung in einem Lauf
- **Einzeln:** Auf Updates prüfen, Sicherung jetzt, Linux-Updates, App aktualisieren, Container neu bauen, Server neu starten
- **Zurückrollen** auf eine der letzten 15 App-Versionen, **Sicherung einspielen**
- **Caddy (Proxy):** an/aus, Tunnel oder direkt, Domains, Zertifikat, Regeln, Standardwerte
- **Status & Versionen** aller Pakete und Zeitpläne, neuere Versionen werden markiert

Die App selbst darf keine Befehle auf dem Server ausführen: Sie legt nur einen Auftrag ab, den der Wartungsdienst prüft.
Er kennt nur feste Aktionen, und es läuft immer nur ein Auftrag.

### Befehle auf dem Server

| Befehl | Was es tut |
|---|---|
| `./update.sh` | Neue Version holen, vorher sichern, neu bauen, Start prüfen – bei Fehler automatisch zurück. `--force`: neu bauen, `--rollback <commit>`: frühere Version |
| `./scripts/wartung.sh` | Alles auf einmal: Sicherung, Linux-Updates, Neubau, Aufräumen, Gesundheitscheck |
| `./scripts/status.sh` | Überblick: App, letzte Sicherung, Updates, Neustart nötig, Firewall, fail2ban, SSH |
| `./scripts/backup.sh` | Sicherung jetzt (Datenbank, Profilbilder, `.env`) |
| `./scripts/restore.sh` | Sicherungen anzeigen; mit Dateiname zurückspielen |
| `./scripts/linux-updates.sh` | Linux-Updates jetzt installieren |
| `./scripts/pruefen.sh` | Nur prüfen, ob es Updates gibt |

Jedes Update installiert die Python-Pakete höchstens einmal am Tag neu, damit Sicherheitsupdates von Flask, Pillow usw.
wirklich ankommen.

### Sicherungen

Vor **jedem Neubau** wird automatisch gesichert (die letzten 3 bleiben), dazu täglich (14 Tage) und manuell (letzte 5).
Am besten auf ein eigenes Laufwerk:

```bash
mkfs.ext4 /dev/sdb                      # nur bei einem neuen, leeren Laufwerk!
mkdir -p /mnt/backup
echo "UUID=$(blkid -s UUID -o value /dev/sdb) /mnt/backup ext4 defaults,nofail 0 2" >> /etc/fstab
mount -a
echo "BACKUP_DIR=/mnt/backup" >> /opt/schuetzenverein/.env
```

Kopiert die Sicherungen trotzdem ab und zu woandershin (NAS, PC), z. B. per `scp` oder `rsync`.

### Überwachung (kostenlos)

`https://<DOMAIN>/healthz` antwortet mit `ok`, solange App und Datenbank laufen (ohne Anmeldung, ohne Vereinsdaten).
Bei [UptimeRobot](https://uptimerobot.com) (Gratis-Tarif, alle 5 Minuten) einen HTTP(s)-Monitor darauf anlegen und die eigene
E-Mail als Alarm eintragen. Weil von außen geprüft wird, fällt auch ein Ausfall von Server oder Tunnel auf.

## Rollen

| Rolle | Was sie darf |
|---|---|
| **Admin** | Benutzer, Rollen, Mannschaften, Verein, Wartung – und alles, was ein Mannschaftsführer darf, bei jeder Mannschaft. Zwei-Faktor-Anmeldung ist Pflicht. Der Admin ist kein Schütze und sieht eine eigene Übersicht. |
| **Mannschaftsführer** | Bei den eigenen Mannschaften: Schützen zuordnen, Wettkämpfe anlegen, Aufstellung, Ringe, Verlegungen, Erinnerungen schicken |
| **Trainer** | Trainingszeiten und Sondertrainings anlegen und ändern, Trainings ausfallen lassen |
| **Schütze** | Termine ansehen, zu- und absagen, Abwesenheiten eintragen, eigene Ergebnisse und Statistik sehen |

Ein Mannschaftsführer kann auch selbst als Schütze in einer Mannschaft stehen.

## Funktionen im Detail

<details>
<summary><b>Termine, Training und Rückmeldungen</b></summary>

- **Termine filtern:** Unter dem Kalender nach Wettkämpfen, Training, offenen Rückmeldungen, Zusagen oder Aufstellungen.
- **Training:** Feste Termine (z. B. Dienstag und Freitag) mit Anzahl der Stände. Jeder sieht die nächsten vier Wochen mit
  freien Ständen und meldet sich mit Zusage, Später oder Absage. Sind alle Stände belegt, geht nur noch Absage. Laufen LG und
  KK gleichzeitig, bekommt das Training einen zweiten Bereich; Schützen wählen LG, KK oder egal.
- **Trainingsgruppen** (Admin): z. B. Jugend und Erwachsene. Mitglieder sehen nur ihre Trainings.
- **Abwesenheit** (Profil): Zeitraum eintragen – alle Wettkämpfe darin werden abgesagt, auch später angelegte.
- **Vergangene Wettkämpfe:** Änderungen nur nach Rückfrage, danach mit Hinweis „Nachträglich bearbeitet“.

</details>

<details>
<summary><b>Wettkampf: Aufstellung, Gegner, Standplan, DISAG</b></summary>

- **Aufstellung:** Oben stehen nur die Aufgestellten, die übrigen Schützen eingeklappt darunter.
- **Gegner** (Admin, Mannschaftsführer): Jeder Gegnerverein wird einmal angelegt, mit Ort, Mannschaften und Schützen. Ein
  RWK-Import verknüpft passende Gegner automatisch, doppelte lassen sich zusammenführen.
- **Gegnerschützen:** Aus der Gegnerliste, alle Stammschützen mit einem Klick oder frei. Die Summe des Gegners rechnet die App.
- **Standplan:** Verteilt Schützen auf die Stände, bei Bedarf auf mehrere Durchgänge, mit Startzeit. Von Hand änderbar, druckbar.
- **DISAG-FLEX-Datei:** Format wie die DISAG-Vorlage „SchuetzenMitVereinWaffenart“
  (`Ausweisnummer;Name;Vorname;Verein;Jahrgang;Waffenart;Geschlecht`, Semikolon, Windows-Zeichensatz). Waffenart aus der
  Disziplin der Mannschaft. Dieselbe Datei lässt sich als Schützen-Import einlesen.
- **DISAG-Startliste:** CSV mit Durchgang, Startzeit, Stand, Namen, Pass-Nr. usw. Spalten anpassbar (`DISAG_COLUMNS` in `app.py`).

</details>

<details>
<summary><b>RWK-Onlinemelder und RWK-Ordnung</b></summary>

Der RWK-Onlinemelder hat keine Schnittstelle. Die App bindet ihn so an:

- **Wettkampfplan importieren:** Im RWK-Onlinemelder die eigene Mannschaft wählen, über das Kalender-Symbol die `.ics`-Datei
  speichern und in der Mannschaft hochladen. Die App erkennt eure Mannschaft (auch bei Tippfehlern), übernimmt Klasse und
  Saison und legt auf Wunsch alle Gegner mit Schießstand-Adresse an. Ein erneuter Import aktualisiert statt zu verdoppeln.
- **Termin verlegen:** Antragstext für Gegner und Rundenwettkampfleiter, nach Zustimmung *Bestätigt* – alle sagen neu zu.
- **Ergebnis melden:** Das Ergebnis steht fertig zum Abtippen bereit, mit Knopf zum RWK-Onlinemelder.
- **RWK-Ordnung (Abschnitt VII):** Einsätze pro Saison, Bindung an höhere Mannschaften, höchstens 10 bzw. 12 Einsätze,
  Relegation zählt nicht. Die App warnt bei der Aufstellung; Ausnahmen lassen sich je Saison eintragen.

</details>

<details>
<summary><b>Profil, Statistik, Kalender und Benachrichtigungen</b></summary>

- **Profil** (Menü oben rechts): Profilbild, Passwort, hell/dunkel, Akzentfarbe, Abwesenheit, Benachrichtigungen.
- **Statistik:** Schnitt, Bestwert, letzte 5 und Verlauf als Kurve je Disziplin und Saison.
- **Push-Benachrichtigungen:** Erinnerung bei offener Rückmeldung (Tage unter *Verein* einstellbar) und Nachricht bei
  Aufstellung. Auf dem iPhone die App vorher zum Home-Bildschirm hinzufügen.
- **Handy-Kalender** (*Profil → Kalender verbinden*), die Seite erkennt das Gerät:
  - **iPhone/iPad/Mac:** „Zum Kalender hinzufügen“ → „Abonnieren“.
  - **Samsung/Android:** „Mit Google-Kalender verbinden“. Danach in der Google-Kalender-App unter Einstellungen beim Kalender
    **„Synchronisieren“ einschalten**, dann erscheinen die Termine auch im Samsung-Kalender.
  - **PC:** Google Kalender oder Outlook.
  - Ohne Abo: Nach jeder Zusage erscheint **„📅 In meinen Kalender eintragen“** für diesen einen Termin.
- **Vereinslogo:** Mitgeliefert wird ein neutrales Logo. Unter *Verein → Logo* lädt der Admin das eigene Wappen hoch. Es
  wird nur auf dem eigenen Server gespeichert (`data/logo/`, mit den Sicherungen) und erscheint überall in der App.

</details>

<details>
<summary><b>Benutzerverwaltung und Admin-Übersicht</b></summary>

- **Viele auf einmal:** Nach Verein, Rolle, Mannschaft, Gruppe oder „nie angemeldet“ filtern, anhaken und sperren,
  entsperren, Rolle ändern oder löschen.
- **Sperren:** Sofort auf allen Geräten abgemeldet, Ergebnisse bleiben. Richtig bei Austritt oder Pause.
- **Endgültig löschen:** Zeigt vorher, was mit gelöscht wird; Benutzername muss eingetippt werden.
- **Admin-Übersicht:** Wer online ist, letzte Anmeldungen inkl. Fehlversuche, Fehlerprotokoll, Serverdaten,
  Datenbank-Backup, offene Aufgaben. Protokolle werden nach 90 Tagen gelöscht.

</details>

## Sicherheit

- Passwörter nur als Hash, Mindestlänge 8, Pflicht zum Ändern beim ersten Login
- **Zwei-Faktor-Anmeldung** für alle wählbar, für Admins Pflicht: Passkeys, Authenticator-App, 10 Wiederherstellungscodes
- Sperre nach 10 Fehlversuchen in 10 Minuten, pro IP und pro Benutzername
- Sitzungen stehen auch in der Datenbank: Abmelden und Passwortwechsel machen kopierte Cookies ungültig
- Schutz gegen gefälschte Formulare (CSRF), Cross-Site-Scripting, SQL-Injection, offene Weiterleitungen
- Sicherheits-Header (Content-Security-Policy, Clickjacking-Schutz, kein Caching persönlicher Seiten, HSTS)
- Profilbilder werden geprüft und neu gespeichert, nur gängige Bildformate, Uploads höchstens 10 MB
- Container ohne Root und mit schreibgeschütztem Dateisystem; Wartungsskripte folgen keinen Symlinks (`scripts/safeio.py`)
- Kalender-Abo-Links mit 256 Bit Zufall, jederzeit erneuerbar
- Push nur an die bekannten Push-Dienste, Inhalt verschlüsselt (RFC 8291)
- Angriffstests laufen bei jedem Push automatisch mit (`tests/test_liste.py`, `tests/test_rundum.py`)

**Checkliste vor dem Livegang**

- [ ] `SECRET_KEY` mit `openssl rand -hex 32` gesetzt
- [ ] Starkes `ADMIN_PASSWORD` (oder das erzeugte aus dem Log)
- [ ] Nur über HTTPS erreichbar, `COOKIE_SECURE=1` und `TRUST_PROXY=1`
- [ ] `BIND_IP=127.0.0.1` – Port 8000 nie direkt ins Internet
- [ ] Server in einem eigenen VLAN/DMZ
- [ ] Sicherungen eingerichtet, `data/` und Sicherungsordner mit `chmod 700`
- [ ] Mitglieder informiert, dass Anmeldungen mit IP und Gerät 90 Tage protokolliert werden

## Hilfe bei Problemen

| Problem | Lösung |
|---|---|
| **Passwort vergessen** | Admin öffnet den Benutzer, setzt ein neues Passwort; beim nächsten Login muss es geändert werden. |
| **Handy verloren (2FA)** | Mitglieder: Admin → Benutzer → Zugang → **2FA zurücksetzen**. Admin selbst: `docker compose exec -w /srv/app mannschaften flask --app app reset-2fa BENUTZERNAME`, danach neu einrichten. |
| **Konto vorübergehend gesperrt** | Nach 10 falschen Passwörtern 10 Minuten Sperre; der Admin kann sie in der Benutzerliste sofort aufheben. |
| **Kalender bleibt am Handy leer** | In der Google-Kalender-App beim Kalender „Synchronisieren“ einschalten. |
| **Keine Push-Nachrichten** | Im Profil auf diesem Gerät neu einschalten und „Test-Nachricht schicken“; iPhone: App zum Home-Bildschirm hinzufügen. |
| **Passkey-Fehler „tabs.update“ in Firefox** | Kommt von einem Passwort-Manager (z. B. Bitwarden): dort die Passkey-Funktion ausschalten oder Chrome nehmen. |
| **Update kaputt** | *Wartung → Zurückrollen* oder `./update.sh --rollback <commit>`; Daten mit *Sicherung einspielen*. |
| **Weitere Anleitungen** | In der App unter *Profil → Anleitungen*, passend zur eigenen Rolle. |

## Für Entwickler

**Aufbau:** Flask 3 + SQLite + Jinja2, ausgeliefert mit gunicorn in einem Docker-Container. Kein Build-Schritt, kein
JavaScript-Framework.

```
app/            App (app.py), Vorlagen, Styles, Skripte, sicherheit.py (2FA), webpush.py
scripts/        Wartung auf dem Server: Runner, Sicherung, Updates, Caddy (proxy.py)
tests/          Alle Tests, inkl. Angriffstests
update.sh       Update mit Sicherung und automatischem Rückfall
```

```bash
python3 tests/run_all.py              # App-Tests
sudo python3 tests/run_all.py --root  # zusätzlich Wartungsskripte
```

Bei jedem Push laufen alle Tests automatisch auf GitHub (Reiter „Actions“). `.env` und `data/` stehen in der `.gitignore`
und landen nie im Repository.

## Haftungsausschluss

Diese Software ist ein privates, ehrenamtliches Projekt und wird kostenlos und **ohne jede Gewährleistung** zur Verfügung
gestellt – so, wie sie ist. Es gibt keine Zusage, dass sie fehlerfrei, sicher, dauerhaft verfügbar oder für einen bestimmten
Zweck geeignet ist.

Die Nutzung, die Installation und der Betrieb erfolgen **auf eigene Gefahr und in eigener Verantwortung**. Der Autor haftet
nicht für Schäden jeglicher Art, die durch die Nutzung oder Nichtnutzung entstehen oder entstehen könnten, insbesondere nicht für:

- Verlust oder Beschädigung von Daten (sichert eure Daten regelmäßig und unabhängig von dieser App),
- Sicherheitsvorfälle, unbefugte Zugriffe oder Ausfälle des Servers,
- Schäden an Server, Betriebssystem oder anderer Software, z. B. durch Updates oder Wartungsskripte,
- falsche, unvollständige oder verspätete Termine, Aufstellungen, Ergebnisse oder Meldungen (z. B. an den
  RWK-Onlinemelder) sowie daraus folgende Wertungen, Strafen oder Kosten,
- Folgeschäden und entgangenen Nutzen.

Dies gilt, soweit gesetzlich zulässig. Unberührt bleibt die Haftung bei Vorsatz und grober Fahrlässigkeit sowie bei
Verletzung von Leben, Körper oder Gesundheit.

Wer die App betreibt, ist selbst **Verantwortlicher im Sinne der DSGVO** für die dort gespeicherten personenbezogenen
Daten (Namen, Pass-Nummern, Ergebnisse, Anmeldeprotokolle) und muss die Mitglieder entsprechend informieren.

Die App steht in keiner Verbindung zu Schützenverbänden, zum RWK-Onlinemelder, zu DISAG, Cloudflare oder anderen genannten
Anbietern. Genannte Namen und Marken gehören ihren jeweiligen Inhabern.
