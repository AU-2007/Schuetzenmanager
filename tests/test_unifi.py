"""Handbuch: UniFi-Abgleich gegen einen nachgebauten UniFi-Server, Sicherungen und Versionen."""
import os, sys, tempfile, io, contextlib, sqlite3, json, threading, http.server, re
from datetime import datetime
tmp = tempfile.mkdtemp(); os.environ["DB_PATH"] = tmp + "/t.db"; os.environ["ADMIN_PASSWORD"] = "adminpass1"; os.environ["ADMIN_2FA"] = "0"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
with contextlib.redirect_stdout(io.StringIO()):
    import app as A
import unifi_sync as UNI
app = A.app; app.config["TESTING"] = True
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1

# ---- nachgebauter UniFi-Server (Integration v1)
STATE = {"key": "geheimer-schluessel-123", "fw": "7.1.66", "calls": 0, "legacy": True}
LEGACY_STA = [{"mac": "02:00:00:00:10:01", "sw_mac": "02:00:00:00:00:02", "sw_port": 1, "is_wired": True},
              {"mac": "02:00:00:00:10:02", "sw_mac": "02:00:00:00:00:02", "sw_port": 1, "is_wired": True},
              {"mac": "aa:bb:cc:00:00:02", "sw_mac": "02:00:00:00:00:02", "sw_port": 2, "is_wired": True},
              {"mac": "kaputt", "sw_mac": "x", "sw_port": "1"}]
LEGACY_DEV = [{"mac": "02:00:00:00:00:02", "uplink": {"uplink_mac": "02:00:00:00:00:01", "uplink_remote_port": 3},
               "port_table": [{"port_idx": 1, "name": "Kamera <Flur>", "poe_enable": True, "poe_power": "2.85"},
                              {"port_idx": 2, "name": "Port 2", "poe_enable": False, "poe_power": "0.00"},
                              {"port_idx": 15, "name": "SFP+ 1", "is_uplink": True}]},
              {"mac": "02:00:00:00:00:01", "port_table": []}]
SITE = "00000000-0000-4000-8000-000000000001"
DEVICES = [
    {"id": "d-gw", "name": "Gateway Vereinsheim", "model": "UCG Ultra", "macAddress": "02:00:00:00:00:01", "ipAddress": "192.168.1.1", "state": "ONLINE"},
    {"id": "d-core", "name": "Switch - Kern - Technikraum", "model": "USW 16 PoE", "macAddress": "02:00:00:00:00:02", "ipAddress": "192.168.1.212", "state": "ONLINE"},
    {"id": "d-kk", "name": "Switch - Stand 2", "model": "USW Flex Mini", "macAddress": "02:00:00:00:00:03", "ipAddress": "192.168.1.123", "state": "OFFLINE"},
]
def detail(d):
    out = dict(d, firmwareVersion=STATE["fw"])
    if d["id"] == "d-core":
        out["uplink"] = {"deviceId": "d-gw"}
        out["interfaces"] = {"ports": [{"idx": 1, "state": "UP", "connector": "RJ45", "speedMbps": 100, "poe": {"enabled": True, "standard": "802.3at"}},
                                       {"idx": 2, "state": "DOWN", "connector": "RJ45", "speedMbps": 0, "poe": {"enabled": False}},
                                       {"idx": 15, "state": "UP", "connector": "RJ45", "speedMbps": 1000}]}
    return out
