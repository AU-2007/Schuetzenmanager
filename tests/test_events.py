"""Events: anlegen (Rechte), Zielgruppe, fester Termin mit Zusage/Gästen/Höchstzahl/Anmeldeschluss,
Terminabstimmung mit Festlegen, Bearbeiten/Absagen/Löschen, Kalender, Übersicht, Menü."""
import os, sys, tempfile, io, contextlib, sqlite3, re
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
SENT = []
A.PUSH_TEST_HOOK = lambda reach, title, body, url: SENT.append((sorted(reach), title, url))
db = sqlite3.connect(tmp + "/t.db"); db.row_factory = sqlite3.Row
db.execute("UPDATE users SET must_change_pw=0")
H = A.generate_password_hash("passwort12")
U = {n: db.execute("INSERT INTO users(name, first_name, username, password_hash, role, active, must_change_pw) VALUES(?,?,?,?,?,1,0)",
                   (n.title() + " Muster", n.title(), n, H, role)).lastrowid
     for n, role in (("anna", "shooter"), ("bert", "shooter"), ("lisa", "leader"), ("tom", "trainer"), ("olaf", "shooter"))}
ADMIN = db.execute("SELECT id FROM users WHERE username='admin'").fetchone()[0]
t1 = db.execute("INSERT INTO teams(name, discipline, leader_id) VALUES('LG 1','Luftgewehr',?)", (U["lisa"],)).lastrowid
for n in ("anna", "bert"): db.execute("INSERT INTO team_members(team_id, user_id) VALUES(?,?)", (t1, U[n]))
g1 = db.execute("INSERT INTO groups(name) VALUES('Jugend')").lastrowid
db.execute("INSERT INTO user_groups(user_id, group_id) VALUES(?,?)", (U["olaf"], g1))
db.execute("UPDATE users SET cal_token=? WHERE id=?", ("k" * 44, U["anna"]))
db.commit()
d = lambda k: (date.today() + timedelta(days=k)).isoformat()
def login(u, p="passwort12"):
    c = app.test_client(); c.get("/login")
    with c.session_transaction() as s: s["csrf"] = "t"
    c.post("/login", data={"username": u, "password": p, "csrf": "t"})
    return c
def post(c, url, data=None, **kw):
    with c.session_transaction() as s: s["csrf"] = "t"
    return c.post(url, data=dict(data or {}, csrf="t"), **kw)
adm = login("admin", "adminpass1"); anna = login("anna"); bert = login("bert"); lisa = login("lisa"); tom = login("tom"); olaf = login("olaf")
last_id = lambda: db.execute("SELECT MAX(id) FROM events").fetchone()[0]

# ---- Menü: eigener Reiter, Burger-Markup
b = anna.get("/").get_data(as_text=True)
check('href="/veranstaltungen"' in b and ">Events</a>" in b and 'class="tabbar"' in b and "<span>Events</span>" in b, "nav tab + bottom bar")

# ---- Rechte zum Anlegen
check(anna.get("/veranstaltungen/neu").status_code == 403, "shooter cannot create")
check("+ Neues Event" not in anna.get("/veranstaltungen").get_data(as_text=True), "no create button for shooter")
check(tom.get("/veranstaltungen/neu").status_code == 200 and lisa.get("/veranstaltungen/neu").status_code == 200, "trainer/leader can")
check("Bitte ein Datum" in post(tom, "/veranstaltungen/neu", {"title": "X", "mode": "fest"}, follow_redirects=True).get_data(as_text=True), "date required")
check("mindestens zwei" in post(tom, "/veranstaltungen/neu", {"title": "X", "mode": "abstimmung", "o0_date": d(5)}, follow_redirects=True).get_data(as_text=True), "poll needs 2 options")
check("Ende liegt vor" in post(tom, "/veranstaltungen/neu", {"title": "X", "mode": "fest", "date": d(5), "end_date": d(3)}, follow_redirects=True).get_data(as_text=True), "end before start")
check(db.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0, "nothing saved on errors")

