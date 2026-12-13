"""DISAG-Laptop: Geräteschlüssel, Abruf der Startlisten, Konfigurationsseite, Programm-Download."""
import os, sys, tempfile, io, json, contextlib, sqlite3, hashlib, re
from datetime import date, timedelta
tmp = tempfile.mkdtemp(); os.environ["DB_PATH"] = os.path.join(tmp, "t.db"); os.environ["ADMIN_PASSWORD"] = "adminpass1"; os.environ["ADMIN_2FA"] = "0"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
with contextlib.redirect_stdout(io.StringIO()):
    import app as A
app = A.app; app.config["TESTING"] = True
A.time.sleep = lambda s: None
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1
def login(u, p):
    c = app.test_client(); c.get("/login")
    with c.session_transaction() as s: s["csrf"] = "t"
    c.post("/login", data={"username": u, "password": p, "csrf": "t"})
    with c.session_transaction() as s: s["csrf"] = "t"
    return c
def txt(r): return r.get_data(as_text=True)
db = sqlite3.connect(os.environ["DB_PATH"]); db.execute("UPDATE users SET must_change_pw=0")
db.execute("INSERT INTO settings(key, value) VALUES('club_name', 'SV Musterdorf')")
db.execute("INSERT INTO users(name, username, password_hash, role, active, must_change_pw) VALUES('MF','mf',?, 'leader',1,0)", (A.generate_password_hash("passwort12"),))
u1 = db.execute("INSERT INTO users(name, username, password_hash, role, birth_year, gender, pass_nr) VALUES('Müller, Jens','jm','x','shooter','1980','m','12345')").lastrowid
u2 = db.execute("INSERT INTO users(name, username, password_hash, role, birth_year, gender) VALUES('Groß, Anna','ag','x','shooter','1999','w')").lastrowid
tid = db.execute("INSERT INTO teams(name, discipline) VALUES('SV Musterdorf 1', 'Luftgewehr')").lastrowid
today = date.today()
def match(d, time="19:30", home=1, opp="SV Beispielstadt 2"):
    return db.execute("INSERT INTO matches(team_id, date, time, opponent, home) VALUES(?,?,?,?,?)", (tid, d.isoformat(), time, opp, home)).lastrowid
m1 = match(today + timedelta(days=3))
m2 = match(today + timedelta(days=5), opp="Ohne Stand")              # ohne Standbelegung
m3 = match(today + timedelta(days=4), home=0)                        # Auswärts
m4 = match(today + timedelta(days=6), time="")                       # ohne Uhrzeit
m5 = match(today + timedelta(days=40))                               # zu weit weg
m6 = match(today - timedelta(days=3))                                # vorbei
for mid in (m1, m3, m4, m5, m6):
    db.execute("INSERT INTO lineup(match_id, user_id, lane, relay, pos) VALUES(?,?,?,?,?)", (mid, u1, 2, 1, 1))
    db.execute("INSERT INTO lineup(match_id, user_id, lane, relay, pos) VALUES(?,?,?,?,?)", (mid, u2, 3, 2, 2))
db.execute("INSERT INTO lineup(match_id, user_id, pos) VALUES(?,?,?)", (m2, u1, 1))
db.commit()
adm, mf = login("admin", "adminpass1"), login("mf", "passwort12")
anon = app.test_client()

# ---- aus: nichts erreichbar
check(anon.get("/disag/abruf").status_code == 404, "off -> 404")
check(mf.get("/admin/konfiguration/disag").status_code == 403, "config admin only")
check(mf.get("/admin/konfiguration/disag/disag-abruf.ps1").status_code == 403, "script admin only")

# ---- Schlüssel erzeugen
r = adm.post("/admin/konfiguration/disag", data={"csrf": "t", "action": "key"})
key = re.search(r'value="([A-Za-z0-9_-]{40,})" readonly', txt(r)).group(1)
check(r.headers.get("Cache-Control") == "no-store", "key page not cached")
with adm.session_transaction() as s:
    check(key not in json.dumps(dict(s), default=str), "key not in session cookie")
