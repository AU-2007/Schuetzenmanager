"""Benachrichtigungen per E-Mail: SMTP-Einstellungen, Bestätigungslink, Auswahl je Art, Absage nach Aufstellung.
Läuft gegen einen kleinen SMTP-Server im Test (echter Versand über smtplib, ohne Netz)."""
import os, sys, tempfile, io, contextlib, sqlite3, re, socketserver, threading, time
from datetime import date, timedelta, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tmp = tempfile.mkdtemp(); os.environ["DB_PATH"] = tmp + "/t.db"; os.environ["ADMIN_PASSWORD"] = "adminpass1"; os.environ["ADMIN_2FA"] = "0"
sys.path.insert(0, os.path.join(ROOT, "app"))
with contextlib.redirect_stdout(io.StringIO()):
    import app as A
app = A.app; app.config["TESTING"] = True
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1

INBOX = []
class SMTP(socketserver.StreamRequestHandler):
    def handle(self):
        w = lambda l: self.wfile.write((l + "\r\n").encode())
        w("220 test"); rcpt = []
        while True:
            line = self.rfile.readline().decode().strip()
            if not line: return
            cmd = line[:4].upper()
            if cmd in ("EHLO", "HELO"): w("250 test")
            elif cmd == "MAIL": w("250 ok")
            elif cmd == "RCPT": rcpt.append(re.search(r"<(.*)>", line).group(1)); w("250 ok")
            elif cmd == "DATA":
                w("354 go"); data = []
                while True:
                    l = self.rfile.readline().decode()
                    if l.strip() == ".": break
                    data.append(l)
                INBOX.append((rcpt[:], "".join(data))); rcpt.clear(); w("250 queued")
            elif cmd == "QUIT": w("221 bye"); return
            else: w("250 ok")
srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), SMTP); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
PORT = srv.server_address[1]
def wait_mail(n, timeout=5):
    t = time.time()
    while len(INBOX) < n and time.time() - t < timeout: time.sleep(0.05)
    return len(INBOX) >= n
def body(i=-1):
    import email, email.policy
    msg = email.message_from_string(INBOX[i][1], policy=email.policy.default)
    return msg, msg.get_content()

db = sqlite3.connect(tmp + "/t.db"); db.row_factory = sqlite3.Row
db.execute("UPDATE users SET must_change_pw=0")
H = A.generate_password_hash("passwort12")
U = {n: db.execute("INSERT INTO users(name, first_name, username, password_hash, role, active, must_change_pw) VALUES(?,?,?,?,?,1,0)",
                   (n.title() + " Muster", n.title(), n, H, role)).lastrowid for n, role in (("anna", "shooter"), ("bert", "shooter"), ("lisa", "leader"))}
t = db.execute("INSERT INTO teams(name, discipline, leader_id) VALUES('LG 1','LG',?)", (U["lisa"],)).lastrowid
for n in ("anna", "bert"): db.execute("INSERT INTO team_members(team_id, user_id) VALUES(?,?)", (t, U[n]))
d = lambda k: (date.today() + timedelta(days=k)).isoformat()
m = db.execute("INSERT INTO matches(team_id, date, time, opponent, home) VALUES(?,?,'19:00','SV Gegner',1)", (t, d(5))).lastrowid
past = db.execute("INSERT INTO matches(team_id, date, time, opponent, home) VALUES(?,?,'19:00','SV Alt',1)", (t, d(-5))).lastrowid
db.commit()
def login(u, p):
    c = app.test_client(); c.get("/login")
    with c.session_transaction() as s: s["csrf"] = "t"
    c.post("/login", data={"username": u, "password": p, "csrf": "t"})
    return c
def post(c, url, data=None, **kw):
    with c.session_transaction() as s: s["csrf"] = "t"
    return c.post(url, data=dict(data or {}, csrf="t"), **kw)
adm = login("admin", "adminpass1"); anna = login("anna", "passwort12"); bert = login("bert", "passwort12"); lisa = login("lisa", "passwort12")

