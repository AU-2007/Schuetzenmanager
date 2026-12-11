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


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise SyncError("UniFi leitet auf eine andere Adresse um. Bitte die Adresse prüfen.")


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
            # Ohne Weiterleitungen: der API-Schlüssel steht im Kopf und darf nie an eine andere Adresse gehen
            opener = urllib.request.build_opener(_NoRedirect, urllib.request.HTTPSHandler(context=self.ctx))
            with opener.open(req, timeout=TIMEOUT) as r:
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
    data = {"site": s.get("name") or s.get("id"), "devices": devices, "details": details, "clients": clients}
    data["links"] = port_links(c, s)
    return data


def _mac(v):
    v = re.sub(r"[^0-9a-f]", "", str(v or "").lower())
    return v if len(v) == 12 else ""


def port_links(c, site):
    """Welches Gerät an welchem Switch-Port hängt. Die offizielle API (v1) kennt nur den Switch, deshalb wird hier
    zusätzlich die klassische Schnittstelle der Network-App gefragt (gleicher Schlüssel, nur lesen). Klappt das nicht
    (ältere Version, Rechte), gibt es einfach keine Ports: None."""
    if not c.base.endswith("/proxy/network/integration"):
        return None
    legacy = Client(c.base[: -len("/integration")], c.key, c.ctx is None or c.ctx.verify_mode != ssl.CERT_NONE)
    ref = urllib.parse.quote(str(site.get("internalReference") or "default"), safe="")
    try:
        sta = legacy.get(f"/api/s/{ref}/stat/sta")
        dev = legacy.get(f"/api/s/{ref}/stat/device")
    except SyncError:
        return None
    sta = sta.get("data") if isinstance(sta, dict) else None
    dev = dev.get("data") if isinstance(dev, dict) else None
    if not isinstance(sta, list) or not isinstance(dev, list):
        return None
    clients, devices, names, poe, uplink_ports = {}, {}, {}, {}, {}
    for x in sta:
        if isinstance(x, dict) and _mac(x.get("mac")) and _mac(x.get("sw_mac")) and isinstance(x.get("sw_port"), int):
            clients[_mac(x["mac"])] = (_mac(x["sw_mac"]), x["sw_port"])
    for d in dev:
        if not isinstance(d, dict) or not _mac(d.get("mac")):
            continue
        up = d.get("uplink") if isinstance(d.get("uplink"), dict) else {}
        if _mac(up.get("uplink_mac")) and isinstance(up.get("uplink_remote_port"), int):
            devices[_mac(d["mac"])] = (_mac(up["uplink_mac"]), up["uplink_remote_port"])
        for p in d.get("port_table") or []:
            if isinstance(p, dict) and isinstance(p.get("port_idx"), int):
                if p.get("is_uplink") is True:
                    uplink_ports[(_mac(d["mac"]), p["port_idx"])] = True
                w = _watts(p.get("poe_power"))
                if w is not None and (p.get("poe_enable") is not False):
                    poe[(_mac(d["mac"]), p["port_idx"])] = w
            if isinstance(p, dict) and isinstance(p.get("port_idx"), int) and isinstance(p.get("name"), str):
                if not re.fullmatch(r"(Port|SFP\+?) ?\d+", p["name"].strip()):     # nur selbst vergebene Namen
                    names[(_mac(d["mac"]), p["port_idx"])] = p["name"]
    return {"clients": clients, "devices": devices, "names": names, "poe": poe, "uplinks": uplink_ports}


def _watts(v):
    """PoE-Leistung aus der klassischen Schnittstelle ('2.85' oder 2.85) -> float in Watt, sonst None."""
    try:
        w = float(v)
    except (TypeError, ValueError):
        return None
    return round(w, 2) if 0 <= w < 1000 else None


def poe_sample(base, key, verify=True, site=""):
    """Nur die PoE-Werte holen (für die stündliche Messung): {(Switch-MAC, Port): Watt} oder None."""
    c = Client(base, key, verify)
    sites = c.all("/v1/sites")
    if not sites:
        return None
    want = (site or "").strip().lower()
    s = next((x for x in sites if want and want in (str(x.get("id", "")).lower(), str(x.get("name", "")).lower(),
                                                    str(x.get("internalReference", "")).lower())), sites[0])
    links = port_links(c, s)
    return links["poe"] if links else None


def _w(v):
    return f"{v:.1f} W".replace(".", ",")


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


def pick_clients(data, networks, wired_only=True, no_guests=True):
    """Verbundene Geräte nach den Einstellungen filtern -> [(Netzname, IP, Client)], sortiert."""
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
    return rows


def _kind(d, det, has_parent):
    feats = [str(f).lower() for f in (det.get("features") or d.get("features") or []) if isinstance(f, (str, dict))]
    model = str(d.get("model", "")).lower()
    if not has_parent or any(x in model for x in ("ucg", "udm", "udr", "uxg", "usg", "cloud gateway", "dream")):
        return "gateway"
    if "accesspoint" in feats or any(x in model for x in ("u6", "u7", "uap", "ac ", "nanohd", "flexhd", "access point")):
        return "ap"
    return "switch"