CLIENTS = [
    {"type": "WIRED", "id": "c1", "name": "Kamera - Eingang", "ipAddress": "192.168.40.21", "macAddress": "02:00:00:00:10:01", "uplinkDeviceId": "d-core"},
    {"type": "WIRED", "id": "c2", "name": "Meyton-Bildserver", "ipAddress": "192.168.10.160", "macAddress": "02:00:00:00:10:02", "uplinkDeviceId": "d-core"},
    {"type": "WIRELESS", "id": "c3", "name": "Handy Max", "ipAddress": "192.168.20.50", "macAddress": "aa:bb:cc:00:00:01", "uplinkDeviceId": "d-core"},
    {"type": "WIRED", "id": "c4", "name": "Gast-Laptop", "ipAddress": "192.168.40.99", "macAddress": "aa:bb:cc:00:00:02", "access": {"type": "GUEST"}},
    {"type": "TELEPORT", "id": "c5", "name": "Teleport Gast", "ipAddress": "192.168.5.2", "macAddress": "aa:bb:cc:00:00:03"},
    {"type": "WIRED", "id": "c6", "name": "<b>Böse</b> | *x*", "ipAddress": "192.168.1.77", "macAddress": "aa:bb:cc:00:00:04"},
] + [{"type": "WIRED", "id": f"m{i}", "name": f"Gerät {i}", "ipAddress": f"192.168.40.{100 + i % 150}", "macAddress": f"de:ad:00:00:{i // 256:02x}:{i % 256:02x}"} for i in range(250)]
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, code, obj):
        b = json.dumps(obj).encode(); self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        STATE["calls"] += 1
        if self.headers.get("X-API-Key") != STATE["key"]:
            return self.send(401, {"error": "unauthorized"})
        from urllib.parse import urlsplit, parse_qs
        u = urlsplit(self.path); qs = parse_qs(u.query); off = int(qs.get("offset", ["0"])[0]); lim = int(qs.get("limit", ["25"])[0])
        if u.path.startswith("/umleitung"):
            self.send_response(302); self.send_header("Location", "http://127.0.0.1:1/klau"); self.end_headers(); return
        if u.path in ("/proxy/network/api/s/default/stat/sta", "/proxy/network/api/s/default/stat/device"):
            if not STATE["legacy"]:
                return self.send(401, {"meta": {"rc": "error"}})
            return self.send(200, {"meta": {"rc": "ok"}, "data": LEGACY_STA if u.path.endswith("sta") else LEGACY_DEV})
        p = u.path.replace("/proxy/network/integration", "")
        def page(items): return {"offset": off, "limit": lim, "count": len(items[off:off + lim]), "totalCount": len(items), "data": items[off:off + lim]}
        if p == "/v1/sites": return self.send(200, page([{"id": SITE, "internalReference": "default", "name": "Default"}]))
        if p == f"/v1/sites/{SITE}/devices": return self.send(200, page(DEVICES))
        m = re.fullmatch(rf"/v1/sites/{SITE}/devices/([\w-]+)", p)
        if m:
            d = next((x for x in DEVICES if x["id"] == m.group(1)), None)
            return self.send(200, detail(d)) if d else self.send(404, {})
        if p == f"/v1/sites/{SITE}/clients": return self.send(200, page(CLIENTS))
        self.send(404, {})
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_port}/proxy/network/integration"

def login(u, p):
    c = app.test_client(); c.get("/login")
    with c.session_transaction() as s: s["csrf"] = "t"
    c.post("/login", data={"username": u, "password": p, "csrf": "t"})
    with c.session_transaction() as s: s["csrf"] = "t"
    return c
db = sqlite3.connect(tmp + "/t.db"); db.execute("UPDATE users SET must_change_pw=0")
db.execute("INSERT INTO users(name, username, password_hash, role, active, must_change_pw) VALUES('MF','mf',?, 'leader',1,0)", (A.generate_password_hash("passwort12"),))
bid = db.execute("INSERT INTO doc_books(title, visible, sort, created, updated) VALUES('Netzwerk & IT','admin',10,'x','x')").lastrowid
db.commit()
adm, mf = login("admin", "adminpass1"), login("mf", "passwort12")
def txt(r): return r.get_data(as_text=True)
def cfg(**kw):
    d = dict(csrf="t", url=BASE, key=STATE["key"], site="", nets="Management = 192.168.1.0/24\nMeyton = 192.168.10.0/24\nKameras = 192.168.40.0/24",
             wired="1", noguest="1", hour="21", book=str(bid), on="1", action="save")
    d.update(kw); return {k: v for k, v in d.items() if v is not None}

