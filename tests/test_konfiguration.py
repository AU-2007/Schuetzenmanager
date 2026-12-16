"""App-Konfiguration: Seitenleiste, Darstellung, Aufbewahrung, Zeitpläne (App und scripts/zeitplan.py)."""
import os, sys, tempfile, io, json, contextlib, shutil, subprocess, sqlite3
tmp = tempfile.mkdtemp(); os.environ["DB_PATH"] = os.path.join(tmp, "t.db"); os.environ["ADMIN_PASSWORD"] = "adminpass1"; os.environ["ADMIN_2FA"] = "0"
SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(SRC, "app"))
with contextlib.redirect_stdout(io.StringIO()):
    import app as A
app = A.app; app.config["TESTING"] = True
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
db.execute("INSERT INTO users(name, username, password_hash, role, active, must_change_pw) VALUES('MF','mf',?, 'leader',1,0)", (A.generate_password_hash("passwort12"),))
db.commit()
adm, mf = login("admin", "adminpass1"), login("mf", "passwort12")

# ---- Menü und Seitenleiste
r = adm.get("/")
check("App-Einstellungen" in txt(r) and "/admin/konfiguration" in txt(r), "menu entry")
check(">Wartung</a>" not in txt(r), "Wartung no longer in the top bar")
b = txt(mf.get("/"))
check("App-Einstellungen" not in b and ">Verwaltung<" in b, "leaders get Verwaltung")
b = txt(adm.get("/admin/konfiguration"))
for grp in ("Verein", "Mitglieder", "Sportbetrieb", "Schießstand", "Daten &amp; Protokoll", "Server &amp; Wartung"):
    check(f"</svg>{grp}</h2>" in b, "overview group " + grp)
b = txt(mf.get("/admin/konfiguration"))
check("Gegner" in b and "Saisonauswertung" in b and ">Benutzer<" not in b and ">Wartung &amp; Updates<" not in b, "leader overview filtered")
for url in ("/benutzer", "/gruppen", "/admin/protokoll", "/mannschaften/neue-saison", "/import/schuetzen"):
    check("cfg-side" in txt(adm.get(url)), "sidebar on " + url)
for url in ("/gegner", "/auswertung"):
    b = txt(mf.get(url))
    check("cfg-side" in b and "Benutzer" not in b.split("cfg-side")[1].split("</aside>")[0], "leader sidebar on " + url)
check('class="set-item on"' in txt(adm.get("/benutzer/1")), "user edit marks Benutzer active")
for url in ("/admin/konfiguration/darstellung", "/admin/konfiguration/aufbewahrung", "/admin/konfiguration/server",
            "/verein", "/admin/wartung", "/anleitungen/unifi"):
    b = txt(adm.get(url))
    check(all(x in b for x in ("cfg-side", "Darstellung", "Aufbewahrung", "Vereinsdaten", "Zeitpläne &amp; Sicherungen",
                               "Wartung &amp; Updates", "Caddy (Proxy)", "UniFi-Abgleich")), "sidebar on " + url)
    check(mf.get(url).status_code == 403, "403 for leader " + url)
check(adm.get("/admin/konfiguration/gibtsnicht").status_code == 404, "unknown section")
check('aria-current=page' in txt(adm.get("/verein")), "active entry")

# ---- Darstellung
r = adm.post("/admin/konfiguration/darstellung", data={"csrf": "t", "theme": "dark", "accent": "blau"}, follow_redirects=True)
check("Gilt für neue Benutzer" in txt(r), "saved")
check('data-theme="dark"' in txt(app.test_client().get("/login")), "login page uses default theme")
uid = db.execute("INSERT INTO users(name, username, password_hash, role) VALUES('Neu','neu','x','shooter')").lastrowid; db.commit()
check(db.execute("SELECT theme, accent FROM users WHERE id=?", (uid,)).fetchone() == ("dark", "blau"), "new user gets default")
check(db.execute("SELECT accent FROM users WHERE username='mf'").fetchone()[0] == "gruen", "existing users untouched")
adm.post("/admin/konfiguration/darstellung", data={"csrf": "t", "theme": "light", "accent": "rot", "alle": "1"})
check(set(db.execute("SELECT DISTINCT theme || accent FROM users").fetchall()) == {("lightrot",)}, "apply to all")
adm.post("/admin/konfiguration/darstellung", data={"csrf": "t", "theme": "<x>", "accent": "lila;drop"})
check(db.execute("SELECT value FROM settings WHERE key='default_accent'").fetchone()[0] == "gruen", "invalid falls back")
check(adm.post("/admin/konfiguration/server", data={"csrf": "t"}).status_code == 405, "server section has no direct POST")