# ---- ohne SMTP: E-Mail nicht wählbar/eintragbar
check("noch nicht eingerichtet" in anna.get("/profil/benachrichtigungen").get_data(as_text=True), "profile says not configured")
r = post(anna, "/email", {"email": "anna@example.org"}, follow_redirects=True)
check("noch nicht eingerichtet" in r.get_data(as_text=True), "no smtp: rejected")

# ---- SMTP-Einstellungen (nur Admin, Prüfung, Passwort bleibt)
check(post(anna, "/verein/email", {"smtp_host": "x"}).status_code == 403, "shooter cannot set smtp")
r = post(adm, "/verein/email", {"smtp_host": "evil host;rm", "smtp_port": "587"}, follow_redirects=True)
with app.app_context(): check(A.setting("smtp_host") == "", "invalid host not saved")
post(adm, "/verein/email", {"smtp_host": "127.0.0.1", "smtp_port": str(PORT), "smtp_security": "none", "smtp_user": "",
                            "smtp_pass": "geheim", "smtp_from": "verein@example.org"})
post(adm, "/verein/email", {"smtp_host": "127.0.0.1", "smtp_port": str(PORT), "smtp_security": "none", "smtp_user": "",
                            "smtp_pass": "", "smtp_from": "verein@example.org"})
with app.app_context(): check(A.setting("smtp_pass") == "geheim" and A.mail_ready(), "password kept when blank")
b = adm.get("/verein").get_data(as_text=True)
check("geheim" not in b and "(gespeichert, leer = behalten)" in b, "password never shown")
r = post(adm, "/verein/email", {"action": "test", "to": "admin@example.org"}, follow_redirects=True)
check("Test-Mail an admin@example.org verschickt" in r.get_data(as_text=True) and wait_mail(1), "test mail")
msg, _ = body()
check(msg["From"].endswith("<verein@example.org>") and INBOX[-1][0] == ["admin@example.org"], msg["From"])

# ---- Adresse bestätigen
check("ungültig" in post(anna, "/email", {"email": "kein-mail"}, follow_redirects=True).get_data(as_text=True), "invalid address")
n0 = len(INBOX)
r = post(anna, "/email", {"email": "anna@example.org"}, follow_redirects=True)
check("Bestätigungslink an anna@example.org" in r.get_data(as_text=True) and wait_mail(n0 + 1), "confirmation sent")
_, text = body()
link = re.search(r"http://localhost(/email/bestaetigen/[\w-]+)", text).group(1)
check("noch nicht bestätigt" in anna.get("/profil/benachrichtigungen").get_data(as_text=True), "pending shown")
r = post(anna, "/email", {"email": "anna2@example.org"}, follow_redirects=True)
check("eine Minute warten" in r.get_data(as_text=True), "rate limited")
other = app.test_client()
r = other.get(link, follow_redirects=True)
check("ist bestätigt" in r.get_data(as_text=True), "confirm without login")
check(db.execute("SELECT email_ok FROM users WHERE id=?", (U["anna"],)).fetchone()[0] == 1, "verified")
check("ungültig oder wurde schon benutzt" in other.get(link, follow_redirects=True).get_data(as_text=True), "link single use")
check(other.get("/email/bestaetigen/kurz").status_code == 404, "short token")
# Bert: Adresse eingetragen, aber nicht bestätigt
db.execute("UPDATE users SET email='bert@example.org', email_ok=0 WHERE id=?", (U["bert"],))
db.execute("UPDATE users SET email='lisa@example.org', email_ok=1 WHERE id=?", (U["lisa"],)); db.commit()