# ---- Rechte, Prüfungen
check(mf.get("/anleitungen/unifi").status_code == 403, "admin only")
check(app.test_client().get("/anleitungen/unifi").status_code == 302, "login needed")
r = adm.post("/anleitungen/unifi", data=cfg(url="http://evil.example/x"), follow_redirects=True)
check("muss mit https://" in txt(r) and not db.execute("SELECT 1 FROM settings WHERE key='unifi_url'").fetchone(), "http to other hosts rejected")
r = adm.post("/anleitungen/unifi", data=cfg(nets="Kameras = 192.168.400.0/24"), follow_redirects=True)
check("kein gültiges Netz" in txt(r), "bad network rejected")
for bad in ("https://user:pw@host/x", "ftp://x", "https://", "javascript:alert(1)"):
    try: UNI.check_url(bad); check(False, bad)
    except UNI.SyncError: check(True, bad)
# ---- Verbindung testen
r = adm.post("/anleitungen/unifi", data=cfg(action="test"), follow_redirects=True)
check("Verbindung klappt: Site „Default“, 3 Netzwerkgeräte, 256 verbundene" in txt(r), "connection test with paging")
r = adm.post("/anleitungen/unifi", data=cfg(action="test", key="falscher-schluessel"), follow_redirects=True)
check("lehnt den API-Schlüssel ab" in txt(r), "wrong key message")
adm.post("/anleitungen/unifi", data=cfg(key=STATE["key"]))
r = adm.post("/anleitungen/unifi", data=cfg(key=""), follow_redirects=True)
check(db.execute("SELECT value FROM settings WHERE key='unifi_key'").fetchone()[0] == STATE["key"], "empty key keeps old")
check(STATE["key"] not in txt(adm.get("/anleitungen/unifi")), "key never shown")

# Weiterleitungen werden nicht verfolgt (der Schlüssel darf nie woandershin)
try:
    UNI.Client(f"http://127.0.0.1:{srv.server_port}/umleitung", STATE["key"]).get("/v1/sites"); check(False, "redirect followed")
except UNI.SyncError as e:
    check("leitet" in str(e), "redirect refused")

# ---- Abgleich
r = adm.post("/anleitungen/unifi", data=cfg(action="sync"), follow_redirects=True)
check("Abgleich erfolgreich: 3 Netzwerkgeräte" in txt(r), "sync ok")
pid, body, sync = db.execute("SELECT id, body, sync FROM doc_pages WHERE book_id=?", (bid,)).fetchone()
check(sync == "unifi" and "Live-Stand" in db.execute("SELECT title FROM doc_pages WHERE id=?", (pid,)).fetchone()[0], "live page created")
check("Gateway Vereinsheim" in body and "USW 16 PoE" in body and "Switch - Kern - Technikraum" in body and "7.1.66" in body, "devices listed")
check("| 1 | Kamera <Flur>: Kamera - Eingang, Meyton-Bildserver | verbunden | 100 Mbit/s | RJ45 | an, 802.3at · 2,9 W |" in body
      and "| 2 | – | frei |" in body and "| 15 | Uplink zu Gateway Vereinsheim | verbunden | 1 Gbit/s |" in body, "ports listed with devices:\n" + body)