check(db.execute("SELECT value FROM settings WHERE key='disag_key_hash'").fetchone()[0] == hashlib.sha256(key.encode()).hexdigest(), "only hash stored")
check(key not in txt(adm.get("/admin/konfiguration/disag")), "key shown once")
H = {"Authorization": "Bearer " + key}
check(anon.get("/disag/abruf", headers=H).status_code == 404, "still off")
adm.post("/admin/konfiguration/disag", data={"csrf": "t", "action": "save", "on": "1", "days": "14"})
r = adm.post("/admin/konfiguration/disag", data={"csrf": "t", "action": "save", "on": "1", "days": "500"}, follow_redirects=True)
check("1 bis 90" in txt(r), "days range")

# ---- Abruf
for bad in ({}, {"Authorization": "Bearer falsch-falsch-falsch-falsch"}, {"Authorization": key}, {"Authorization": "Bearer " + key[:-1] + "x"}):
    check(anon.get("/disag/abruf", headers=bad).status_code == 401, "bad key 401")
check(adm.get("/disag/abruf").status_code == 401, "admin session is no key")
r = anon.get("/disag/abruf", headers=H)
files = r.get_json()["files"]
check(r.status_code == 200 and r.headers["Cache-Control"] == "no-store", "list ok")
check([f["id"] for f in files] == [m1], "only home, timed, with lanes, in range: %s" % files)
f = files[0]
d = (today + timedelta(days=3)).isoformat()
check(f["name"] == f"{d} 19-30 SV Musterdorf 1 - SV Beispielstadt 2.csv" and f["starter"] == 2, "file name " + f["name"])
check(re.match(r"^\d{4}-\d{2}-\d{2} [\w .,()+-]{1,120}\.csv$", f["name"]), "name matches client pattern")
r = anon.get(f"/disag/abruf/{m1}", headers=H)
data = r.data
check(hashlib.sha256(data).hexdigest() == f["sha256"], "hash matches")
lines = data.decode("cp1252").split("\r\n")
check(lines[0] == ";".join(A.OSS_COLUMNS), "header")
dd = (today + timedelta(days=3)).strftime("%d.%m.%Y")
check(lines[1].startswith(f"SV Musterdorf 1 - SV Beispielstadt 2;{dd} 19:30;2;Müller;Jens;SV Musterdorf;SV Musterdorf 1;1980;m;LG;Luftgewehr;12345;Heim"), lines[1])
db.execute("UPDATE users SET club='2200012', gender='w' WHERE id=?", (u1,)); db.commit()
with app.app_context():
    _l = A.oss_csv(A.q("SELECT * FROM matches WHERE id=?", (m1,), one=True), A.get_team(tid))[0].decode("cp1252").splitlines()
check(";SV Musterdorf;SV Musterdorf 1;1980;f;" in _l[1] and "2200012" not in _l[1], "club number -> club name, w -> f: " + _l[1])
db.execute("UPDATE users SET club='', gender='m' WHERE id=?", (u1,)); db.commit()
check(f";{dd} " in lines[2] and ";3;Groß;Anna;" in lines[2] and lines[2].split(";")[1] != f"{dd} 19:30", "second relay later: " + lines[2])
check(anon.get(f"/disag/abruf/{m3}", headers=H).status_code == 404 and anon.get(f"/disag/abruf/{m5}").status_code == 401, "others not served")
check(db.execute("SELECT value FROM settings WHERE key='disag_seen'").fetchone()[0][:10] == today.isoformat(), "last contact stored")
# Änderung der Standbelegung -> neue Prüfsumme
db.execute("UPDATE lineup SET lane=4 WHERE match_id=? AND user_id=?", (m1, u2)); db.commit()
check(anon.get("/disag/abruf", headers=H).get_json()["files"][0]["sha256"] != f["sha256"], "hash changes with lanes")
# Formel-Einschleusung in Excel verhindern
db.execute("UPDATE users SET name=? WHERE id=?", ('=HYPERLINK("http://x";"y"), Jens', u1)); db.commit()
raw = anon.get(f"/disag/abruf/{m1}", headers=H).data.decode("cp1252")
check("'=HYPERLINK" in raw and not re.search(r';"?=HYPERLINK', raw), "formula neutralised: " + raw[:300])
# Feindliche Namen werden entschärft
db.execute("UPDATE matches SET opponent=? WHERE id=?", ('..\\..\\Windows\\x"<>|*?:', m1)); db.commit()
n = anon.get("/disag/abruf", headers=H).get_json()["files"][0]["name"]
check(re.match(r"^\d{4}-\d{2}-\d{2} [\w .,()+-]{1,120}\.csv$", n) and "\\" not in n and ":" not in n.split(" ", 1)[1], "safe name: " + n)

