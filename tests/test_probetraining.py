"""Probetraining: Anfragen von der Webseite (Schlüssel), Liste, Zusage/Absage mit E-Mail, Rechte, Löschfrist."""
import os, sys, tempfile, io, json, contextlib, sqlite3, re
from datetime import date, timedelta, datetime
tmp = tempfile.mkdtemp(); os.environ["DB_PATH"] = os.path.join(tmp, "t.db"); os.environ["ADMIN_PASSWORD"] = "adminpass1"; os.environ["ADMIN_2FA"] = "0"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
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
pw = A.generate_password_hash("passwort12")
tr = db.execute("INSERT INTO users(name, username, password_hash, role, active, must_change_pw) VALUES('Trainer, Tom','tt',?, 'trainer',1,0)", (pw,)).lastrowid
db.execute("INSERT INTO users(name, username, password_hash, role, active, must_change_pw) VALUES('Schütze, Sam','ss',?, 'shooter',1,0)", (pw,))
db.execute("INSERT INTO settings(key, value) VALUES('club_name', 'SV Musterdorf')")
# Training jeden Tag, damit es immer Termine gibt; eins davon fällt aus
slots = [db.execute("INSERT INTO training_slots(weekday, start, end, title) VALUES(?,?,?,?)", (wd, "18:00", "20:00", "Luftgewehr")).lastrowid for wd in range(7)]
tomorrow = date.today() + timedelta(days=1)
db.execute("INSERT INTO training_cancel(slot_id, date, reason) VALUES(?,?,?)", (slots[tomorrow.weekday()], tomorrow.isoformat(), "Feier"))
db.commit()
adm, trc, sh, anon = login("admin", "adminpass1"), login("tt", "passwort12"), login("ss", "passwort12"), app.test_client()
mails, pushes = [], []
A.MAIL_TEST_HOOK = lambda to, subj, text: mails.append((to, subj, text)) or True
A.PUSH_TEST_HOOK = lambda uids, title, body, url: pushes.append((uids, title, body, url))

# ---- aus / ohne Schlüssel
check(anon.get("/api/probetraining/termine").status_code == 404, "off -> 404")
check(anon.post("/api/probetraining", json={}).status_code == 404, "post off -> 404")
check(sh.get("/admin/konfiguration/webseite").status_code == 403 and trc.get("/admin/konfiguration/webseite").status_code == 403, "config admin only")
r = adm.post("/admin/konfiguration/webseite", data={"csrf": "t", "action": "key"})
key = re.search(r'value="([A-Za-z0-9_-]{40,})" readonly', txt(r)).group(1)
check(r.headers.get("Cache-Control") == "no-store" and key not in txt(adm.get("/admin/konfiguration/webseite")), "key shown once")
wed = [date.today() + timedelta(days=i) for i in range(1, 29) if (date.today() + timedelta(days=i)).weekday() == 2]
r = adm.post("/admin/konfiguration/webseite", data={"csrf": "t", "action": "save", "on": "1", "keep": "90", "days": "28",
                                                   "weekday": "2", "time": "17:00", "blocked": f"{wed[1].isoformat()}\n2001-01-01 kaputt",
                                                   "disciplines": "Luftgewehr\nBogen\n", "address": "Am Stotz 5, Musterdorf"}, follow_redirects=True)
check("Gespeichert" in txt(r), "saved")
check("14 bis 365" in txt(adm.post("/admin/konfiguration/webseite", data={"csrf": "t", "action": "save", "keep": "3", "days": "21"}, follow_redirects=True)), "keep range")
check("Wochentag und Uhrzeit" in txt(adm.post("/admin/konfiguration/webseite", data={"csrf": "t", "action": "save", "keep": "90", "days": "21", "weekday": "9", "time": "25:00"}, follow_redirects=True)), "weekday/time check")
check(db.execute("SELECT value FROM settings WHERE key='trial_blocked'").fetchone()[0] == wed[1].isoformat(), "blocked: past and junk dropped")
H = {"Authorization": "Bearer " + key}
for bad in ({}, {"Authorization": "Bearer " + "x" * 40}, {"Authorization": key}):
    check(anon.get("/api/probetraining/termine", headers=bad).status_code == 401, "bad key")

# ---- Termine
d = anon.get("/api/probetraining/termine", headers=H).get_json()
check(d["disziplinen"] == ["Luftgewehr", "Bogen"] and d["verein"] == "SV Musterdorf" and "jugend" in d["altersgruppen"], "meta")
ids = [t["id"] for t in d["termine"]]
check(ids == [x.isoformat() for x in wed if x != wed[1]], "only Wednesdays, blocked left out: %s" % ids)
check(all(t["start"] == "17:00" and t["weekday"] == "Mittwoch" for t in d["termine"]) and d["uhrzeit"] == "17:00", "fixed time")
check(db.execute("SELECT value FROM settings WHERE key='trial_seen'").fetchone()[0][:10] == date.today().isoformat(), "seen stored")

