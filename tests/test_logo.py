"""Vereinslogo: neutrales Standard-Logo im Code, eigenes nur in data/logo (Upload durch Admin)."""
import os, sys, tempfile, io, contextlib, sqlite3, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tmp = tempfile.mkdtemp(); os.environ["DB_PATH"] = tmp + "/t.db"; os.environ["ADMIN_PASSWORD"] = "adminpass1"; os.environ["ADMIN_2FA"] = "0"
sys.path.insert(0, os.path.join(ROOT, "app"))
with contextlib.redirect_stdout(io.StringIO()):
    import app as A
from PIL import Image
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
db = sqlite3.connect(tmp + "/t.db"); db.execute("UPDATE users SET must_change_pw=0")
db.execute("INSERT INTO users(name, username, password_hash, role, active, must_change_pw) VALUES('Anna','anna',?, 'shooter',1,0)",
           (A.generate_password_hash("passwort12"),)); db.commit()
std = open(os.path.join(ROOT, "app", "static", "img", "icon-512.png"), "rb").read()
anon = app.test_client()
check(anon.get("/logo/icon-512.png").data == std, "standard logo without login")
for bad in ("../app.py", "..%2fapp.py", "x.png", "icon-512.PNG"):
    check(anon.get("/logo/" + bad).status_code == 404, bad)
b = anon.get("/login").get_data(as_text=True)
check(re.search(r'src="/logo/icon-512\.png\?v=\w+"', b) and 'href="/logo/favicon-32.png?v=' in b, "login uses logo route")
check("/logo/icon-192.png" in anon.get("/manifest.webmanifest").get_data(as_text=True), "manifest uses logo route")
def upload(c, data, name="wappen.png", **form):
    return c.post("/verein/logo", data=dict({"csrf": "t", "logo": (io.BytesIO(data), name)}, **form),
                  content_type="multipart/form-data", follow_redirects=True)
buf = io.BytesIO(); Image.new("RGBA", (300, 200), (200, 0, 0, 255)).save(buf, "PNG")   # nicht quadratisch
sh = login("anna", "passwort12")
check(upload(sh, buf.getvalue()).status_code == 403 and not os.path.isdir(os.path.join(tmp, "logo")), "shooter cannot upload")
adm = login("admin", "adminpass1")
v_before = re.search(r'/logo/icon-192\.png\?v=(\w+)', adm.get("/verein").get_data(as_text=True)).group(1)
r = upload(adm, buf.getvalue())
check("Logo gespeichert" in r.get_data(as_text=True), "upload ok")
for n, size in A.LOGO_FILES.items():
    im = Image.open(io.BytesIO(anon.get("/logo/" + n).data))
    check(im.size == (size, size), f"{n} {im.size}")
check(Image.open(io.BytesIO(anon.get("/logo/apple-touch-icon.png").data)).mode == "RGB", "apple icon opaque")
check(Image.open(io.BytesIO(anon.get("/logo/icon-512.png").data)).getpixel((256, 10))[3] == 0, "padded transparent to square")
b = adm.get("/verein").get_data(as_text=True)
check(re.search(r'/logo/icon-192\.png\?v=(\w+)', b).group(1) != v_before and "Eigenes Logo" in b, "new version in urls")
r = upload(adm, b"<svg onload=alert(1)>", "x.svg")
check("konnte nicht gelesen" in r.get_data(as_text=True), "non-image rejected")
with adm.session_transaction() as s: s["csrf"] = "t"
adm.post("/verein/logo", data={"csrf": "t", "action": "standard"})
check(anon.get("/logo/icon-512.png").data == std, "back to standard")
# Das Repo enthält kein Vereinswappen mehr (nur das neutrale, kleine Logo)
check(len(std) < 60_000, "neutral logo small")
print("LOGO OK", ok)