# ---- Auswahl je Art
post(anna, "/push/einstellungen", {"notify_remind": "email", "notify_lineup": "beides", "notify_absage": "bogus"})
row = db.execute("SELECT notify_remind, notify_lineup, notify_absage FROM users WHERE id=?", (U["anna"],)).fetchone()
check(tuple(row) == ("email", "beides", "push"), tuple(row))
check("notify_absage" not in anna.get("/profil/benachrichtigungen").get_data(as_text=True), "absage option only for leaders")
check('name="notify_absage"' in lisa.get("/profil/benachrichtigungen").get_data(as_text=True), "leader sees absage option")
post(bert, "/push/einstellungen", {"notify_remind": "email", "notify_lineup": "email"})
post(lisa, "/push/einstellungen", {"notify_remind": "aus", "notify_lineup": "aus", "notify_absage": "email"})

# ---- Aufstellung -> E-Mail an Anna (bestätigt), nicht an Bert (unbestätigt)
n0 = len(INBOX)
post(lisa, f"/wettkampf/{m}/aufstellung", {"lineup": [U["anna"], U["bert"]]})
check(wait_mail(n0 + 1), "lineup mail")
time.sleep(0.5)
got = [r for r, _ in INBOX[n0:]]
check(got == [["anna@example.org"]], f"only verified: {got}")
msg, text = body()
check(msg["Subject"] == "Du bist aufgestellt" and "SV Gegner" in text and "Hallo Anna" in text and "abschalten" in text, text)

# ---- Absage nach Aufstellung -> Mannschaftsführerin per E-Mail
n0 = len(INBOX)
post(anna, f"/wettkampf/{m}/verfuegbarkeit", {"status": "nein"})
check(wait_mail(n0 + 1), "absage mail")
msg, text = body()
check(INBOX[-1][0] == ["lisa@example.org"] and "Absage: Anna Muster" == msg["Subject"] and "Aufstellung prüfen" in text, text)
n0 = len(INBOX)
post(anna, f"/wettkampf/{m}/verfuegbarkeit", {"status": "nein"}); time.sleep(0.6)
check(len(INBOX) == n0, "no repeat for same status")
db.execute("INSERT INTO lineup(match_id, user_id) VALUES(?,?)", (past, U["bert"])); db.commit()
post(bert, f"/wettkampf/{past}/verfuegbarkeit", {"status": "nein", "confirm_past": "1"}); time.sleep(0.6)
check(len(INBOX) == n0, "no absage mail for past match")
db.execute("DELETE FROM lineup WHERE match_id=? AND user_id=?", (m, U["bert"])); db.commit()
post(bert, f"/wettkampf/{m}/verfuegbarkeit", {"status": "nein"}); time.sleep(0.6)
check(len(INBOX) == n0, "not lined up: no mail")

# ---- Erinnerung (automatisch) per E-Mail
db.execute("DELETE FROM availability"); db.execute("INSERT OR REPLACE INTO settings(key, value) VALUES('remind_days','5')"); db.commit()
n0 = len(INBOX)
sent = A.run_reminders(datetime.combine(date.today(), datetime.min.time()).replace(hour=12))
check(sent == 1 and wait_mail(n0 + 1) and INBOX[-1][0] == ["anna@example.org"], f"reminder mail {sent}")
check(A.run_reminders(datetime.combine(date.today(), datetime.min.time()).replace(hour=13)) == 0, "reminder once")

# ---- Test-Knopf schickt auch E-Mail
n0 = len(INBOX)
r = post(anna, "/push/test", follow_redirects=True)
check("E-Mail an anna@example.org" in r.get_data(as_text=True) and wait_mail(n0 + 1), "test button mails")

# ---- SMTP-Fehler: keine Ausnahme, freundliche Meldung
srv.shutdown(); srv.server_close()
r = post(adm, "/verein/email", {"action": "test", "to": "admin@example.org"}, follow_redirects=True)
check("Versand fehlgeschlagen" in r.get_data(as_text=True), "smtp down handled")
post(adm, "/verein/email", {"smtp_host": ""})
with app.app_context(): check(not A.mail_ready() and A.setting("smtp_pass") == "", "switch off clears password")
print("MAIL OK", ok)
