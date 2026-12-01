#!/usr/bin/env bash
# Erstinstallation der Mannschaftsverwaltung – mit einer Zeile:
#
#   curl -fsSL https://raw.githubusercontent.com/AU-2007/Schuetzenmanager/main/install.sh | sudo bash
#
# Fragt nach Vereinsname und Erreichbarkeit, installiert Docker (falls nötig), holt die App nach /opt/schuetzenverein,
# erzeugt eine sichere .env, startet alles und richtet Wartung, Sicherungen und automatische Updates ein.
#
# Ohne Rückfragen (z. B. für Skripte) – alle Werte per Umgebungsvariable:
#   curl -fsSL …/install.sh | sudo VEREIN_NAME="SV Musterdorf" MODUS=domain DOMAIN=app.sv-musterdorf.de EMAIL=admin@sv-musterdorf.de bash
#   MODUS: heimnetz (Port 8000 im lokalen Netz) | tunnel (Cloudflare Tunnel) | domain (eigene Domain mit HTTPS über Caddy)
#
# Weitere Variablen: INSTALL_DIR (Standard /opt/schuetzenverein), REPO_URL, BRANCH, SKIP_EINRICHTEN=1
set -euo pipefail

INSTALL_DIR="${INSTALL_DIR:-/opt/schuetzenverein}"
REPO_URL="${REPO_URL:-https://github.com/AU-2007/Schuetzenmanager.git}"
BRANCH="${BRANCH:-main}"

if [ -t 1 ]; then G=$'\e[1;32m'; Y=$'\e[1;33m'; R=$'\e[1;31m'; B=$'\e[1m'; N=$'\e[0m'; else G= Y= R= B= N=; fi
info() { echo "${G}==>${N} $*"; }
warn() { echo "${Y}!!${N} $*"; }
fail() { echo "${R}Fehler:${N} $*" >&2; exit 1; }

# Rückfragen kommen auch bei "curl … | bash" an, weil von /dev/tty gelesen wird. Ohne Terminal: Standardwert.
ask() {   # ask VARIABLE "Frage" "Standard"
  local var="$1" q="$2" def="${3:-}" ans=""
  if [ -n "${!var:-}" ]; then return; fi
  if { exec 3</dev/tty; } 2>/dev/null; then
    read -r -u 3 -p "$q${def:+ [$def]}: " ans || true
    exec 3<&-
  fi
  printf -v "$var" '%s' "${ans:-$def}"
}

echo
echo "${B}Mannschaftsverwaltung für den Schützenverein – Installation${N}"
echo

# ---------------------------------------------------------------- Prüfungen
[ "$(id -u)" -eq 0 ] || fail "Bitte als root starten (mit sudo)."
command -v apt-get >/dev/null || fail "Dieses Skript unterstützt Debian und Ubuntu (apt). Andere Systeme: siehe README, manuelle Installation."
# Nur ein vollständiges .env zählt als „installiert“ (ein abgebrochener Lauf kann eine leere Datei hinterlassen)
if [ -f "$INSTALL_DIR/.env" ] && grep -q '^SECRET_KEY=[0-9a-f]\{64\}$' "$INSTALL_DIR/.env"; then
  info "Die App ist in $INSTALL_DIR schon installiert. Aktualisieren mit:  cd $INSTALL_DIR && ./update.sh"
  exit 0
fi

# ---------------------------------------------------------------- Rückfragen
ask VEREIN_NAME "Name des Vereins" "Schützenverein Musterdorf"
# $, ` " und \ entfernen: Docker Compose würde $… in der .env als Variable lesen
VEREIN_NAME="$(printf '%s' "$VEREIN_NAME" | tr -d '\r\n$`"\\' | cut -c1-80)"
[ -n "$VEREIN_NAME" ] || fail "Der Vereinsname darf nicht leer sein."
if [ -z "${MODUS:-}" ]; then
  echo
  echo "Wie sollen die Mitglieder die App erreichen?"
  echo "  1) Nur im Heimnetz (http://<Server-IP>:8000) – zum Ausprobieren"
  echo "  2) Über einen Cloudflare Tunnel (empfohlen für Server zu Hause, kein offener Port)"
  echo "  3) Über eine eigene Domain mit HTTPS (z. B. Cloud-Server; Ports 80/443 offen)"
  ask WAHL "Auswahl 1, 2 oder 3" "1"
  case "$WAHL" in 1) MODUS=heimnetz ;; 2) MODUS=tunnel ;; 3) MODUS=domain ;; *) fail "Bitte 1, 2 oder 3 wählen." ;; esac