check("Switch - Kern - Technikraum, Port 1 |" in body and "| Gateway Vereinsheim, Port 3 |" in body, "port in device and client tables")
check("| 15 | Uplink zu Gateway Vereinsheim |" in body, "uplink port labelled")
check("an, 802.3at · 2,9 W |" in body and "PoE gesamt: 2,9 W beim Abgleich" in body, "poe now")
check(db.execute("SELECT COUNT(*), MAX(watts) FROM unifi_poe").fetchone() == (1, 2.85), "poe stored: %s" % (db.execute("SELECT COUNT(*), MAX(watts) FROM unifi_poe").fetchone(),))
check("Kamera - Eingang" in body and "Meyton-Bildserver" in body and "Gerät 249" in body, "wired clients in selected nets, all pages")
check("Handy Max" not in body and "Gast-Laptop" not in body and "Teleport Gast" not in body, "wifi, guests and teleport left out")
page = txt(adm.get(f"/anleitungen/seite/{pid}"))
check("<b>Böse</b>" not in page and "&lt;b&gt;Böse&lt;/b&gt;" in page and "<Flur>" not in page and "&lt;Flur&gt;" in page, "names escaped")
check("offline" in body and "| Kameras | Kamera - Eingang | `192.168.40.21` | 02:00:00:00:10:01 | Switch - Kern - Technikraum, Port 1 |" in body
      and "| Switch - Kern - Technikraum | USW 16 PoE | `192.168.1.212` | 02:00:00:00:00:02 | online | 7.1.66 | Gateway Vereinsheim, Port 3 |" in body, "status + uplink names: " + body[:0])
check("jeden Abend automatisch aus UniFi" in page, "sync banner")
check(db.execute("SELECT COUNT(*) FROM doc_revisions WHERE page_id=?", (pid,)).fetchone()[0] == 0, "no revision on first sync")
# ---- Topologie
t = txt(adm.get(f"/anleitungen/seite/{pid}/topologie"))
check("<svg class=\"topo\"" in t and "Gateway Vereinsheim" in t and "Switch - Kern - Technikraum" in t and "Kamera - Eingang" in t, "topology drawn")
check("Internet" in t and "k-gateway" in t and "k-switch off" not in t and "off\"" in t, "gateway, internet and offline switch")
check("Handy Max" not in t and "Gast-Laptop" not in t and "&lt;b&gt;Böse" in t and "<b>Böse" not in t, "filtered and escaped")
check(re.search(r'class="topo-port"[^>]*>1<', t), "port labels")
check('class="topo-tree card"' in t and 'data-view="liste"' in t and "Einpassen" in t and "Port 1</span>" in t, "list view and zoom tools")
check(mf.get(f"/anleitungen/seite/{pid}/topologie").status_code == 404, "book rights apply")
check(adm.get(f"/anleitungen/seite/999999/topologie").status_code == 404, "unknown page")
check("Topologie ansehen" in txt(adm.get(f"/anleitungen/seite/{pid}")), "link on live page")
nodes = json.loads(db.execute("SELECT value FROM settings WHERE key='unifi_topo'").fetchone()[0])["nodes"]
with A.app.app_context():
    boxes, lines, w, h = A.topo_layout(nodes)
check(len({(b["x"], b["y"]) for b in boxes}) == len(boxes), "no overlapping boxes")
loop = [{"id": "da", "parent": "db", "kind": "switch", "name": "A", "ip": "", "mac": "", "model": "", "state": "", "online": True, "port": None, "net": ""},
        {"id": "db", "parent": "da", "kind": "switch", "name": "B", "ip": "", "mac": "", "model": "", "state": "", "online": True, "port": None, "net": ""}]
with A.app.app_context():
    check(len(A.topo_layout(loop)[0]) == 2, "loop: both shown")

# ohne klassische Schnittstelle: Seite trotzdem, mit Hinweis
STATE["legacy"] = False
adm.post("/anleitungen/unifi", data=cfg(action="sync"))
bl = db.execute("SELECT body FROM doc_pages WHERE id=?", (pid,)).fetchone()[0]
check("gibt diese UniFi-Version über den API-Schlüssel nicht heraus" in bl and "| 1 | – | verbunden |" in bl
      and "| Kameras | Kamera - Eingang | `192.168.40.21` | 02:00:00:00:10:01 | Switch - Kern - Technikraum |" in bl, "fallback without ports")