# ---- Seite, Programm, Schlüssel löschen
b = txt(adm.get("/admin/konfiguration/disag"))
check("Zuletzt gemeldet" in b and "SV Musterdorf 1" in b and "DISAG-Laptop" in b and "C:\\DISAG-Import" in b, "page shows status and previews")
r = adm.get("/admin/konfiguration/disag/disag-abruf.ps1")
ps = r.data
check(ps.startswith(b"\xef\xbb\xbf") and b"\r\n" in ps and b"\n\n" not in ps.replace(b"\r\n", b"X"), "BOM + CRLF")
check(b"$Server = 'http://localhost'" in ps and b"__SERVER__'" not in ps.split(b"$Server = ")[1][:40] and key.encode() not in ps, "server filled, no key")
db.execute("INSERT INTO settings(key, value) VALUES('public_url', 'https://app.example.de') ON CONFLICT(key) DO UPDATE SET value=excluded.value"); db.commit()
check(b"$Server = 'https://app.example.de'" in adm.get("/admin/konfiguration/disag/disag-abruf.ps1").data, "public url used")
for url, ok_ in (("http://app.example.de", False), ("http://localhost.example.de", False), ("http://10.evil.de", False),
                ("http://192.168.1.20:8000", True), ("http://10.0.0.5", True), ("https://app.example.de:8443", True)):
    db.execute("UPDATE settings SET value=? WHERE key='public_url'", (url,)); db.commit()
    r = adm.get("/admin/konfiguration/disag/disag-abruf.ps1")
    check((r.status_code == 200) == ok_ and (ok_ or b"https://" in r.data), f"https rule {url}: {r.status_code}")
db.execute("UPDATE settings SET value=? WHERE key='public_url'", ("https://x.de/'; Remove-Item C:\\ #",)); db.commit()
check(adm.get("/admin/konfiguration/disag/disag-abruf.ps1").status_code == 400, "unsafe url refused")
db.execute("UPDATE settings SET value='https://app.example.de' WHERE key='public_url'"); db.commit()
check(mf.post("/admin/konfiguration/disag/einrichten", data={"csrf": "t"}).status_code == 403, "installer admin only")
check(adm.get("/admin/konfiguration/disag/einrichten").status_code == 405, "installer only via POST")
r = adm.post("/admin/konfiguration/disag/einrichten", data={"csrf": "t"})
cmd = r.data
head, _, ps1 = cmd.partition(b"##PS1##")
check(r.status_code == 200 and 'DISAG-Einrichten.cmd' in r.headers["Content-Disposition"] and r.headers["Cache-Control"] == "no-store", "installer download")
check(not cmd.startswith(b"\xef\xbb\xbf") and head.isascii() and b"\r\n" in head and b"\n\n" not in cmd.replace(b"\r\n", b"X"), "cmd part ascii, CRLF, no BOM")
tok = re.search(rb'set "SM_KEY=([A-Za-z0-9_-]{40,})"', head).group(1).decode()
check(tok not in ps1.decode() and b"$Server = 'https://app.example.de'" in ps1 and b"-Einrichten -Einfach" in head, "key only in cmd part, server filled")
check(anon.get("/disag/abruf", headers={"Authorization": "Bearer " + tok}).status_code == 200, "installer key works")
check(anon.get("/disag/abruf", headers=H).status_code == 401, "installer key replaced old one")
check(ps1.startswith(b"\r\n<#") and b'(goto) 2>nul & del "%~f0"' in head, "ps1 follows marker, self-delete")
db.execute("UPDATE settings SET value='http://app.example.de' WHERE key='public_url'"); db.commit()
check(adm.post("/admin/konfiguration/disag/einrichten", data={"csrf": "t"}).status_code == 400, "installer refuses public http")
adm.post("/admin/konfiguration/disag", data={"csrf": "t", "action": "key"})
check(anon.get("/disag/abruf", headers=H).status_code == 401, "new key invalidates old")
adm.post("/admin/konfiguration/disag", data={"csrf": "t", "action": "forget"})
check(anon.get("/disag/abruf", headers=H).status_code == 404, "forgotten")
check(adm.post("/admin/konfiguration/disag", data={"csrf": "t", "action": "x"}).status_code == 400, "bad action")
check(mf.post("/admin/konfiguration/disag", data={"csrf": "t", "action": "key"}).status_code == 403, "leader cannot make key")
print("DISAG-ABRUF OK", ok)