fi
case "$MODUS" in heimnetz|tunnel|domain) ;; *) fail "MODUS muss heimnetz, tunnel oder domain sein." ;; esac
if [ "$MODUS" = domain ]; then
  ask DOMAIN "Domain (muss per DNS auf diesen Server zeigen)" ""
  DOMAIN="$(printf '%s' "$DOMAIN" | tr 'A-Z' 'a-z' | sed -E 's#^https?://##; s#/.*$##')"
  [[ "$DOMAIN" =~ ^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$ ]] || fail "„$DOMAIN“ ist keine gültige Domain."
  ask EMAIL "E-Mail für Zertifikats-Warnungen (optional, Enter = keine)" ""
  if [ -n "$EMAIL" ] && ! [[ "$EMAIL" =~ ^[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+\.)+[A-Za-z]{2,63}$ ]]; then fail "Die E-Mail-Adresse ist ungültig."; fi
fi

# ---------------------------------------------------------------- Pakete und Docker
info "Pakete installieren (git, curl, openssl, python3)"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq git curl openssl ca-certificates python3 >/dev/null

if ! command -v docker >/dev/null; then
  info "Docker installieren (offizielles Skript von get.docker.com)"
  curl -fsSL https://get.docker.com | sh >/dev/null
fi
if ! docker info >/dev/null 2>&1; then
  if [ "$(systemd-detect-virt 2>/dev/null || true)" = lxc ]; then
    fail "Docker startet nicht. In Proxmox beim LXC unter Optionen → Features „Nesting“ (und „keyctl“) aktivieren, Container neu starten und das Skript erneut ausführen."
  fi
  systemctl enable --now docker >/dev/null 2>&1 || true
  docker info >/dev/null 2>&1 || fail "Docker läuft nicht. Prüfe: systemctl status docker"
fi
docker compose version >/dev/null 2>&1 || fail "Docker Compose fehlt. Installiere das Paket docker-compose-plugin."

# ---------------------------------------------------------------- App holen
if [ -d "$INSTALL_DIR/.git" ]; then
  info "App-Ordner $INSTALL_DIR gibt es schon – hole den aktuellen Stand"
  git -C "$INSTALL_DIR" pull -q --ff-only
elif [ -e "$INSTALL_DIR" ] && [ -n "$(ls -A "$INSTALL_DIR" 2>/dev/null)" ]; then
  fail "$INSTALL_DIR ist nicht leer. Bitte leeren oder INSTALL_DIR=/anderer/ordner setzen."
else
  info "App nach $INSTALL_DIR holen"
  git clone -q --branch "$BRANCH" "$REPO_URL" "$INSTALL_DIR"