# ---- Fester Termin, ganzer Verein, mehrtägig, mit Höchstzahl und Gästen
SENT.clear()
r = post(tom, "/veranstaltungen/neu", {"title": "Trainingslager Ostern", "kind": "trainingslager", "mode": "fest",
         "date": d(20), "time": "09:00", "end_date": d(22), "end_time": "15:00", "location": "Sportschule",
         "description": "Zeile 1\nZeile 2 <b>fett</b>", "cost": "40 €", "max_people": "4", "allow_guests": "1", "audience": "alle"})
e1 = last_id()
check(r.status_code == 302 and r.headers["Location"].endswith(f"/veranstaltung/{e1}"), "created -> detail")
check(SENT and SENT[-1][1] == "Neu: Trainingslager Ostern" and U["tom"] not in SENT[-1][0] and U["anna"] in SENT[-1][0], f"notify all but creator {SENT}")
b = anna.get(f"/veranstaltung/{e1}").get_data(as_text=True)
check("Trainingslager Ostern" in b and "ab 09:00 Uhr" in b and "Kosten: 40 €" in b and "&lt;b&gt;fett&lt;/b&gt;" in b, "detail page, escaped")
check("Bearbeiten" not in b and "Kommst du?" in b, "shooter sees rsvp, no edit")
post(anna, f"/veranstaltung/{e1}/antwort", {"status": "ja", "guests": "1", "comment": "bringe Kuchen"})
post(bert, f"/veranstaltung/{e1}/antwort", {"status": "ja", "guests": "1"})
r = post(olaf, f"/veranstaltung/{e1}/antwort", {"status": "ja"}, follow_redirects=True)
check("Leider voll" in r.get_data(as_text=True), "max people enforced (2+2 guests = 4)")
post(anna, f"/veranstaltung/{e1}/antwort", {"status": "ja", "guests": "0", "comment": "bringe Kuchen"})
check("Leider voll" not in post(olaf, f"/veranstaltung/{e1}/antwort", {"status": "ja"}, follow_redirects=True).get_data(as_text=True), "own seat counted once")
b = tom.get(f"/veranstaltung/{e1}").get_data(as_text=True)
check("„bringe Kuchen“" in b and ">+1<" in b and "4 von 4 Plätzen belegt – ausgebucht" in b, "people list, guests, full")
check("Noch ohne Antwort (3)" in b, "organizer sees missing answers (lisa, tom, admin)")
post(olaf, f"/veranstaltung/{e1}/antwort", {"status": "nein", "guests": "5"})
check(db.execute("SELECT guests FROM event_rsvp WHERE event_id=? AND user_id=?", (e1, U["olaf"])).fetchone()[0] == 0, "no guests on decline")
check(post(anna, f"/veranstaltung/{e1}/antwort", {"status": "bogus"}).status_code == 403, "invalid status")

# ---- Kalender: mehrtägig, nur Zusagen bzw. auch offene
ics = anna.get(f"/veranstaltung/{e1}.ics").get_data(as_text=True)
check("DTSTART;TZID=Europe/Berlin:" + d(20).replace("-", "") + "T090000" in ics and
      "DTEND;TZID=Europe/Berlin:" + d(22).replace("-", "") + "T150000" in ics, "multi-day ics")
feed = app.test_client().get("/kalender/" + "k" * 44 + ".ics").get_data(as_text=True)
check("SUMMARY:Trainingslager Ostern" in feed and f"veranstaltung-{e1}@" in feed, "event in personal feed")

