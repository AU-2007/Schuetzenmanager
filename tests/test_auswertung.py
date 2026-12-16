"""Saisonschnitt in der Aufstellung, Saisonauswertung (Seite + CSV), Einrichtungs-Checkliste."""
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
db = sqlite3.connect(tmp + "/t.db"); db.row_factory = sqlite3.Row
db.execute("UPDATE users SET must_change_pw=0")
H = A.generate_password_hash("passwort12")
U = {n: db.execute("INSERT INTO users(name, username, password_hash, role, active, must_change_pw) VALUES(?,?,?,?,1,0)",
                   (n.title() + " Muster", n, H, role)).lastrowid for n, role in (("anna", "shooter"), ("bert", "shooter"), ("lisa", "leader"))}
lg = db.execute("INSERT INTO teams(name, discipline, leader_id) VALUES('LG 1','Luftgewehr',?)", (U["lisa"],)).lastrowid
lp = db.execute("INSERT INTO teams(name, discipline, leader_id) VALUES('LP 1','Luftpistole',?)", (U["lisa"],)).lastrowid
for n in ("anna", "bert"): db.execute("INSERT INTO team_members(team_id, user_id) VALUES(?,?)", (lg, U[n]))
today = date.today()
season = A.season_of(None, today.isoformat())
d = lambda k: (today + timedelta(days=k)).isoformat()
def match(t, day, opp, score=None, rings=()):
    mid = db.execute("INSERT INTO matches(team_id, date, time, opponent, home, opponent_score) VALUES(?,?,'19:00',?,1,?)",
                     (t, day, opp, score)).lastrowid
    for u, r in rings: db.execute("INSERT INTO lineup(match_id, user_id, rings) VALUES(?,?,?)", (mid, U[u], r))
    return mid
# zwei Wettkämpfe in dieser Saison (innerhalb der Saison: heute und kurz davor/nach, gleiche Saison erzwingen)
same = [k for k in range(-40, 40) if A.season_of(None, d(k)) == season]
m1 = match(lg, d(same[0]), "SV A", 700, [("anna", 380), ("bert", 370)])
m2 = match(lg, d(same[1]), "SV B", 800, [("anna", 390)])
match(lp, d(same[2]), "SV C", None, [("anna", 300)])             # andere Disziplin
match(lg, (today - timedelta(days=400)).isoformat(), "SV Alt", None, [("anna", 200)])  # Vorsaison
nxt = match(lg, d(same[-1]), "SV Neu", None, [("anna", None)])
db.commit()
def login(u, p):
    c = app.test_client(); c.get("/login")
    with c.session_transaction() as s: s["csrf"] = "t"
    c.post("/login", data={"username": u, "password": p, "csrf": "t"})
    return c
adm = login("admin", "adminpass1"); anna = login("anna", "passwort12"); lisa = login("lisa", "passwort12")

# Saisonschnitt in der Aufstellung: nur LG, nur diese Saison
b = lisa.get(f"/wettkampf/{nxt}").get_data(as_text=True)
check("⌀ 385" in b and "⌀ 370" in b, "lineup averages")
check("⌀ 300" not in b and "⌀ 323" not in b, "other discipline / season excluded")
check("⌀" not in anna.get(f"/wettkampf/{nxt}").get_data(as_text=True), "shooters don't see the form")

# Auswertung
check(anna.get("/auswertung").status_code == 403, "shooter forbidden")
b = lisa.get("/auswertung").get_data(as_text=True)
check("Saisonauswertung " + season in b and "LG 1" in b and "LP 1" in b, "report page")
check("1 / 0 / 1" in b, "LG record: win 750>700, loss 390<800")
check(b.index("Anna Muster") < b.index("Bert Muster") and ">385<" in b, "ranking by average")
r = lisa.get("/auswertung?format=csv")
csv = r.data.decode("cp1252")
check(r.mimetype == "text/csv" and "attachment" in r.headers["Content-Disposition"], "csv download")
check("LG 1;Luftgewehr;3;2;1;0;1;570;750" in csv, csv)
check("Luftgewehr;Anna Muster;3;2;385;390" in csv and "Luftpistole;Anna Muster;1;1;300;300" in csv, csv)
check("SV Alt" not in b and ";200" not in csv, "previous season excluded")
old = A.season_of(None, (today - timedelta(days=400)).isoformat())
check(";200;200" in lisa.get(f"/auswertung?saison={old}&format=csv").data.decode("cp1252"), "older season selectable")

