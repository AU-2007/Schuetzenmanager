"""Nochmal auf die gewählte Antwort tippen nimmt sie zurück (wieder „offen“):
Wettkampf, Training, Event und Terminabstimmung."""
import os, sys, tempfile, io, contextlib, sqlite3
from datetime import date, timedelta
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
db = sqlite3.connect(tmp + "/t.db")
db.execute("UPDATE users SET must_change_pw=0")
uid = db.execute("INSERT INTO users(name, first_name, username, password_hash, role, active, must_change_pw) VALUES('Muster Anna','Anna','anna',?,'shooter',1,0)",
                 (A.generate_password_hash("passwort12"),)).lastrowid
admin = db.execute("SELECT id FROM users WHERE username='admin'").fetchone()[0]
tid = db.execute("INSERT INTO teams(name, discipline) VALUES('LG 1','Luftgewehr')").lastrowid
db.execute("INSERT INTO team_members(team_id, user_id) VALUES(?,?)", (tid, uid))
tomorrow = date.today() + timedelta(days=1)
mid = db.execute("INSERT INTO matches(team_id, date, time, opponent) VALUES(?,?, '18:30', 'SV Test')", (tid, tomorrow.isoformat())).lastrowid
sid = db.execute("INSERT INTO training_slots(weekday, start, end, lanes) VALUES(?, '19:00', '21:00', 6)", (tomorrow.weekday(),)).lastrowid
eid = db.execute("INSERT INTO events(title, date, status, created_by, created_at) VALUES('Feier', ?, 'fest', ?, datetime('now'))", (tomorrow.isoformat(), admin)).lastrowid
pid = db.execute("INSERT INTO events(title, status, created_by, created_at) VALUES('Abstimmung', 'abstimmung', ?, datetime('now'))", (admin,)).lastrowid
o1 = db.execute("INSERT INTO event_options(event_id, date) VALUES(?,?)", (pid, (tomorrow + timedelta(days=7)).isoformat())).lastrowid
o2 = db.execute("INSERT INTO event_options(event_id, date) VALUES(?,?)", (pid, (tomorrow + timedelta(days=8)).isoformat())).lastrowid
db.commit()
c = app.test_client(); c.get("/login")
with c.session_transaction() as s: s["csrf"] = "t"
c.post("/login", data={"username": "anna", "password": "passwort12", "csrf": "t"})
def post(url, **data):
    with c.session_transaction() as s_: s_["csrf"] = "t"
    return c.post(url, data=dict(data, csrf="t"), follow_redirects=True)
one = lambda sql, *a: db.execute(sql, a).fetchone()

# Wettkampf
post(f"/wettkampf/{mid}/verfuegbarkeit", status="ja")
b = c.get(f"/wettkampf/{mid}").get_data(as_text=True)
check('value="offen"' in b and 'aria-pressed="true"' in b, "selected button now sends offen")
r = post(f"/wettkampf/{mid}/verfuegbarkeit", status="offen")
check(one("SELECT 1 FROM availability WHERE match_id=? AND user_id=?", mid, uid) is None, "match answer removed")
check("wieder offen" in r.get_data(as_text=True), "flash")
check('value="offen"' not in c.get(f"/wettkampf/{mid}").get_data(as_text=True), "nothing selected afterwards")
check('value="offen"' not in c.get("/").get_data(as_text=True), "overview: nothing selected")
check(post(f"/wettkampf/{mid}/verfuegbarkeit", status="quatsch").status_code == 403, "invalid status")

# Training
iso = tomorrow.isoformat()
post(f"/training/{sid}/{iso}/rueckmeldung", status="spaeter")
check(one("SELECT status FROM training_rsvp WHERE slot_id=? AND date=? AND user_id=?", sid, iso, uid)[0] == "spaeter", "training saved")
check('value="offen"' in c.get(f"/training/{sid}/{iso}").get_data(as_text=True), "training toggle button")
post(f"/training/{sid}/{iso}/rueckmeldung", status="offen")
check(one("SELECT 1 FROM training_rsvp WHERE slot_id=? AND date=? AND user_id=?", sid, iso, uid) is None, "training answer removed")

# Event
post(f"/veranstaltung/{eid}/antwort", status="ja", guests="0")
check('value="offen"' in c.get(f"/veranstaltung/{eid}").get_data(as_text=True), "event toggle button")
post(f"/veranstaltung/{eid}/antwort", status="offen")
check(one("SELECT 1 FROM event_rsvp WHERE event_id=? AND user_id=?", eid, uid) is None, "event answer removed")

# Terminabstimmung: abgewählte Vorschläge verlieren die Stimme
post(f"/veranstaltung/{pid}/abstimmen", **{f"v{o1}": "ja", f"v{o2}": "nein"})
check(db.execute("SELECT COUNT(*) FROM event_votes WHERE user_id=?", (uid,)).fetchone()[0] == 2, "two votes")
post(f"/veranstaltung/{pid}/abstimmen", **{f"v{o1}": "ja"})
check([r[0] for r in db.execute("SELECT option_id FROM event_votes WHERE user_id=?", (uid,))] == [o1], "deselected vote removed")
r = post(f"/veranstaltung/{pid}/abstimmen")
check(db.execute("SELECT COUNT(*) FROM event_votes WHERE user_id=?", (uid,)).fetchone()[0] == 0 and "Zurückgenommen" in r.get_data(as_text=True), "all removed")
check("mindestens einem" in post(f"/veranstaltung/{pid}/abstimmen").get_data(as_text=True), "empty without prior votes")
print("ZURUECKNEHMEN OK", ok)