# ---- Zielgruppe Mannschaft: andere sehen es nicht
post(lisa, "/veranstaltungen/neu", {"title": "Mannschaftsessen", "kind": "feier", "mode": "fest", "date": d(10), "audience": f"t{t1}"})
e2 = last_id()
check(anna.get(f"/veranstaltung/{e2}").status_code == 200 and olaf.get(f"/veranstaltung/{e2}").status_code == 404, "team audience")
check("Mannschaftsessen" not in olaf.get("/veranstaltungen").get_data(as_text=True), "hidden in list")
check(adm.get(f"/veranstaltung/{e2}").status_code == 200, "admin sees all")
check(post(olaf, f"/veranstaltung/{e2}/antwort", {"status": "ja"}).status_code == 404, "outsider cannot answer")
# Gruppe
post(tom, "/veranstaltungen/neu", {"title": "Jugendausflug", "kind": "ausflug", "mode": "fest", "date": d(15), "audience": f"g{g1}"})
e3 = last_id()
check(olaf.get(f"/veranstaltung/{e3}").status_code == 200 and anna.get(f"/veranstaltung/{e3}").status_code == 404, "group audience")

# ---- Terminabstimmung
SENT.clear()
post(lisa, "/veranstaltungen/neu", {"title": "Weihnachtsfeier", "kind": "feier", "mode": "abstimmung", "audience": "alle",
     "o0_date": d(30), "o0_time": "19:00", "o7_date": d(31), "o7_time": "18:00", "o23_date": d(37)})
e4 = last_id()
opts = [r[0] for r in db.execute("SELECT id FROM event_options WHERE event_id=? ORDER BY date", (e4,))]
check(len(opts) == 3 and SENT[-1][1] == "Terminabstimmung: Weihnachtsfeier", "poll created + notified")
b = anna.get("/veranstaltungen").get_data(as_text=True)
check("Terminabstimmungen" in b and "Bitte abstimmen" in b, "list shows poll needing vote")
check("auf deine Antwort" in anna.get("/").get_data(as_text=True) and 'id="events"' in anna.get("/").get_data(as_text=True), "overview counts poll")
post(anna, f"/veranstaltung/{e4}/abstimmen", {f"v{opts[0]}": "ja", f"v{opts[1]}": "nein", f"v{opts[2]}": "vielleicht"})
post(bert, f"/veranstaltung/{e4}/abstimmen", {f"v{opts[0]}": "ja", f"v{opts[1]}": "ja"})
post(olaf, f"/veranstaltung/{e4}/abstimmen", {f"v{opts[0]}": "vielleicht", f"v{opts[1]}": "garbage"})
check(post(tom, f"/veranstaltung/{e4}/abstimmen", {}, follow_redirects=True).get_data(as_text=True).count("mindestens einem") == 1, "empty vote rejected")
b = lisa.get(f"/veranstaltung/{e4}").get_data(as_text=True)
check("3 von 6 haben abgestimmt" in b and "passt am besten" in b and "Termin festlegen" in b, "poll summary")
check(f'value="{opts[0]}" checked' in b, "best option preselected")
check("Termin festlegen" not in anna.get(f"/veranstaltung/{e4}").get_data(as_text=True), "only organizer can fix")
check(post(anna, f"/veranstaltung/{e4}/festlegen", {"option": opts[0]}).status_code == 403, "shooter cannot fix")
check(post(anna, f"/veranstaltung/{e4}/antwort", {"status": "ja"}).status_code == 403, "no rsvp during poll")
SENT.clear()
post(lisa, f"/veranstaltung/{e4}/festlegen", {"option": opts[0]})
ev = db.execute("SELECT * FROM events WHERE id=?", (e4,)).fetchone()
check(ev["status"] == "fest" and ev["date"] == d(30) and ev["time"] == "19:00", "fixed")
rs = dict(db.execute("SELECT user_id, status FROM event_rsvp WHERE event_id=?", (e4,)).fetchall())
check(rs == {U["anna"]: "ja", U["bert"]: "ja", U["olaf"]: "vielleicht"}, f"votes become rsvp {rs}")
check(SENT and SENT[-1][1] == "Termin steht: Weihnachtsfeier" and U["lisa"] not in SENT[-1][0], "fix notified")
check(post(lisa, f"/veranstaltung/{e4}/festlegen", {"option": opts[1]}).status_code == 403, "cannot fix twice")