# Übersicht: nächster Wettkampf, offene Antworten, Stand für Mannschaftsführer
db.execute("UPDATE matches SET date=? WHERE id=?", (d(10), nxt)); db.commit()   # innerhalb der 3 Wochen der Übersicht
b = anna.get("/").get_data(as_text=True)
check("Nächster Wettkampf" in b and "Du bist aufgestellt" in b and "Antwort fehlt" in b, "next match card")
check("<b>1</b> Termin wartet auf deine Antwort" in b and 'class="ag-item match' in b, "open item with buttons")
with anna.session_transaction() as s_: s_["csrf"] = "t"
anna.post(f"/wettkampf/{nxt}/verfuegbarkeit", data={"status": "ja", "csrf": "t"})
b = anna.get("/").get_data(as_text=True)
check("Alles beantwortet" in b and "Du hast zugesagt" in b and 'class="ag-item match' not in b, "answered: no buttons")
b = lisa.get("/").get_data(as_text=True)
check("1 aufgestellt" in b and "1 zugesagt" in b, "leader sees status of next match")

# Ergebnis: Heimmannschaft zuerst
away = match(lg, d(same[0]), "SV Gast", 760, [("anna", 380), ("bert", 370)])
db.execute("UPDATE matches SET home=0 WHERE id=?", (away,)); db.commit()
b = lisa.get(f"/mannschaft/{lg}").get_data(as_text=True)
check("750 : 700" in b and "760 : 750" in b, "team list: home team first")
b = lisa.get(f"/wettkampf/{away}").get_data(as_text=True)
check(b.index(">760<") < b.index(">750<") and "Gesamt: 760 : 750" in b, "away match: opponent first")
check(A.spielstand(1, 750, None) == "750 : –" and A.spielstand(0, 750.5, 700) == "700 : 750,5", "helper")

# Checkliste
b = adm.get("/").get_data(as_text=True)
check('id="einrichtung"' in b and "E-Mail-Versand einrichten" in b and "Erledigt" in b, "checklist shown")
check('aria-label="Ausblenden: E-Mail-Versand einrichten' in b, "dismiss button")
def hidden_():
    with A.app.app_context():
        return A.setting("setup_hidden")
def apost(data):
    with adm.session_transaction() as s_: s_["csrf"] = "t"
    return adm.post("/admin/einrichtung", data=dict(data, csrf="t"))
check(apost({"key": "mail"}).headers["Location"].endswith("/#einrichtung"), "dismiss redirects back")
b = adm.get("/").get_data(as_text=True)
check("E-Mail-Versand einrichten" not in b and "wieder zeigen (1)" in b, "item hidden, restore link")
check(apost({"key": "x\"><script>"}).status_code == 302 and "<script>" not in hidden_(), "junk key ignored")
for k in ("name", "logo", "2fa", "users", "teams", "backup"):
    apost({"key": k})
b = adm.get("/").get_data(as_text=True)
check('id="einrichtung"' not in b and "wieder zeigen (7)" in b, "all hidden: list gone")
with anna.session_transaction() as s_: s_["csrf"] = "t"
check(anna.post("/admin/einrichtung", data={"key": "mail", "csrf": "t"}).status_code in (302, 403) and hidden_().count(",") == 6, "non-admin cannot change")
apost({"action": "show"})
check('id="einrichtung"' in adm.get("/").get_data(as_text=True) and not hidden_(), "restore all")
print("AUSWERTUNG OK", ok)
