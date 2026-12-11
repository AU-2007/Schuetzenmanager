"""UniFi-Abgleich fürs Handbuch: liest Geräte, Ports und verbundene Geräte über die offizielle UniFi Network API
(Integration v1, nur lesend, API-Schlüssel) und baut daraus eine Handbuch-Seite in Markdown.

Erreichbar entweder direkt (https://<Konsole>/proxy/network/integration) oder über die UniFi-Cloud
(https://api.ui.com/v1/connector/consoles/<Konsolen-ID>/proxy/network/integration), wenn die Konsole
hinter Mobilfunk/CGNAT nicht direkt erreichbar ist.
"""
import ipaddress
import json
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request

import handbuch_md as MD

TIMEOUT = 20
PAGE = 200          # Einträge je Abfrage (Maximum der API)
MAX_PAGES = 25


class SyncError(Exception):
    pass


def check_url(url):
    """Nur https (http nur für localhost, z. B. in Tests). Gibt die Adresse ohne / am Ende zurück."""
    url = (url or "").strip().rstrip("/")
    p = urllib.parse.urlsplit(url)
    if not p.netloc or p.username or p.password or p.query or p.fragment:
        raise SyncError("Bitte eine vollständige Adresse eingeben, z. B. https://192.168.1.1/proxy/network/integration")
    if p.scheme != "https" and not (p.scheme == "http" and p.hostname in ("127.0.0.1", "localhost")):
        raise SyncError("Die Adresse muss mit https:// beginnen.")
    return url