def build_topology(data, networks, wired_only=True, no_guests=True):
    """Daten -> einfache Knotenliste für die Topologie-Ansicht (nur Text und Zahlen, kein HTML)."""
    devices = data["devices"]
    links = data.get("links") if isinstance(data.get("links"), dict) else None
    ids = {d.get("id") for d in devices}
    by_mac = {_mac(d.get("macAddress")): d for d in devices if _mac(d.get("macAddress"))}
    clip = lambda v, n=60: " ".join(str(v if v is not None else "").split())[:n]
    nodes = []
    for d in devices:
        det = data["details"].get(d.get("id")) or {}
        up = (det.get("uplink") or d.get("uplink") or {}).get("deviceId")
        up = up if up in ids and up != d.get("id") else None
        w = links and (links["devices"].get(_mac(d.get("macAddress"))))
        nodes.append({"id": "d" + clip(d.get("id"), 64), "parent": "d" + clip(up, 64) if up else None,
                      "kind": _kind(d, det, bool(up)), "name": clip(d.get("name") or d.get("model") or d.get("macAddress")),
                      "model": clip(d.get("model"), 40), "ip": clip(d.get("ipAddress") or det.get("ipAddress"), 45),
                      "mac": clip(d.get("macAddress"), 20), "state": clip(STATE.get(d.get("state"), d.get("state")), 30),
                      "online": d.get("state") in (None, "ONLINE"), "port": w[1] if w and up else None, "net": ""})
    for net, ip, c in pick_clients(data, networks, wired_only, no_guests):
        up = c.get("uplinkDeviceId")
        w = links and links["clients"].get(_mac(c.get("macAddress")))
        if w and w[0] in by_mac:
            up = by_mac[w[0]].get("id")
        nodes.append({"id": "c" + clip(c.get("id") or c.get("macAddress"), 64), "parent": "d" + clip(up, 64) if up in ids else None,
                      "kind": "client", "name": clip(c.get("name") or c.get("hostname") or c.get("macAddress")),
                      "model": "", "ip": str(ip) if ip else "", "mac": clip(c.get("macAddress"), 20), "state": "verbunden",
                      "online": True, "port": w[1] if w else None, "net": clip(net, 60),
                      "poe": (links["poe"].get(w) if links and w else None)})
    return nodes[:600]