# ---- Anfrage anlegen
term = d["termine"][1]
good = {"name": "Max Mustermann", "email": "Max@Example.com", "telefon": "0171 1234567", "altersgruppe": "erwachsen",
        "disziplin": "Bogen", "termin": term["id"], "wunsch": "lieber abends", "nachricht": "Ich war früher im Verein.\nLG",
        "einwilligung": True, "besucher_ip": "203.0.113.7"}
r = anon.post("/api/probetraining", json=dict(good, einwilligung=False, email="kaputt", disziplin="Panzer", termin=wed[1].isoformat(), telefon="<b>"), headers=H)
f = r.get_json()["fields"]
check(r.status_code == 422 and set(f) == {"einwilligung", "email", "disziplin", "termin", "telefon"}, "validation: %s" % f)
f = anon.post("/api/probetraining", json=dict(good, telefon="", termin=""), headers=H).get_json()["fields"]
check(set(f) == {"telefon", "termin"}, "phone and date required: %s" % f)
check(anon.post("/api/probetraining", data="nojson", headers=H).status_code == 400, "no json")
r = anon.post("/api/probetraining", json=good, headers=H)
rid = r.get_json()["id"]
check(r.status_code == 201, "created")
row = db.execute("SELECT name, email, status, slot_id, wish_date, ip_hash, consent_at FROM trial_requests WHERE id=?", (rid,)).fetchone()
check(row[:5] == ("Max Mustermann", "max@example.com", "neu", None, term["date"]) and row[5] and "203.0" not in row[5] and row[6], "stored: %s" % (row,))
check(pushes and tr in pushes[-1][0] and "Max Mustermann" in pushes[-1][2] and pushes[-1][3] == f"/probetraining/{rid}", "staff notified")
check(not any(u for u in pushes[-1][0] if db.execute("SELECT role FROM users WHERE id=?", (u,)).fetchone()[0] == "shooter"), "shooters not notified")
# Spam-Bremse
for i in range(2):
    anon.post("/api/probetraining", json=dict(good, name=f"Wdh {i}", email="" if i == 0 else good["email"]), headers=H)
r = anon.post("/api/probetraining", json=dict(good, name="Zu viel"), headers=H)
check(r.status_code == 429, "rate limit per visitor")
check(anon.post("/api/probetraining", json=dict(good, name="Andere IP", besucher_ip="198.51.100.2"), headers=H).status_code == 201, "other visitor ok")
# CSRF gilt nicht, Sitzung allein reicht nicht
check(adm.post("/api/probetraining", json=good).status_code == 401, "session is no key")

# ---- Liste, Menü, Rechte
check(sh.get("/probetraining").status_code == 403 and sh.get(f"/probetraining/{rid}").status_code == 403, "shooter 403")
check(anon.get("/probetraining").status_code == 302, "login needed")
b = txt(trc.get("/probetraining"))
check("Max Mustermann" in b and "Neu (4)" in b, "list for trainer")
check("menu-count" in txt(trc.get("/")) and "neue Anfragen" in txt(trc.get("/")), "badge and home hint")
check("menu-count" not in txt(sh.get("/")) and "Probetraining" not in txt(sh.get("/")), "nothing for shooters")
b = txt(trc.get(f"/probetraining/{rid}"))
check("mailto:max@example.com" in b and 'href="tel:01711234567"' in b and "Ich war früher im Verein." in b and "(von Max gewählt)" in b, "detail")
check('name="uhrzeit" value="17:00"' in b and 'name="datum"' not in b, "only time editable")
check("Am Stotz 5, Musterdorf" in b and "Hallo Max" in b, "answer draft with address")

