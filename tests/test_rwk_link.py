"""RWK-Link je Saison: Klassen-Link gilt eine Saison, „Neue Saison“ übernimmt die Kreis-Übersicht und erinnert."""
import os, sys, tempfile, io, contextlib, sqlite3
from datetime import date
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
db = sqlite3.connect(tmp + "/t.db"); db.execute("UPDATE users SET must_change_pw=0"); db.commit()
cur = A.season_of(None, date.today().isoformat()); nxt = A.next_season(cur)
CLS = "https://www.rwk-onlinemelder.de/online/listen/hsv123?sel_group_id=7&sel_discipline_id=5&sel_class_id=21&showCombined=0"
check(A.rwk_base(CLS) == "https://www.rwk-onlinemelder.de/online/listen/hsv123", "base from class link")
check(A.rwk_base("https://evil.de/online/listen/hsv123") == "" and A.rwk_base("javascript:alert(1)") == "", "only rwk host")
st = lambda **t: A.rwk_link_state(dict({"rwk_url": "", "season": "", "rwk_season": ""}, **t))
check(st() == "none" and st(rwk_url="https://example.org/x") == "other", "none/other")
check(st(rwk_url=CLS, rwk_season=cur) == "ok" and st(rwk_url=CLS, rwk_season="2019/20") == "old", "ok/old")
check(st(rwk_url=A.rwk_base(CLS), rwk_season=cur) == "base", "base")
check(st(rwk_url=CLS, rwk_season=cur, season=nxt) == "old", "team planned for next season needs new link")
c = app.test_client(); c.get("/login")
with c.session_transaction() as s: s["csrf"] = "t"
c.post("/login", data={"username": "admin", "password": "adminpass1", "csrf": "t"})
def post(url, data):
    with c.session_transaction() as s_: s_["csrf"] = "t"
    return c.post(url, data=dict(data, csrf="t"), follow_redirects=True)
post("/mannschaft/neu", {"name": "LG 1", "season": cur, "rwk_url": CLS, "rwk_name": "SV Roland 1"})
tid = db.execute("SELECT id FROM teams WHERE name='LG 1'").fetchone()[0]
check(db.execute("SELECT rwk_season FROM teams WHERE id=?", (tid,)).fetchone()[0] == cur, "season remembered on create")
b = c.get(f"/mannschaft/{tid}").get_data(as_text=True)
check("Tabelle ↗" in b and "verlinken" not in b, "current link: plain button")
r = post("/mannschaften/neue-saison", {"season": nxt, "team": str(tid), "archive": "1"})
new = db.execute("SELECT id, rwk_url, rwk_season, rwk_name FROM teams WHERE season=?", (nxt,)).fetchone()
check(new[1] == A.rwk_base(CLS) and new[2] == "" and new[3] == "SV Roland 1", f"rollover keeps overview only {new}")
b = c.get(f"/mannschaft/{new[0]}").get_data(as_text=True)
check(f"RWK-Tabelle {nxt} verlinken" in b and 'href="https://www.rwk-onlinemelder.de/online/listen/hsv123"' in b, "reminder + overview link")
b = c.get(f"/mannschaft/{new[0]}/bearbeiten").get_data(as_text=True)
check("noch nicht auf eure Klasse in der Saison " + nxt in b, "edit page explains")
post(f"/mannschaft/{new[0]}/bearbeiten", {"name": "LG 1", "season": nxt, "rwk_url": CLS.replace("21", "34"), "rwk_name": "SV Roland 1"})
check(db.execute("SELECT rwk_season FROM teams WHERE id=?", (new[0],)).fetchone()[0] == nxt, "new link stamped with team season")
check("verlinken" not in c.get(f"/mannschaft/{new[0]}").get_data(as_text=True), "reminder gone")
print("RWK-LINK OK", ok)