def build_markdown(data, networks, wired_only=True, no_guests=True, stamp="", hour=21, poe_avg=None, poe_days=7):
    """Daten -> Markdown der Seite „Live-Stand Netzwerk“. poe_avg: {(Switch-MAC, Port): (Ø, max, Anzahl Messungen)}."""
    poe_avg = poe_avg or {}
    devices = sorted(data["devices"], key=lambda d: (_ipkey(_ip(d.get("ipAddress"))), str(d.get("name", ""))))
    names = {d.get("id"): d.get("name") or d.get("model") or d.get("macAddress") for d in devices}
    links = data.get("links") if isinstance(data.get("links"), dict) else None
    by_mac = {_mac(d.get("macAddress")): d for d in devices if _mac(d.get("macAddress"))}
    on_port = {}                                   # (switch-MAC, Port) -> [Namen]

    def where(mac):
        """MAC -> (Switch-MAC, Port) oder None."""
        if not links:
            return None
        return links["clients"].get(_mac(mac)) or links["devices"].get(_mac(mac))

    if links:
        for d in devices:
            w = where(d.get("macAddress"))
            if w:
                on_port.setdefault(w, []).append(d.get("name") or d.get("model") or "")
    out = [f"> Diese Seite wird jeden Abend gegen {hour} Uhr automatisch aus UniFi aktualisiert (Stand: {stamp}). "
           "Eigene Änderungen hier werden beim nächsten Abgleich überschrieben. Frühere Stände stehen unter „Versionen“.", ""]

    out += ["# Netzwerkgeräte", "", "| Gerät | Modell | IP | MAC | Status | Firmware | Hängt an |", "|---|---|---|---|---|---|---|"]
    for d in devices:
        det = data["details"].get(d.get("id")) or {}
        up = (det.get("uplink") or d.get("uplink") or {}).get("deviceId")
        ip = d.get("ipAddress") or det.get("ipAddress")
        w = where(d.get("macAddress"))
        at = _t(names.get(up)) if up else "–"
        if w and up:
            at += f", Port {w[1]}"
        out.append(f"| {_t(d.get('name'))} | {_t(d.get('model'))} | {'`' + _t(ip) + '`' if ip else '–'} | {_t(d.get('macAddress'))} | "
                   f"{_t(STATE.get(d.get('state'), d.get('state')))} | {_t(det.get('firmwareVersion') or d.get('firmwareVersion'))} | "
                   f"{at} |")
    if not devices:
        out.append("| keine Geräte gefunden | | | | | | |")

    rows = pick_clients(data, networks, wired_only, no_guests)
    for _net, _ip_, c in rows:
        w = where(c.get("macAddress"))
        if w:
            on_port.setdefault(w, []).append(c.get("name") or c.get("hostname") or c.get("macAddress") or "")

    port_parts = []
    for d in devices:
        det = data["details"].get(d.get("id")) or {}
        ports = ((det.get("interfaces") or {}).get("ports") or []) if isinstance(det.get("interfaces"), dict) else []
        ports = [p for p in ports if isinstance(p, dict)]
        if not ports:
            continue
        used = sum(1 for p in ports if p.get("state") == "UP")
        dmac = _mac(d.get("macAddress"))
        sum_now, sum_avg = [0.0], [0.0]
        port_parts += ["", f"## {_t(d.get('name'))}", "", f"{used} von {len(ports)} Ports belegt.", "",
                       "| Port | Gerät | Status | Geschwindigkeit | Anschluss | PoE |", "|---|---|---|---|---|---|"]
        summary_at = len(port_parts) - 4
        for p in sorted(ports, key=lambda p: p.get("idx") if isinstance(p.get("idx"), int) else 999):
            poe = p.get("poe") if isinstance(p.get("poe"), dict) else {}
            poe_txt = "–" if not poe else (("an" if poe.get("enabled") else "aus") +
                                          (f", {_t(poe.get('standard'))}" if poe.get("standard") else ""))
            key = (dmac, p.get("idx"))
            now_w = links["poe"].get(key) if links else None
            avg = poe_avg.get(key)
            if now_w is not None and (now_w > 0 or avg):
                poe_txt += f" · {_w(now_w)}"
                sum_now[0] += now_w
            if avg and avg[2] >= 2:
                poe_txt += f" (Ø {_w(avg[0])}, max {_w(avg[1])})"
                sum_avg[0] += avg[0]
            out_speed = _speed(p.get("speedMbps")) if p.get("state") == "UP" else "–"
            who = sorted(set(on_port.get(key, [])), key=str.lower)
            label = ", ".join(_t(x, 60) for x in who[:4]) + (f" (+{len(who) - 4})" if len(who) > 4 else "") if who else ""
            if links and key in links["names"]:
                label = f"{_t(links['names'][key], 40)}" + (f": {label}" if label else "")
            if not label and links and key in links["uplinks"]:
                parent = where(d.get("macAddress"))
                label = "Uplink" + (f" zu {_t(by_mac[parent[0]].get('name'), 60)}" if parent and parent[0] in by_mac else "")
            port_parts.append(f"| {_t(p.get('idx'))} | {label or '–'} | {_t(STATE.get(p.get('state'), p.get('state')))} | {out_speed} | "
                              f"{_t(p.get('connector'))} | {poe_txt} |")
        if sum_now[0] > 0 or sum_avg[0] > 0:
            line = f"PoE gesamt: {_w(sum_now[0])} beim Abgleich"
            if sum_avg[0] > 0:
                line += f", im Durchschnitt {_w(sum_avg[0])}"
            port_parts[summary_at] += " " + line + "."
    if port_parts:
        hint = ("Unter „Gerät“ steht, was an dem Port hängt (nur Geräte aus den übernommenen Netzen und UniFi-Geräte)."
                if links else "Welches Gerät an welchem Port hängt, gibt diese UniFi-Version über den API-Schlüssel nicht heraus.")
        if links and links["poe"]:
            hint += (f" PoE: Verbrauch beim Abgleich, dahinter Durchschnitt und Höchstwert der letzten {poe_days} Tage "
                     "(stündlich gemessen).")
        out += ["", "# Ports", "", hint] + port_parts
    out += ["", "# Verbundene Geräte", ""]
    flt = ", ".join(f"{_t(n)} (`{net}`)" for n, net in networks) if networks else "alle Netze"
    out.append(f"Übernommen: {flt}{'; nur Geräte mit Kabel' if wired_only else ''}{'; ohne Gäste' if no_guests else ''}. "
               f"{len(rows)} Geräte.")
    out += ["", "| Netz | Name | IP | MAC | Hängt an |", "|---|---|---|---|---|"]
    for net, ip, c in rows:
        at = _t(names.get(c.get("uplinkDeviceId"))) if c.get("uplinkDeviceId") else "–"
        w = where(c.get("macAddress"))
        if w:
            sw = by_mac.get(w[0])
            at = f"{_t(sw.get('name') if sw else at)}, Port {w[1]}"
        out.append(f"| {_t(net)} | {_t(c.get('name') or c.get('hostname'))} | {'`' + str(ip) + '`' if ip else '–'} | "
                   f"{_t(c.get('macAddress'))} | {at} |")
    if not rows:
        out.append("| – | keine Geräte in den gewählten Netzen | | | |")
    return "\n".join(out) + "\n"