STATE["legacy"] = True
db.execute("DELETE FROM doc_revisions WHERE page_id=?", (pid,)); db.commit()
# Netzfilter: nur Kameras
adm.post("/anleitungen/unifi", data=cfg(action="sync", nets="Kameras = 192.168.40.0/24"))
b2 = db.execute("SELECT body FROM doc_pages WHERE id=?", (pid,)).fetchone()[0]
check("Kamera - Eingang" in b2 and "Meyton-Bildserver" not in b2 and "Gast-Laptop" not in b2, "only chosen network")
check(db.execute("SELECT COUNT(*) FROM doc_revisions WHERE page_id=?", (pid,)).fetchone()[0] == 1, "revision when content changed")
adm.post("/anleitungen/unifi", data=cfg(action="sync", nets="Kameras = 192.168.40.0/24", wired=None))
b3 = db.execute("SELECT body FROM doc_pages WHERE id=?", (pid,)).fetchone()[0]
check("Gerät 1" in b3 and "Handy Max" not in b3, "wifi only when allowed and in chosen net")
n = db.execute("SELECT COUNT(*) FROM doc_revisions WHERE page_id=?", (pid,)).fetchone()[0]
adm.post("/anleitungen/unifi", data=cfg(action="sync", nets="Kameras = 192.168.40.0/24", wired=None))
check(db.execute("SELECT COUNT(*) FROM doc_revisions WHERE page_id=?", (pid,)).fetchone()[0] == n, "no revision when only the time changed")

# ---- Sicherungen und mehr Versionen auf der Live-Seite
with adm.session_transaction() as s: s["csrf"] = "t"
adm.post(f"/anleitungen/seite/{pid}/sicherung", data={"csrf": "t", "note": "Stand vor Umbau"})
pinned = db.execute("SELECT id, note, body FROM doc_revisions WHERE page_id=? AND pinned=1", (pid,)).fetchone()
check(pinned and pinned[1] == "Stand vor Umbau", "backup created")
for i in range(35):                                  # 35 Abende mit Änderungen
    STATE["fw"] = f"7.2.{i}"
    A.app.config["TESTING"] = True
    with A.app.app_context():
        A.run_unifi_sync()
auto = db.execute("SELECT COUNT(*) FROM doc_revisions WHERE page_id=? AND pinned=0", (pid,)).fetchone()[0]
check(auto == 30, f"30 automatic versions kept on live page: {auto}")
check(db.execute("SELECT COUNT(*) FROM doc_revisions WHERE id=?", (pinned[0],)).fetchone()[0] == 1, "backup survives trimming")
v = txt(adm.get(f"/anleitungen/seite/{pid}/versionen"))
check("Stand vor Umbau" in v and "Sicherung" in v and "die letzten 30" in v, "versions page shows backup")
adm.post(f"/anleitungen/version/{pinned[0]}/wiederherstellen", data={"csrf": "t"})
check(db.execute("SELECT body FROM doc_pages WHERE id=?", (pid,)).fetchone()[0] == pinned[2], "restore backup")
check(db.execute("SELECT COUNT(*) FROM doc_revisions WHERE id=?", (pinned[0],)).fetchone()[0] == 1, "backup kept after restore")
adm.post(f"/anleitungen/version/{pinned[0]}/loeschen", data={"csrf": "t"})
check(db.execute("SELECT COUNT(*) FROM doc_revisions WHERE id=?", (pinned[0],)).fetchone()[0] == 0, "backup deleted")
# normale Seiten behalten 3 Versionen, Sicherungen zusätzlich
p2 = db.execute("INSERT INTO doc_pages(book_id, title, body, sort, created, updated) VALUES(?,?,?,?,?,?)", (bid, "Normal", "v0", 20, "x", "x")).lastrowid; db.commit()
adm.post(f"/anleitungen/seite/{p2}/sicherung", data={"csrf": "t", "note": "Original"})
for i in range(1, 6):
    rv = db.execute("SELECT rev FROM doc_pages WHERE id=?", (p2,)).fetchone()[0]
    adm.post(f"/anleitungen/seite/{p2}/bearbeiten", data={"csrf": "t", "title": "Normal", "place": f"b:{bid}", "body": f"v{i}", "rev": str(rv)})