# ---- Zusage mit Mail (Versand eingerichtet)
db.execute("INSERT INTO settings(key, value) VALUES('mail_sender', 'verein@example.com') ON CONFLICT(key) DO UPDATE SET value=excluded.value"); db.commit()
A.mail_ready = lambda: True
r = trc.post(f"/probetraining/{rid}", data={"csrf": "t", "action": "zusage", "uhrzeit": "18:00", "datum": "2030-01-01", "answer": "Hallo Max,\nkomm vorbei.", "mail": "1"}, follow_redirects=True)
row = db.execute("SELECT status, conf_date, conf_time, mailed, decided_by FROM trial_requests WHERE id=?", (rid,)).fetchone()
check(row == ("zugesagt", term["date"], "18:00", 1, tr), "accepted, date fixed, time changed: %s" % (row,))
other = {"slot_id": slots[date.fromisoformat(term["date"]).weekday()], "date": term["date"]}
check(mails and mails[-1][0] == "max@example.com" and "Dein Probetraining" in mails[-1][1] and "komm vorbei" in mails[-1][2], "mail sent")
check("Die Antwort ging per E-Mail" in txt(r), "flash")
# Trainingsseite zeigt den Gast
check("Probetraining:" in txt(trc.get(f"/training/{other['slot_id']}/{other['date']}")) and "Max Mustermann" in txt(trc.get(f"/training/{other['slot_id']}/{other['date']}")), "guest on training page")
check("Max Mustermann" not in txt(sh.get(f"/training/{other['slot_id']}/{other['date']}")), "guest hidden from shooters")
b = txt(trc.get("/probetraining"))
check("Kommende Probetrainings" in b and "Neu (3)" in b, "moved to coming")
# Freier Termin, fehlerhafte Eingaben
rid2 = db.execute("SELECT id FROM trial_requests WHERE name='Wdh 0'").fetchone()[0]
b = txt(trc.get(f"/probetraining/{rid2}"))
check("keine E-Mail" in b and "anrufen" in b and 'name="mail"' not in b, "no email: call hint")
r = trc.post(f"/probetraining/{rid2}", data={"csrf": "t", "action": "zusage", "uhrzeit": "x", "answer": "a"}, follow_redirects=True)
check("Uhrzeit wie 17:00" in txt(r) and db.execute("SELECT status FROM trial_requests WHERE id=?", (rid2,)).fetchone()[0] == "neu", "bad time")
check("Bitte einen Text" in txt(trc.post(f"/probetraining/{rid2}", data={"csrf": "t", "action": "absage", "answer": " "}, follow_redirects=True)), "empty answer")
n_mail = len(mails)
trc.post(f"/probetraining/{rid2}", data={"csrf": "t", "action": "zusage", "uhrzeit": "17:30", "answer": "ok", "mail": "1"})
check(db.execute("SELECT status, conf_time, mailed FROM trial_requests WHERE id=?", (rid2,)).fetchone() == ("zugesagt", "17:30", 0) and len(mails) == n_mail, "no email -> no mail")
# Absage ohne eingerichteten Versand
A.mail_ready = lambda: False
rid3 = db.execute("SELECT id FROM trial_requests WHERE name='Wdh 1'").fetchone()[0]
r = trc.post(f"/probetraining/{rid3}", data={"csrf": "t", "action": "absage", "answer": "Leider nicht", "mail": "1"}, follow_redirects=True)
check(db.execute("SELECT status, mailed FROM trial_requests WHERE id=?", (rid3,)).fetchone() == ("abgesagt", 0) and "nicht eingerichtet" in txt(r), "decline, mail not ready")
# Nach dem Termin, Notiz, wieder öffnen
trc.post(f"/probetraining/{rid}", data={"csrf": "t", "action": "da"})
check(db.execute("SELECT status, outcome FROM trial_requests WHERE id=?", (rid,)).fetchone() == ("erledigt", "da"), "attended")
trc.post(f"/probetraining/{rid}", data={"csrf": "t", "action": "notiz", "note": "<script>x</script> will Mitglied werden"})
b = txt(trc.get(f"/probetraining/{rid}"))
check("&lt;script&gt;x&lt;/script&gt;" in b and "<script>x</script>" not in b, "note escaped")
check(trc.post(f"/probetraining/{rid}", data={"csrf": "t", "action": "bla"}).status_code == 400, "bad action")
# Löschen nur Admin
check(trc.post(f"/probetraining/{rid3}", data={"csrf": "t", "action": "loeschen"}).status_code == 403, "trainer cannot delete")
adm.post(f"/probetraining/{rid3}", data={"csrf": "t", "action": "loeschen"})
check(db.execute("SELECT COUNT(*) FROM trial_requests WHERE id=?", (rid3,)).fetchone()[0] == 0, "admin deletes")
# Profil: Benachrichtigung „Probetraining“ nur für zuständige Rollen
check("notify_probe" in txt(trc.get("/profil/benachrichtigungen")) and "notify_probe" not in txt(sh.get("/profil/benachrichtigungen")), "notify option by role")
trc.post("/push/einstellungen", data={"csrf": "t", "notify_remind": "push", "notify_lineup": "push", "notify_absage": "push", "notify_event": "push", "notify_probe": "aus"})
check(db.execute("SELECT notify_probe FROM users WHERE id=?", (tr,)).fetchone()[0] == "aus", "notify_probe saved")
n = len(pushes)
anon.post("/api/probetraining", json=dict(good, name="Leise", besucher_ip="192.0.2.9"), headers=H)
check(len(pushes) == n or tr not in pushes[-1][0], "trainer opted out")

# ---- Löschfrist
old = (date.today() - timedelta(days=200)).isoformat()
db.execute("INSERT INTO trial_requests(created_at, name, email, consent_at, status, conf_date) VALUES(?,?,?,?,?,?)", (old + "T10:00:00", "Alt", "a@example.com", old, "erledigt", old))
db.execute("INSERT INTO trial_requests(created_at, name, email, consent_at, status, conf_date) VALUES(?,?,?,?,?,?)", (old + "T10:00:00", "Alt, Termin bald", "b@example.com", old, "zugesagt", (date.today() + timedelta(days=3)).isoformat()))
db.commit()
A.trial_cleanup()
names = [r[0] for r in db.execute("SELECT name FROM trial_requests")]
check("Alt" not in names and "Alt, Termin bald" in names and "Max Mustermann" in names, "cleanup by date: %s" % names)

# ---- Schlüssel löschen
adm.post("/admin/konfiguration/webseite", data={"csrf": "t", "action": "forget"})
check(anon.get("/api/probetraining/termine", headers=H).status_code == 404, "forgotten")
print("PROBETRAINING OK", ok)