fi
cd "$INSTALL_DIR"
chmod +x update.sh scripts/*.sh 2>/dev/null || true

# ---------------------------------------------------------------- Einstellungen (.env)
info "Einstellungen mit sicheren Zufallswerten anlegen"
ADMIN_PW="$(openssl rand -base64 18 | tr -d '/+=' | cut -c1-16)"
case "$MODUS" in
  heimnetz) BIND=0.0.0.0;   SECURE=0; PROXY=0 ;;
  tunnel)   BIND=127.0.0.1; SECURE=1; PROXY=1 ;;
  domain)   BIND=127.0.0.1; SECURE=1; PROXY=1 ;;
esac
# Werte mit python3 setzen: Sonderzeichen im Vereinsnamen können so nichts kaputt machen
umask 077
VEREIN_NAME="$VEREIN_NAME" SECRET="$(openssl rand -hex 32)" ADMIN_PW="$ADMIN_PW" BIND="$BIND" SECURE="$SECURE" PROXY="$PROXY" \
python3 -I - .env.example .env <<'PY'
import os, sys
# Halbe Umlaute (z. B. „ü“ per Rücktaste nur zur Hälfte gelöscht oder von cut abgeschnitten) entfernen statt abzustürzen
name = os.environb[b"VEREIN_NAME"].decode("utf-8", "ignore").strip() or "Schützenverein"
vals = {"VEREIN_NAME": name, "SECRET_KEY": os.environ["SECRET"], "ADMIN_USER": "admin",
        "ADMIN_PASSWORD": os.environ["ADMIN_PW"], "BIND_IP": os.environ["BIND"],
        "COOKIE_SECURE": os.environ["SECURE"], "TRUST_PROXY": os.environ["PROXY"]}
out = []
for line in open(sys.argv[1], encoding="utf-8").read().splitlines():
    key = line.split("=", 1)[0]
    out.append(f"{key}={vals.pop(key)}" if key in vals and not line.startswith("#") else line)
out += [f"{k}={v}" for k, v in vals.items()]
open(sys.argv[2] + ".tmp", "w", encoding="utf-8").write("\n".join(out) + "\n")
os.replace(sys.argv[2] + ".tmp", sys.argv[2])   # erst fertig schreiben, dann umbenennen: kein halbes .env
PY
chmod 600 .env
umask 022
mkdir -p data && chown 1000:1000 data && chmod 700 data

# ---------------------------------------------------------------- Starten
info "App bauen und starten (dauert beim ersten Mal 1–3 Minuten)"
docker compose up -d --build --quiet-pull >/dev/null
ok=0
for _ in $(seq 1 60); do
  if curl -fsS -m 3 http://127.0.0.1:8000/healthz 2>/dev/null | grep -q ok; then ok=1; break; fi
  sleep 3
done
[ "$ok" = 1 ] || fail "Die App antwortet nicht. Log ansehen: cd $INSTALL_DIR && docker compose logs --tail 50"
# Das Startpasswort wird nur beim allerersten Start gebraucht und muss beim ersten Login geändert werden
sed -i 's/^ADMIN_PASSWORD=.*/ADMIN_PASSWORD=/' .env

if [ "${SKIP_EINRICHTEN:-0}" != 1 ]; then
  info "Wartung, Sicherungen, Firewall und automatische Updates einrichten"
  bash scripts/einrichten.sh || warn "Einrichten hatte ein Problem – später erneut: bash $INSTALL_DIR/scripts/einrichten.sh"
fi

if [ "$MODUS" = domain ]; then
  info "Caddy mit HTTPS für $DOMAIN einrichten"
  python3 -I scripts/proxy.py "1|direkt|1|20||$DOMAIN|auto|${EMAIL:-}" \
    || warn "Caddy ließ sich noch nicht einrichten. Später in der App unter Wartung → Caddy (Proxy) erneut versuchen."
fi

# ---------------------------------------------------------------- Fertig
IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
case "$MODUS" in
  heimnetz) URL="http://${IP:-<Server-IP>}:8000" ;;
  tunnel)   URL="https://<eure-domain> (nach Einrichtung des Tunnels)" ;;
  domain)   URL="https://$DOMAIN" ;;
esac
echo
echo "${G}${B}Fertig! Die App läuft.${N}"
echo
echo "  Adresse:        $URL"
echo "  Benutzer:       admin"
echo "  Startpasswort:  ${B}$ADMIN_PW${N}   (jetzt notieren – wird nicht noch einmal angezeigt)"
echo
echo "Beim ersten Login legst du ein eigenes Passwort fest und richtest einen zweiten Faktor ein (Passkey oder App)."
case "$MODUS" in
  heimnetz)
    echo "Hinweis: Port 8000 nur im Heimnetz nutzen und NICHT im Router freigeben. Für den Zugriff von unterwegs"
    echo "später einen Cloudflare Tunnel oder eine Domain einrichten (siehe README)." ;;
  tunnel)
    echo "Jetzt den Cloudflare Tunnel einrichten (kostenlos):"
    echo "  1. one.dash.cloudflare.com → Networks → Tunnels → Create a tunnel (Cloudflared)"
    echo "  2. Den angezeigten Befehl für Debian/Ubuntu auf DIESEM Server ausführen"
    echo "  3. Public Hostname: eure Domain → Service HTTP → localhost:8000"
    echo "Bis dahin ist die App nur auf diesem Server erreichbar." ;;
  domain)
    echo "Die Domain muss per DNS (A-Eintrag) auf diesen Server zeigen, Ports 80 und 443 müssen offen sein."
    echo "Zertifikatsstatus: in der App unter Wartung → Caddy (Proxy)." ;;
esac
echo
echo "Aktualisieren:  cd $INSTALL_DIR && ./update.sh   ·   oder in der App unter Wartung → Alles aktualisieren"