check(db.execute("SELECT COUNT(*) FROM doc_revisions WHERE page_id=? AND pinned=0", (p2,)).fetchone()[0] == 3
      and db.execute("SELECT body FROM doc_revisions WHERE page_id=? AND pinned=1", (p2,)).fetchone()[0] == "v0", "normal page: 3 + backup")
check(mf.post(f"/anleitungen/seite/{p2}/sicherung", data={"csrf": "t", "note": "x"}).status_code in (403, 404), "backup needs edit right")

# ---- PoE stündlich messen, Durchschnitt auf der Seite, keine neue Version nur wegen Watt
LEGACY_DEV[0]["port_table"][0]["poe_power"] = "4.15"
db.execute("DELETE FROM settings WHERE key='unifi_poe_slot'"); db.commit()
check(A.unifi_poe_hourly(datetime(2026, 12, 11, 10, 5)) is True, "hourly sample")
check(A.unifi_poe_hourly(datetime(2026, 12, 11, 10, 50)) is False, "once per hour")
check(A.unifi_poe_hourly(datetime(2026, 12, 11, 11, 1)) is True, "next hour")
LEGACY_DEV[0]["port_table"][0]["poe_power"] = "kaputt"
check(A.unifi_poe_hourly(datetime(2026, 12, 11, 12, 1)) is False, "bad values ignored")
LEGACY_DEV[0]["port_table"][0]["poe_power"] = "2.85"
nrev = db.execute("SELECT COUNT(*) FROM doc_revisions WHERE page_id=?", (pid,)).fetchone()[0]
with A.app.app_context():
    A.run_unifi_sync()
bp = db.execute("SELECT body FROM doc_pages WHERE id=?", (pid,)).fetchone()[0]
check(re.search(r"· 2,9 W \(Ø \d,\d W, max 4,2 W\)", bp) and "im Durchschnitt" in bp and "stündlich gemessen" in bp, "average shown")
check(db.execute("SELECT COUNT(*) FROM doc_revisions WHERE page_id=?", (pid,)).fetchone()[0] == nrev, "watt change alone: no version")
db.execute("INSERT INTO unifi_poe VALUES ('2000-01-01T00:00:00', 'x', 1, 1)"); db.commit()
with A.app.app_context():
    A.poe_store({})
check(db.execute("SELECT COUNT(*) FROM unifi_poe WHERE at < '2001'").fetchone()[0] == 0, "old samples removed")

# ---- jeden Abend genau einmal
db.execute("DELETE FROM settings WHERE key='unifi_last_day'"); db.commit()
calls = STATE["calls"]
check(A.unifi_nightly(datetime(2026, 12, 11, 15, 0)) is False and STATE["calls"] == calls, "not before the set hour")
check(A.unifi_nightly(datetime(2026, 12, 11, 21, 5)) is True and STATE["calls"] > calls, "runs in the evening")
check(A.unifi_nightly(datetime(2026, 12, 11, 22, 15)) is False, "only once per day")
check(A.unifi_nightly(datetime(2026, 12, 12, 21, 0)) is True, "next evening again")
adm.post("/anleitungen/unifi", data=cfg(on=None))
check(A.unifi_nightly(datetime(2026, 12, 13, 21, 0)) is False, "switched off")
# ---- Fehler werden gemeldet, Seite bleibt
body_before = db.execute("SELECT body FROM doc_pages WHERE id=?", (pid,)).fetchone()[0]
srv.shutdown(); srv.server_close()
r = adm.post("/anleitungen/unifi", data=cfg(action="sync"), follow_redirects=True)
check("nicht erreichbar" in txt(r) and db.execute("SELECT body FROM doc_pages WHERE id=?", (pid,)).fetchone()[0] == body_before, "unreachable: page untouched")
check("Letzter Abgleich" in txt(adm.get("/anleitungen/unifi")), "status shown")
print("UNIFI OK", ok)
