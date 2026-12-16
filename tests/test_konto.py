"""Mein Konto: Unterseiten mit Seitenleiste, alte Anker, Burger-Menü mit Kacheln."""
import os, sys, tempfile, io, contextlib, sqlite3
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
db = sqlite3.connect(tmp + "/t.db"); db.execute("UPDATE users SET must_change_pw=0")
db.execute("INSERT INTO users(name, first_name, username, password_hash, role, active, must_change_pw) VALUES('Muster Anna','Anna','anna',?,'shooter',1,0)",
           (A.generate_password_hash("passwort12"),)); db.commit()
c = app.test_client(); c.get("/login")
with c.session_transaction() as s: s["csrf"] = "t"
c.post("/login", data={"username": "anna", "password": "passwort12", "csrf": "t"})
t = lambda u: c.get(u).get_data(as_text=True)
pages = {"/profil": "Meine Statistik", "/profil/aussehen": "Darstellung", "/profil/abwesenheit": "Abwesenheit eintragen",
         "/profil/benachrichtigungen": "push-box", "/profil/kalender": "Kalender verbinden", "/profil/passwort": "Aktuelles Passwort",
         "/statistik": "Meine Statistik", "/profil/sicherheit": "Sicherheit &amp; Anmeldung"}
for url, marker in pages.items():
    b = t(url)
    check("acc-layout" in b and marker in b, "page " + url)
    check(b.count('class="set-item on"') == 1, "exactly one active item on " + url)
check("Aktuelles Passwort" not in t("/profil") and "push-box" not in t("/profil/kalender"), "sections split")
check(c.get("/profil/gibtsnicht").status_code == 404, "unknown page")
b = t("/profil")
check("location.replace" in b and "'#kalender': 'kalender'" in b, "old anchors redirected")
with c.session_transaction() as s: s["csrf"] = "t"
r = c.post("/profil/aussehen", data={"csrf": "t", "action": "look", "theme": "dark", "accent": "blau"})
check(r.headers["Location"].endswith("/profil/aussehen"), "save returns to subpage")
with c.session_transaction() as s: s["csrf"] = "t"
r = c.post("/profil/kalender", data={"csrf": "t", "action": "cal_on"})
check(r.headers["Location"].endswith("/profil/kalender"), "calendar returns to subpage")
b = t("/termine")
check('class="tabbar"' in b and b.count('class="tab ') == 4 and 'class="tab" id="tab-menu"' in b, "bottom tab bar with menu button")
check('class="tab on" aria-current=page' in b and "menu-tile" not in b, "current area highlighted, tiles gone")
check(">Mein Konto<" in b and "Profil &amp; Einstellungen" in b and "/profil/abwesenheit" in b, "account group in menu")
check("App-Einstellungen" not in b and ">Hilfe<" in b, "shooter: no settings, Hilfe group")
print("KONTO OK", ok)