# ---- Aufbewahrung
nums = {"doc_rev_keep": "5", "doc_rev_keep_sync": "40", "doc_pinned_max": "2", "log_keep_days": "30"}
r = adm.post("/admin/konfiguration/aufbewahrung", data=dict(nums, csrf="t"), follow_redirects=True)
check("Gespeichert" in txt(r) and A.app.app_context and all(
    db.execute("SELECT value FROM settings WHERE key=?", (k,)).fetchone()[0] == v for k, v in nums.items()), "numbers saved")
r = adm.post("/admin/konfiguration/aufbewahrung", data=dict(nums, doc_rev_keep="0", csrf="t"), follow_redirects=True)
check("bitte eine Zahl von 1 bis 20" in txt(r) and db.execute("SELECT value FROM settings WHERE key='doc_rev_keep'").fetchone()[0] == "5", "range check")
db.execute("UPDATE settings SET value='999' WHERE key='log_keep_days'"); db.commit()
with app.test_request_context():
    check(A.cfg_int("log_keep_days") == 365 and A.cfg_int("doc_rev_keep") == 5, "clamped")
# wirkt im Handbuch
bid = db.execute("INSERT INTO doc_books(title, visible, sort, created, updated) VALUES('B','admin',1,'x','x')").lastrowid
pid = db.execute("INSERT INTO doc_pages(book_id, title, body, sort, created, updated) VALUES(?,?,?,?,?,?)", (bid, "S", "v0", 1, "x", "x")).lastrowid
db.commit()
for i in range(1, 9):
    rv = db.execute("SELECT rev FROM doc_pages WHERE id=?", (pid,)).fetchone()[0]
    adm.post(f"/anleitungen/seite/{pid}/bearbeiten", data={"csrf": "t", "title": "S", "place": f"b:{bid}", "body": f"v{i}", "rev": str(rv)})
check(db.execute("SELECT COUNT(*) FROM doc_revisions WHERE page_id=?", (pid,)).fetchone()[0] == 5, "doc_rev_keep used")
for n in ("a", "b", "c"):
    adm.post(f"/anleitungen/seite/{pid}/sicherung", data={"csrf": "t", "note": n})
check(db.execute("SELECT COUNT(*) FROM doc_revisions WHERE page_id=? AND pinned=1", (pid,)).fetchone()[0] == 2, "pinned max used")

# ---- Zeitpläne (App-Seite -> Auftrag)
b = txt(adm.get("/admin/konfiguration/server"))
check("noch nicht eingerichtet" in b and "disabled" in b, "no runner: disabled")
os.makedirs(os.path.join(tmp, "jobs", "queue")); os.makedirs(os.path.join(tmp, "jobs", "log"))
json.dump({"runner_installed": True, "keep": {"neubau": "4", "manuell": "6", "taeglich_tage": "21"},
           "zeitplan": {"sicherung": "02:10", "wartung_tag": "Sat"},
           "timers": {"backup": {"next": "Sat 2026-12-12 02:10:00 CET", "active": True}, "pruefen": {}, "wartung": {"active": False}}},
          open(os.path.join(tmp, "wartung.json"), "w"))
b = txt(adm.get("/admin/konfiguration/server"))
check('value="21"' in b and 'value="02:10"' in b and '<option value="Sat" selected' in b and "aus" in b, "current values shown")
form = {"csrf": "t", "action": "zeitplan", "tage": "30", "neubau": "4", "manuell": "8", "sicherung": "02:30", "pruefung": "07:00",
        "wartung_an": "1", "wartung_tag": "taeglich", "wartung_zeit": "03:45", "neustart_an": "1", "neustart": "05:00"}
for bad, msg in (({"tage": "0"}, "1 bis 365"), ({"sicherung": "25:00"}, "Format 03:15"), ({"wartung_tag": "Xyz"}, "Wochentag"),
                 ({"neustart": "x"}, "Format 04:30"), ({"manuell": "5;rm"}, "1 bis 50")):
    r = adm.post("/admin/wartung/auftrag", data=dict(form, **bad), follow_redirects=True)
    check(msg in txt(r) and not os.listdir(os.path.join(tmp, "jobs", "queue")), "rejected " + msg)
