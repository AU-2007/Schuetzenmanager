# Installation

Du brauchst einen Linux-Server mit **Debian oder Ubuntu**. Das kann ein Proxmox-LXC sein, eine VM oder ein gemieteter
VPS. Ein kleiner Server reicht. Docker musst du nicht vorher installieren.

## Mit einer Zeile

```bash
curl -fsSL https://raw.githubusercontent.com/AU-2007/Schuetzenmanager/main/install.sh | sudo bash
```

Das Skript stellt zwei Fragen:

1. **Name des Vereins**
2. **Wie die App erreichbar sein soll**
   - *Nur im Heimnetz:* Die App läuft unter `http://<Server-IP>:8000`. Gut zum Ausprobieren.
   - *Über einen Cloudflare Tunnel:* Empfohlen für einen Server zu Hause, weil kein Port offen sein muss.
   - *Über eine eigene Domain:* Für einen Cloud-Server. Caddy holt automatisch ein HTTPS-Zertifikat.

Danach läuft alles von selbst: Docker installieren (falls nötig), App nach `/opt/schuetzenverein` holen, `.env` mit
Zufallswerten anlegen, starten, Wartung und Sicherungen einrichten. Zum Schluss stehen **Adresse und Startpasswort** auf
dem Bildschirm. Notiere das Passwort, es wird nicht noch einmal angezeigt.

Ist die App schon installiert, bricht das Skript ab und ändert nichts. Aktualisiert wird dann mit `./update.sh`.

### Erst lesen, dann starten

```bash
curl -fsSLO https://raw.githubusercontent.com/AU-2007/Schuetzenmanager/main/install.sh
less install.sh
sudo bash install.sh
```

### Ohne Rückfragen

```bash
curl -fsSL https://raw.githubusercontent.com/AU-2007/Schuetzenmanager/main/install.sh | \
  sudo VEREIN_NAME="SV Musterdorf" MODUS=domain DOMAIN=app.sv-musterdorf.de EMAIL=admin@sv-musterdorf.de bash
```

| Variable | Bedeutung |
|---|---|
| `VEREIN_NAME` | Name des Vereins |
| `MODUS` | `heimnetz`, `tunnel` oder `domain` |
| `DOMAIN`, `EMAIL` | nur bei `domain`; die E-Mail ist optional |
| `INSTALL_DIR` | Zielordner, Standard `/opt/schuetzenverein` |
| `BRANCH` | Git-Branch, Standard `main` |
| `SKIP_EINRICHTEN=1` | Wartung, Firewall und Zeitpläne nicht einrichten |

## Von Hand

```bash
git clone https://github.com/AU-2007/Schuetzenmanager.git /opt/schuetzenverein
cd /opt/schuetzenverein
cp .env.example .env
nano .env                       # siehe Tabelle unten
mkdir -p data && chown 1000:1000 data && chmod 700 data
docker compose up -d --build
bash scripts/einrichten.sh      # Wartung, Sicherungen, Firewall, automatische Updates
```

Ist kein `ADMIN_PASSWORD` gesetzt, steht ein zufälliges Startpasswort im Log:
`docker compose logs | grep Startpasswort`

## Die `.env`

| Variable | Bedeutung |
|---|---|
| `VEREIN_NAME` | Name oben in der App |
| `SECRET_KEY` | Geheimer Schlüssel für Sitzungen: `openssl rand -hex 32` |
| `ADMIN_USER`, `ADMIN_PASSWORD` | Erster Admin. Wird nur beim allerersten Start angelegt |
| `BIND_IP` | Wo Port 8000 lauscht. `127.0.0.1`, wenn Tunnel oder Proxy auf demselben Server laufen |
| `COOKIE_SECURE` | `1`, sobald die App nur noch über HTTPS läuft |
| `TRUST_PROXY` | `1` hinter Cloudflare Tunnel oder Reverse Proxy |
| `BACKUP_DIR` | Ordner für Sicherungen, Standard `/opt/backup` |
| `BACKUP_KEEP_TAGE`, `BACKUP_KEEP_NEUBAU`, `BACKUP_KEEP_MANUELL` | Wie viele Sicherungen bleiben |
| `ALLOWED_HOSTS` | Nur diese Domains annehmen. Setzt die Wartung bei Caddy „direkt“ selbst |

## Proxmox-LXC

Docker läuft in einem LXC nur, wenn unter *Optionen → Features* **Nesting** aktiv ist. Das Installationsskript erkennt
den Fall und sagt Bescheid.

Weiter mit der [Ersten Einrichtung](Erste-Einrichtung).