class Client:
    def __init__(self, base, key, verify=True):
        self.base = check_url(base)
        if not key or not re.fullmatch(r"[\w\-.~+/=]{8,200}", key):
            raise SyncError("Der API-Schlüssel fehlt oder sieht nicht richtig aus.")
        self.key = key
        self.ctx = None
        if self.base.startswith("https://"):
            self.ctx = ssl.create_default_context()
            if not verify:                         # eigene Konsolen haben oft ein selbst ausgestelltes Zertifikat
                self.ctx.check_hostname = False
                self.ctx.verify_mode = ssl.CERT_NONE

    def get(self, path, **params):
        url = self.base + path + ("?" + urllib.parse.urlencode(params) if params else "")
        req = urllib.request.Request(url, headers={"X-API-Key": self.key, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT, context=self.ctx) as r:
                data = r.read(20 * 1024 * 1024)
        except urllib.error.HTTPError as e:
            cloud = "api.ui.com" in self.base
            if e.code == 401:
                raise SyncError("UniFi lehnt den API-Schlüssel ab (Fehler 401: Schlüssel unbekannt). "
                                + ("Über api.ui.com braucht es einen Schlüssel aus unifi.ui.com → API, nicht aus "
                                   "Network → Integrations der Konsole." if cloud else "Schlüssel aus Network → Integrations der Konsole nehmen."))
            if e.code == 403:
                raise SyncError("UniFi lehnt den API-Schlüssel ab (Fehler 403: keine Berechtigung). "
                                + ("Der Schlüssel gilt nur für Konsolen, die dem Konto gehören, mit dem er erstellt wurde. "
                                   "Schlüssel mit dem Besitzer-Konto der Konsole erstellen oder die Konsole im eigenen Netz "
                                   "direkt ansprechen." if cloud else "Das Konto hat auf dieser Konsole keine Rechte."))
            if e.code == 404:
                raise SyncError("Adresse nicht gefunden. Ist die Network-App aktuell und die Adresse richtig?")
            raise SyncError(f"UniFi antwortet mit Fehler {e.code}.")
        except ssl.SSLError:
            raise SyncError("Zertifikat ungültig. Bei einer Konsole im eigenen Netz „Zertifikat nicht prüfen“ wählen.")
        except (urllib.error.URLError, OSError, ValueError):
            raise SyncError("UniFi ist nicht erreichbar. Adresse und Internetverbindung prüfen.")
        try:
            return json.loads(data.decode("utf-8"))
        except ValueError:
            raise SyncError("UniFi hat keine gültige Antwort geschickt.")

    def all(self, path):
        out = []
        for i in range(MAX_PAGES):
            d = self.get(path, offset=i * PAGE, limit=PAGE)
            items = d.get("data") if isinstance(d, dict) else d
            if not isinstance(items, list):
                raise SyncError("Unerwartete Antwort von UniFi.")
            out += [x for x in items if isinstance(x, dict)]
            total = d.get("totalCount") if isinstance(d, dict) else None
            if len(items) < PAGE or (isinstance(total, int) and len(out) >= total):
                break
        return out


def fetch(base, key, verify=True, site=""):
    """Alles Nötige abholen. Wirft SyncError mit verständlicher Meldung."""
    c = Client(base, key, verify)
    sites = c.all("/v1/sites")
    if not sites:
        raise SyncError("Keine Site gefunden.")
    want = (site or "").strip().lower()
    s = next((x for x in sites if want and want in (str(x.get("id", "")).lower(), str(x.get("name", "")).lower(),
                                                    str(x.get("internalReference", "")).lower())), sites[0])
    sid = urllib.parse.quote(str(s.get("id", "")), safe="")
    devices = c.all(f"/v1/sites/{sid}/devices")
    details = {}
    for d in devices[:200]:
        did = urllib.parse.quote(str(d.get("id", "")), safe="")
        try:
            details[d.get("id")] = c.get(f"/v1/sites/{sid}/devices/{did}")
        except SyncError:
            details[d.get("id")] = {}
    clients = c.all(f"/v1/sites/{sid}/clients")
    return {"site": s.get("name") or s.get("id"), "devices": devices, "details": details, "clients": clients}


def parse_networks(text):
    """Zeilen „Name = 192.168.1.0/24“ (oder nur das Subnetz) -> [(Name, Netz)]. Ungültige Zeilen -> SyncError."""
    nets = []
    for n, line in enumerate((text or "").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, _, cidr = line.rpartition("=") if "=" in line else ("", "", line)
        try:
            net = ipaddress.ip_network(cidr.strip(), strict=False)
        except ValueError:
            raise SyncError(f"Zeile {n}: „{line[:40]}“ ist kein gültiges Netz (Beispiel: Kameras = 192.168.40.0/24).")
        nets.append((name.strip()[:60] or str(net), net))
    return nets[:50]


def _ip(v):
    try:
        return ipaddress.ip_address(str(v or "").strip())
    except ValueError:
        return None


def _ipkey(ip):
    return (0, ip.version, int(ip)) if ip is not None else (1, 0, 0)


def _t(v, limit=80):
    """Wert für eine Tabellenzelle: Text, ohne Formatierungszeichen."""
    v = " ".join(str(v if v is not None else "").split())[:limit]
    return MD.md_escape(v) if v else "–"


def _speed(mbps):
    if not isinstance(mbps, (int, float)) or mbps <= 0:
        return "–"
    return f"{mbps / 1000:g} Gbit/s" if mbps >= 1000 else f"{mbps:g} Mbit/s"


STATE = {"ONLINE": "online", "OFFLINE": "offline", "UP": "verbunden", "DOWN": "frei", "PENDING_ADOPTION": "nicht adoptiert",
         "UPDATING": "Update läuft", "GETTING_READY": "startet", "ADOPTING": "wird adoptiert", "DELETING": "wird entfernt",
         "CONNECTION_INTERRUPTED": "Verbindung unterbrochen", "ISOLATED": "isoliert"}


def build_markdown(data, networks, wired_only=True, no_guests=True, stamp="", hour=21):
    """Daten -> Markdown der Seite „Live-Stand Netzwerk“."""
    devices = sorted(data["devices"], key=lambda d: (_ipkey(_ip(d.get("ipAddress"))), str(d.get("name", ""))))
    names = {d.get("id"): d.get("name") or d.get("model") or d.get("macAddress") for d in devices}
    out = [f"> Diese Seite wird jeden Abend gegen {hour} Uhr automatisch aus UniFi aktualisiert (Stand: {stamp}). "
           "Eigene Änderungen hier werden beim nächsten Abgleich überschrieben. Frühere Stände stehen unter „Versionen“.", ""]

    out += ["# Netzwerkgeräte", "", "| Gerät | Modell | IP | MAC | Status | Firmware | Hängt an |", "|---|---|---|---|---|---|---|"]
    for d in devices:
        det = data["details"].get(d.get("id")) or {}
        up = (det.get("uplink") or d.get("uplink") or {}).get("deviceId")
        ip = d.get("ipAddress") or det.get("ipAddress")
        out.append(f"| {_t(d.get('name'))} | {_t(d.get('model'))} | {'`' + _t(ip) + '`' if ip else '–'} | {_t(d.get('macAddress'))} | "
                   f"{_t(STATE.get(d.get('state'), d.get('state')))} | {_t(det.get('firmwareVersion') or d.get('firmwareVersion'))} | "
                   f"{_t(names.get(up)) if up else '–'} |")
    if not devices:
        out.append("| keine Geräte gefunden | | | | | | |")

    port_parts = []
    for d in devices:
        det = data["details"].get(d.get("id")) or {}
        ports = ((det.get("interfaces") or {}).get("ports") or []) if isinstance(det.get("interfaces"), dict) else []
        ports = [p for p in ports if isinstance(p, dict)]
        if not ports:
            continue
        used = sum(1 for p in ports if p.get("state") == "UP")
        port_parts += ["", f"## {_t(d.get('name'))}", "", f"{used} von {len(ports)} Ports belegt.", "",
                       "| Port | Status | Geschwindigkeit | Anschluss | PoE |", "|---|---|---|---|---|"]
        for p in sorted(ports, key=lambda p: p.get("idx") if isinstance(p.get("idx"), int) else 999):
            poe = p.get("poe") if isinstance(p.get("poe"), dict) else {}
            poe_txt = "–" if not poe else (("an" if poe.get("enabled") else "aus") +
                                          (f", {_t(poe.get('standard'))}" if poe.get("standard") else ""))
            out_speed = _speed(p.get("speedMbps")) if p.get("state") == "UP" else "–"
            port_parts.append(f"| {_t(p.get('idx'))} | {_t(STATE.get(p.get('state'), p.get('state')))} | {out_speed} | "
                              f"{_t(p.get('connector'))} | {poe_txt} |")
    if port_parts:
        out += ["", "# Ports"] + port_parts

    def net_of(ip):
        return next((name for name, net in networks if ip is not None and ip.version == net.version and ip in net), None)

    rows = []
    for c in data["clients"]:
        typ = str(c.get("type", "")).upper()
        if typ in ("VPN", "TELEPORT"):
            continue                                # Fernzugriffe sind keine Geräte im Netz
        if wired_only and typ != "WIRED":
            continue
        access = c.get("access") if isinstance(c.get("access"), dict) else {}
        if no_guests and str(access.get("type", "")).upper() == "GUEST":
            continue
        ip = _ip(c.get("ipAddress"))
        net = net_of(ip)
        if networks and not net:
            continue                                # nur die ausgewählten Netze
        rows.append((net or "", ip, c))
    rows.sort(key=lambda r: (r[0], _ipkey(r[1])))
    out += ["", "# Verbundene Geräte", ""]
    flt = ", ".join(f"{_t(n)} (`{net}`)" for n, net in networks) if networks else "alle Netze"
    out.append(f"Übernommen: {flt}{'; nur Geräte mit Kabel' if wired_only else ''}{'; ohne Gäste' if no_guests else ''}. "
               f"{len(rows)} Geräte.")
    out += ["", "| Netz | Name | IP | MAC | Hängt an |", "|---|---|---|---|---|"]
    for net, ip, c in rows:
        out.append(f"| {_t(net)} | {_t(c.get('name') or c.get('hostname'))} | {'`' + str(ip) + '`' if ip else '–'} | "
                   f"{_t(c.get('macAddress'))} | {_t(names.get(c.get('uplinkDeviceId'))) if c.get('uplinkDeviceId') else '–'} |")
    if not rows:
        out.append("| – | keine Geräte in den gewählten Netzen | | | |")
    return "\n".join(out) + "\n"