r = adm.post("/admin/wartung/auftrag", data=form)
job = json.load(open(os.path.join(tmp, "jobs", "queue", os.listdir(os.path.join(tmp, "jobs", "queue"))[0])))
check(job["action"] == "zeitplan" and job["param"] == "30|4|8|02:30|07:00|1|taeglich|03:45|0|05:00", "job param: " + job["param"])
check(mf.post("/admin/wartung/auftrag", data=form).status_code == 403, "leader cannot")
with app.test_request_context():
    p, err = A.zeitplan_param({**form, "neustart_an": "", "wartung_an": "", "app_update": "1"})
check(p == "30|4|8|02:30|07:00|0|taeglich|03:45|1|aus" and err is None, "toggles off")

# ---- scripts/zeitplan.py und runner auf einer Kopie
repo = os.path.join(tmp, "repo"); os.makedirs(repo + "/scripts"); os.makedirs(repo + "/data")
for f in ("zeitplan.py", "proxy.py", "safeio.py", "runner.py"):
    shutil.copy(os.path.join(SRC, "scripts", f), repo + "/scripts/" + f)
open(repo + "/.env", "w").write("SECRET_KEY=abc\nBACKUP_KEEP_TAGE=14\n# BACKUP_KEEP_MANUELL=9\n")
sysd, apt = os.path.join(tmp, "systemd"), os.path.join(tmp, "apt", "52schuetzen-upgrades"); os.makedirs(os.path.dirname(apt))
env = dict(os.environ, ZEITPLAN_SYSTEMD_DIR=sysd, ZEITPLAN_APT_CONF=apt, ZEITPLAN_NO_SYSTEMCTL="1")
r = subprocess.run([sys.executable, "-I", repo + "/scripts/zeitplan.py", job["param"]], capture_output=True, text=True, env=env, cwd=repo)
check(r.returncode == 0 and "Wartung täglich 03:45" in r.stdout, "script ran: " + r.stdout + r.stderr)
e = open(repo + "/.env").read()
check("SECRET_KEY=abc" in e and "BACKUP_KEEP_TAGE=30" in e and "BACKUP_KEEP_NEUBAU=4" in e and "BACKUP_KEEP_MANUELL=8" in e
      and "# BACKUP_KEEP_MANUELL=9" in e and "WARTUNG_APP_UPDATE=0" in e, ".env updated")
check("OnCalendar=\nOnCalendar=*-*-* 02:30:00" in open(sysd + "/schuetzen-backup.timer.d/zeitplan.conf").read(), "backup timer")
check("OnCalendar=*-*-* 03:45:00" in open(sysd + "/schuetzen-wartung.timer.d/zeitplan.conf").read(), "daily maintenance")
check('Automatic-Reboot "true"' in open(apt).read() and '"05:00"' in open(apt).read(), "reboot time")
st = json.load(open(repo + "/data/wartung.json"))
check(st["zeitplan"]["tage"] == 30 and st["keep"]["manuell"] == "8", "status written")
check("enable --now schuetzen-wartung.timer" in r.stdout, "timer enabled")
r = subprocess.run([sys.executable, "-I", repo + "/scripts/zeitplan.py", "14|3|5|03:15|06:30|0|Sun|04:00|1|aus"], capture_output=True, text=True, env=env)
check("disable --now schuetzen-wartung.timer" in r.stdout and "Sun *-*-* 04:00:00" in open(sysd + "/schuetzen-wartung.timer.d/zeitplan.conf").read()
      and 'Automatic-Reboot "false"' in open(apt).read(), "maintenance off, reboot off")
for bad in ("14|3|5|03:15|06:30|1|Sun|04:00|1", "14|3|5|03:15\nOnCalendar=x|06:30|1|Sun|04:00|1|aus", "999|3|5|03:15|06:30|1|Sun|04:00|1|aus",
            "14|3|5|03:15|06:30|1|Sun; rm|04:00|1|aus", "14|3|5|3:15|06:30|1|Sun|04:00|1|aus"):
    r = subprocess.run([sys.executable, "-I", repo + "/scripts/zeitplan.py", bad], capture_output=True, text=True, env=env)
    check(r.returncode == 2 and "Abgelehnt" in r.stdout, "script rejects " + bad[:30])
sys.path.insert(0, repo + "/scripts")
import runner
cmd, err = runner.build_command("zeitplan", "14|3|5|03:15|06:30|1|Sun|04:00|1|04:30")
check(err is None and cmd[-1] == "14|3|5|03:15|06:30|1|Sun|04:00|1|04:30" and cmd[-2].endswith("zeitplan.py"), "runner command")
check(runner.build_command("zeitplan", "kaputt")[1] and runner.build_command("zeitplan", None)[1], "runner rejects")
print("KONFIGURATION OK", ok)