# ---- Anmeldeschluss
db.execute("UPDATE events SET deadline=? WHERE id=?", (d(-1), e4)); db.commit()
r = post(olaf, f"/veranstaltung/{e4}/antwort", {"status": "ja"}, follow_redirects=True)
check("Anmeldeschluss ist vorbei" in r.get_data(as_text=True), "deadline blocks members")
check("Gespeichert" in post(lisa, f"/veranstaltung/{e4}/antwort", {"status": "ja"}, follow_redirects=True).get_data(as_text=True) or
      db.execute("SELECT status FROM event_rsvp WHERE event_id=? AND user_id=?", (e4, U["lisa"])).fetchone()[0] == "ja", "organizer may still")

# ---- Bearbeiten: nur Ersteller/Admin, Terminänderung benachrichtigt
check(anna.get(f"/veranstaltung/{e1}/bearbeiten").status_code == 403 and lisa.get(f"/veranstaltung/{e1}/bearbeiten").status_code == 403, "edit rights")
SENT.clear()
post(tom, f"/veranstaltung/{e1}/bearbeiten", {"title": "Trainingslager Ostern", "kind": "trainingslager", "date": d(21),
     "time": "09:00", "end_date": d(23), "end_time": "15:00", "audience": "alle", "max_people": "4", "allow_guests": "1"})
check(SENT and SENT[-1][1] == "Neuer Termin: Trainingslager Ostern", "move notified")
SENT.clear()
post(tom, f"/veranstaltung/{e1}/bearbeiten", {"title": "Trainingslager Ostern 2027", "kind": "trainingslager", "date": d(21),
     "time": "09:00", "end_date": d(23), "end_time": "15:00", "audience": "alle"})
check(not SENT and db.execute("SELECT title, max_people FROM events WHERE id=?", (e1,)).fetchone()[:] == ("Trainingslager Ostern 2027", None), "title edit silent")
post(tom, f"/veranstaltung/{e1}/bearbeiten", {"action": "cancel"})
check(db.execute("SELECT status FROM events WHERE id=?", (e1,)).fetchone()[0] == "abgesagt" and SENT[-1][1].startswith("Abgesagt"), "cancel")
check("Dieses Event wurde abgesagt" in anna.get(f"/veranstaltung/{e1}").get_data(as_text=True), "cancel shown")
check("SUMMARY:Trainingslager" not in app.test_client().get("/kalender/" + "k" * 44 + ".ics").get_data(as_text=True), "cancelled not in feed")
post(adm, f"/veranstaltung/{e1}/bearbeiten", {"action": "delete"})
check(anna.get(f"/veranstaltung/{e1}").status_code == 404 and
      db.execute("SELECT COUNT(*) FROM event_rsvp WHERE event_id=?", (e1,)).fetchone()[0] == 0, "admin delete cascades")
# Abstimmung bearbeiten: Vorschlag ergänzen und entfernen
post(lisa, "/veranstaltungen/neu", {"title": "Ausflug", "kind": "ausflug", "mode": "abstimmung", "o0_date": d(40), "o1_date": d(41)})
e5 = last_id(); o5 = [r[0] for r in db.execute("SELECT id FROM event_options WHERE event_id=? ORDER BY date", (e5,))]
post(lisa, f"/veranstaltung/{e5}/bearbeiten", {"title": "Ausflug", "kind": "ausflug", "audience": "alle", "drop_option": o5[0], "n0_date": d(45)})
check(sorted(r[0] for r in db.execute("SELECT date FROM event_options WHERE event_id=?", (e5,))) == [d(41), d(45)], "options edited")
# CSRF
c = login("anna"); r = c.post(f"/veranstaltung/{e4}/antwort", data={"status": "ja"})
check(r.status_code in (400, 403), "csrf required")
# Benachrichtigungsart im Profil wählbar
check('name="notify_event"' in anna.get("/profil/benachrichtigungen").get_data(as_text=True), "notify kind in profile")
print("EVENTS OK", ok)
