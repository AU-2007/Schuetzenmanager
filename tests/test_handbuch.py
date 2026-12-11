"""Handbuch: Bücher, Kapitel, Seiten, Sichtbarkeit je Rolle, Suche, Versionen, Dateien, sicheres Markdown."""
import os, sys, tempfile, io, contextlib, sqlite3, re, json
tmp = tempfile.mkdtemp(); os.environ["DB_PATH"] = tmp + "/t.db"; os.environ["ADMIN_PASSWORD"] = "adminpass1"; os.environ["ADMIN_2FA"] = "0"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
with contextlib.redirect_stdout(io.StringIO()):
    import app as A
import handbuch_md as MD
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
db = sqlite3.connect(tmp + "/t.db")
for role in ("leader", "trainer", "shooter"):
    db.execute("INSERT INTO users(name, username, password_hash, role, active, must_change_pw) VALUES(?,?,?,?,1,0)", (role.title(), role, A.generate_password_hash("passwort12"), role))
db.execute("UPDATE users SET must_change_pw=0"); db.commit()
adm, lead, tr, sh = login("admin", "adminpass1"), login("leader", "passwort12"), login("trainer", "passwort12"), login("shooter", "passwort12")
def post(c, url, **data):
    return c.post(url, data=dict(data, csrf="t"), content_type="multipart/form-data" if any(isinstance(v, tuple) for v in data.values()) else None)
def txt(r): return r.get_data(as_text=True)

# --- Markdown ist sicher
h, toc = MD.render('<script>alert(1)</script> **fett** [x](javascript:alert(1)) [y](//evil.de) ![b](https://evil.de/a.png) <img src=x onerror=alert(1)>\n# Kopf\n## Unter')
check("<script" not in h and "&lt;script&gt;" in h and "<strong>fett</strong>" in h, "html escaped, bold works")
check('href="javascript' not in h and "evil.de" not in h.split("<img")[0].split("href")[-1] and "<img src=\"https" not in h, "unsafe links/images dropped")
check("onerror" not in h.replace("onerror=alert(1)&gt;", "") or "&lt;img" in h, "raw img escaped")
check(toc == [(2, "Kopf", "kopf"), (3, "Unter", "unter")], "toc")
h, _ = MD.render("| A | B |\n|---|---|\n| 1 | 2 |\n\n- [x] fertig\n- offen\n  - eingerückt\n\n> Hinweis")
check("<table>" in h and "<blockquote>" in h and "checked" in h and h.count("<ul>") == 2, "table, tasks, nested, quote")
h, _ = MD.render("[Link](/anleitungen/seite/1) ![Bild](/anleitungen/datei/3) https://meyton.eu.")
check('href="/anleitungen/seite/1"' in h and 'src="/anleitungen/datei/3"' in h and 'href="https://meyton.eu"' in h, "internal links, own images, autolink")

# --- Startseite: alle angemeldeten, ohne Anmeldung nicht
check(app.test_client().get("/anleitungen").status_code == 302, "login needed")
check("App-Anleitung" in txt(sh.get("/anleitungen")), "builtin app guide listed")
check(sh.get("/anleitungen/buch/neu").status_code == 403 and lead.get("/anleitungen/buch/neu").status_code == 403, "only admin creates")
check(adm.get("/anleitungen/buch/neu").status_code == 200, "admin form")

# --- Neue Installation: keine Vereins-Anleitungen mitgeliefert (nur die eingebaute App-Anleitung)
check(db.execute("SELECT COUNT(*) FROM doc_books").fetchone()[0] == 0 and db.execute("SELECT COUNT(*) FROM doc_pages").fetchone()[0] == 0, "nothing shipped")
import glob
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
check(not [f for f in glob.glob(ROOT + "/**/*", recursive=True) if f.endswith((".db", ".sqlite")) and "/data/" not in f], "no database files in repo")
check("*.db" in open(ROOT + "/.dockerignore").read() and "data/" in open(ROOT + "/.dockerignore").read(), "data never in image")

# --- Bücher anlegen
def new_book(title, vis):
    r = post(adm, "/anleitungen/buch/neu", title=title, description="Beschreibung " + title, visible=vis, sort="0")
    return int(re.search(r"/anleitungen/buch/(\d+)", r.headers["Location"]).group(1))
b_all, b_lead, b_adm = new_book("App & Verein", "alle"), new_book("Meyton", "leitung"), new_book("Netzwerk & IT", "admin")
check(post(adm, "/anleitungen/buch/neu", title="X", visible="geheim").status_code == 200, "invalid visibility rejected")
check(db.execute("SELECT COUNT(*) FROM doc_books").fetchone()[0] == 3, "3 books")

# --- Kapitel und Seiten
post(adm, f"/anleitungen/buch/{b_adm}/kapitel", title="Störungen", sort="1")
cid = db.execute("SELECT id FROM doc_chapters WHERE book_id=?", (b_adm,)).fetchone()[0]
r = post(adm, f"/anleitungen/buch/{b_adm}/seite/neu", title="Internet geht nicht", place=f"c:{cid}", tags="LTE, UMR, lte",
         body="# Prüfen\n1. UMR Ultra neu starten\n2. Gateway prüfen\n\nVLAN 40 ist das Kameranetz.", sort="0")
p_net = int(re.search(r"/anleitungen/seite/(\d+)", r.headers["Location"]).group(1))
check(db.execute("SELECT tags, chapter_id FROM doc_pages WHERE id=?", (p_net,)).fetchone() == ("LTE, UMR", cid), "tags deduped, chapter set")
r = post(adm, f"/anleitungen/buch/{b_lead}/seite/neu", title="Meyton Bildserver", place=f"b:{b_lead}", body="Bildserver hängt im VLAN 10.")
p_mey = int(re.search(r"/anleitungen/seite/(\d+)", r.headers["Location"]).group(1))
md = "# Zu- und Absagen\nSo sagst du **zu**.\n<script>x</script>"
r = post(adm, f"/anleitungen/buch/{b_all}/seite/neu", title="", place=f"b:{b_all}", body="", mdfile=(io.BytesIO(md.encode()), "export.md"))
p_all = int(re.search(r"/anleitungen/seite/(\d+)", r.headers["Location"]).group(1))
row = db.execute("SELECT title, body FROM doc_pages WHERE id=?", (p_all,)).fetchone()
check(row[0] == "Zu- und Absagen" and row[1].startswith("So sagst du"), "md upload: title from # line")
check(post(adm, f"/anleitungen/buch/{b_all}/seite/neu", title="x", place=f"b:{b_all}", mdfile=(io.BytesIO(b"x"), "virus.exe")).status_code == 302, "bad md ext ignored, page still saved")
check(post(adm, f"/anleitungen/buch/{b_all}/seite/neu", title="", place=f"b:{b_all}", body="x").status_code == 200, "title required")
check(post(adm, f"/anleitungen/buch/{b_all}/seite/neu", title="y", place="c:99999", body="x").status_code == 200, "invalid place")
pg = txt(adm.get(f"/anleitungen/seite/{p_all}"))
check("<strong>zu</strong>" in pg and "<script>x</script>" not in pg and "&lt;script&gt;x" in pg, "page rendered safely")

# --- Sichtbarkeit je Rolle
for c, who, see in ((sh, "Schütze", {b_all}), (lead, "MF", {b_all, b_lead}), (tr, "Trainer", {b_all, b_lead}), (adm, "Admin", {b_all, b_lead, b_adm})):
    home = txt(c.get("/anleitungen"))
    for b, title in ((b_all, "App &amp; Verein"), (b_lead, "Meyton"), (b_adm, "Netzwerk &amp; IT")):
        check((f'href="/anleitungen/buch/{b}"' in home) == (b in see), f"{who} home {title}")
        check(c.get(f"/anleitungen/buch/{b}").status_code == (200 if b in see else 404), f"{who} book {b}")
    for p, b in ((p_all, b_all), (p_mey, b_lead), (p_net, b_adm)):
        check(c.get(f"/anleitungen/seite/{p}").status_code == (200 if b in see else 404), f"{who} page {p}")
check(sh.get(f"/anleitungen/seite/{p_all}/bearbeiten").status_code == 403, "shooter cannot edit")
check(post(sh, f"/anleitungen/seite/{p_all}/bearbeiten", title="hack", place=f"b:{b_all}", body="x").status_code == 403, "shooter cannot post")
check(post(lead, f"/anleitungen/seite/{p_mey}/loeschen").status_code == 403, "leader cannot delete")
check(post(lead, "/anleitungen/vorschau", body="x").status_code == 403, "preview admin only")
check("Bearbeiten" not in txt(sh.get(f"/anleitungen/seite/{p_all}")), "no edit button for shooter")

# --- Suche respektiert Sichtbarkeit
check("Internet geht nicht" in txt(adm.get("/anleitungen/suche?q=vlan")) and "Meyton Bildserver" in txt(adm.get("/anleitungen/suche?q=vlan")), "admin finds all")
s_lead = txt(lead.get("/anleitungen/suche?q=VLAN"))
check("Meyton Bildserver" in s_lead and "Internet geht nicht" not in s_lead, "leader no admin pages")
s_sh = txt(sh.get("/anleitungen/suche?q=vlan"))
check("Keine Treffer" in s_sh, "shooter finds nothing hidden")
check("<mark>UMR</mark>" in txt(adm.get("/anleitungen/suche?q=umr+ultra")), "highlight")
check("Keine Treffer" in txt(adm.get("/anleitungen/suche?q=umr+meyton")), "all terms needed")
check("<mark>&lt;b" not in txt(adm.get("/anleitungen/suche?q=%3Cb%3E")) and adm.get("/anleitungen/suche?q=%3Cb%3E").status_code == 200, "search escaped")
check("Internet geht nicht" in txt(adm.get("/anleitungen/suche?q=lte")), "tag search")

# --- Versionen, gleichzeitiges Bearbeiten, Wiederherstellen
upd = db.execute("SELECT rev FROM doc_pages WHERE id=?", (p_net,)).fetchone()[0]
post(adm, f"/anleitungen/seite/{p_net}/bearbeiten", title="Internet weg", place=f"c:{cid}", body="neu", tags="LTE", rev=upd)
check(db.execute("SELECT title FROM doc_pages WHERE id=?", (p_net,)).fetchone()[0] == "Internet weg", "saved")
rev = db.execute("SELECT id, title FROM doc_revisions WHERE page_id=?", (p_net,)).fetchone()
check(rev[1] == "Internet geht nicht", "old version kept")
r = post(adm, f"/anleitungen/seite/{p_net}/bearbeiten", title="Konflikt", place=f"c:{cid}", body="alt", rev=upd)
check(r.status_code == 200 and "inzwischen geändert" in txt(r) and db.execute("SELECT title FROM doc_pages WHERE id=?", (p_net,)).fetchone()[0] == "Internet weg", "conflict detected")
check(adm.get(f"/anleitungen/seite/{p_net}/versionen").status_code == 200 and adm.get(f"/anleitungen/version/{rev[0]}").status_code == 200, "revisions view")
check(lead.get(f"/anleitungen/version/{rev[0]}").status_code in (403, 404), "revisions not for others")
post(adm, f"/anleitungen/version/{rev[0]}/wiederherstellen")
check(db.execute("SELECT title FROM doc_pages WHERE id=?", (p_net,)).fetchone()[0] == "Internet geht nicht", "restored")
check(db.execute("SELECT COUNT(*) FROM doc_revisions WHERE page_id=?", (p_net,)).fetchone()[0] == 2, "restore keeps current as revision")

# --- Seite verschieben
upd = db.execute("SELECT rev FROM doc_pages WHERE id=?", (p_mey,)).fetchone()[0]
post(adm, f"/anleitungen/seite/{p_mey}/bearbeiten", title="Meyton Bildserver", place=f"b:{b_adm}", body="x", rev=upd)
check(db.execute("SELECT book_id FROM doc_pages WHERE id=?", (p_mey,)).fetchone()[0] == b_adm, "moved to other book")
check(lead.get(f"/anleitungen/seite/{p_mey}").status_code == 404, "moved page now hidden for leader")

# --- Dateien
from PIL import Image
buf = io.BytesIO(); Image.new("RGB", (3000, 1000), "red").save(buf, "JPEG"); buf.seek(0)
post(adm, f"/anleitungen/seite/{p_net}/datei", datei=(buf, "schrank foto.jpg"))
f = db.execute("SELECT id, mime, name, length(data) FROM doc_files WHERE page_id=?", (p_net,)).fetchone()
check(f and f[1] == "image/jpeg" and f[2] == "schrank foto.jpg", "image stored")
img = Image.open(io.BytesIO(adm.get(f"/anleitungen/datei/{f[0]}").data)); check(max(img.size) == 2400, "image downscaled")
check(lead.get(f"/anleitungen/datei/{f[0]}").status_code == 404 and app.test_client().get(f"/anleitungen/datei/{f[0]}").status_code == 302, "file access follows page visibility")
post(adm, f"/anleitungen/seite/{p_net}/datei", datei=(io.BytesIO(b"%PDF-1.4\n%test"), "Handbuch.pdf"))
pdf = db.execute("SELECT id FROM doc_files WHERE mime='application/pdf'").fetchone()[0]
r = adm.get(f"/anleitungen/datei/{pdf}/Handbuch.pdf")
check(r.status_code == 200 and r.mimetype == "application/pdf" and r.headers["X-Content-Type-Options"] == "nosniff", "pdf served")
n = db.execute("SELECT COUNT(*) FROM doc_files").fetchone()[0]
for data, name in ((b"<html><script>alert(1)</script>", "x.pdf"), (b"<svg onload=alert(1)>", "x.svg"), (b"%!PS-Adobe-3.0 EPSF", "x.jpg"), (b"MZ", "x.exe")):
    post(adm, f"/anleitungen/seite/{p_net}/datei", datei=(io.BytesIO(data), name))
check(db.execute("SELECT COUNT(*) FROM doc_files").fetchone()[0] == n, "bad files rejected")
post(adm, f"/anleitungen/datei/{pdf}/loeschen")
check(db.execute("SELECT COUNT(*) FROM doc_files").fetchone()[0] == n - 1, "file deleted")
check('src="/anleitungen/datei/' in adm.post("/anleitungen/vorschau", data={"csrf": "t", "body": f"![a](/anleitungen/datei/{f[0]})"}).get_json()["html"], "preview")

# --- Kapitel löschen behält Seiten, Buch löschen nur mit Bestätigung
post(adm, f"/anleitungen/kapitel/{cid}/loeschen")
check(db.execute("SELECT chapter_id FROM doc_pages WHERE id=?", (p_net,)).fetchone()[0] is None, "pages survive chapter delete")
post(adm, f"/anleitungen/buch/{b_adm}/loeschen")
check(db.execute("SELECT COUNT(*) FROM doc_books WHERE id=?", (b_adm,)).fetchone()[0] == 1, "book delete needs confirm")
post(adm, f"/anleitungen/buch/{b_adm}/loeschen", confirm="LÖSCHEN")
check(db.execute("SELECT COUNT(*) FROM doc_pages WHERE book_id=?", (b_adm,)).fetchone()[0] == 0
      and db.execute("SELECT COUNT(*) FROM doc_files").fetchone()[0] == 0, "book delete cascades")
check(adm.get("/anleitungen/app").status_code == 200 and "doc-crumbs" in txt(adm.get("/anleitungen/app")), "app guide in library layout")

# --- höchstens 3 Versionen, keine Version bei unverändertem Speichern
def save(pid, body, title="Versionstest"):
    rev = db.execute("SELECT rev FROM doc_pages WHERE id=?", (pid,)).fetchone()[0]
    return post(adm, f"/anleitungen/seite/{pid}/bearbeiten", title=title, place=f"b:{b_all}", body=body, rev=str(rev))
r = post(adm, f"/anleitungen/buch/{b_all}/seite/neu", title="Versionstest", place=f"b:{b_all}", body="v0")
pv = int(re.search(r"/anleitungen/seite/(\d+)", r.headers["Location"]).group(1))
for i in range(1, 6):
    save(pv, f"v{i}")
revs = [x[0] for x in db.execute("SELECT body FROM doc_revisions WHERE page_id=? ORDER BY id", (pv,))]
check(revs == ["v2", "v3", "v4"], f"only 3 newest revisions kept: {revs}")
save(pv, "v5\n")            # gleicher Inhalt (nur Zeilenende) -> keine neue Version
check(db.execute("SELECT COUNT(*) FROM doc_revisions WHERE page_id=?", (pv,)).fetchone()[0] == 3 and
      db.execute("SELECT body FROM doc_revisions WHERE page_id=? ORDER BY id DESC", (pv,)).fetchone()[0] == "v4", "no revision for unchanged save")
oldest = db.execute("SELECT id FROM doc_revisions WHERE page_id=? ORDER BY id LIMIT 1", (pv,)).fetchone()[0]
post(adm, f"/anleitungen/version/{oldest}/wiederherstellen")
check(db.execute("SELECT body FROM doc_pages WHERE id=?", (pv,)).fetchone()[0] == "v2", "restore oldest (even though it gets pushed out)")
check(db.execute("SELECT COUNT(*) FROM doc_revisions WHERE page_id=?", (pv,)).fetchone()[0] == 3, "still max 3 after restore")
v = txt(adm.get(f"/anleitungen/seite/{pv}/versionen"))
check("3 zurück" in v and "Wiederherstellen" in v and "aktuell" in v, "revision list")
# --- Hochladen aus dem Editor (JSON)
buf = io.BytesIO(); Image.new("RGB", (10, 10), "blue").save(buf, "PNG"); buf.seek(0)
r = adm.post(f"/anleitungen/seite/{pv}/datei", data={"csrf": "t", "datei": (buf, "screen.png")}, content_type="multipart/form-data",
             headers={"X-Requested-With": "fetch"})
j = r.get_json()
check(r.status_code == 200 and j["image"] and re.fullmatch(r"/anleitungen/datei/\d+", j["url"]), "json upload image")
r = adm.post(f"/anleitungen/seite/{pv}/datei", data={"csrf": "t", "datei": (io.BytesIO(b"nope"), "x.pdf")}, content_type="multipart/form-data",
             headers={"X-Requested-With": "fetch"})
check(r.status_code == 400 and "PDF" in r.get_json()["error"], "json upload error")
e = txt(adm.get(f"/anleitungen/seite/{pv}/bearbeiten"))
check('contenteditable="true"' in e and "handbuch-editor.js" in e and 'name="body"' in e, "word-like editor")
check(MD.render("a \\*b\\* \\# c 1\\. d")[0] == "<p>a *b* # c 1. d</p>", "backslash escapes")

# --- Freigaben je Person: lesen / bearbeiten
sid = db.execute("SELECT id FROM users WHERE username='shooter'").fetchone()[0]
lid = db.execute("SELECT id FROM users WHERE username='leader'").fetchone()[0]
b_sec = new_book("Kameras", "admin")
r = post(adm, f"/anleitungen/buch/{b_sec}/seite/neu", title="NVR Zugang", place=f"b:{b_sec}", body="Geheim VLAN 40")
p_sec = int(re.search(r"/anleitungen/seite/(\d+)", r.headers["Location"]).group(1))
check(sh.get(f"/anleitungen/seite/{p_sec}").status_code == 404, "not shared yet")
post(adm, f"/anleitungen/buch/{b_sec}/bearbeiten", title="Kameras", visible="admin", sort="0", **{f"acc_{sid}": "lesen", f"acc_{lid}": "bearbeiten", "acc_999": "bearbeiten", f"acc_1": "bearbeiten"})
check(sorted(db.execute("SELECT user_id, level FROM doc_access WHERE book_id=?", (b_sec,)).fetchall()) == sorted([(sid, "lesen"), (lid, "bearbeiten")]), "grants saved (no admin, no unknown)")
check(sh.get(f"/anleitungen/seite/{p_sec}").status_code == 200 and "Bearbeiten" not in txt(sh.get(f"/anleitungen/seite/{p_sec}")), "reader can read, no edit button")
check("NVR Zugang" in txt(sh.get("/anleitungen/suche?q=geheim")), "reader finds granted page")
check(sh.get(f"/anleitungen/seite/{p_sec}/bearbeiten").status_code == 403, "reader cannot edit")
check(tr.get(f"/anleitungen/seite/{p_sec}").status_code == 404, "trainer without grant cannot read")
check("Bearbeiten" in txt(lead.get(f"/anleitungen/seite/{p_sec}")), "editor sees edit button")
rv = db.execute("SELECT rev FROM doc_pages WHERE id=?", (p_sec,)).fetchone()[0]
r = post(lead, f"/anleitungen/seite/{p_sec}/bearbeiten", title="NVR Zugang", place=f"b:{b_sec}", body="vom MF geändert", rev=str(rv))
check(r.status_code == 302 and db.execute("SELECT body FROM doc_pages WHERE id=?", (p_sec,)).fetchone()[0] == "vom MF geändert", "editor can edit")
r = post(lead, f"/anleitungen/buch/{b_sec}/seite/neu", title="Neue MF-Seite", place=f"b:{b_sec}", body="x")
check(r.status_code == 302, "editor can create")
r = post(lead, f"/anleitungen/buch/{b_sec}/seite/neu", title="Schmuggel", place=f"b:{b_all}", body="x")
check(r.status_code == 200 and not db.execute("SELECT 1 FROM doc_pages WHERE title='Schmuggel'").fetchone(), "editor cannot move into other book")
check(post(lead, f"/anleitungen/buch/{b_sec}/kapitel", title="MF-Kapitel").status_code == 302, "editor can add chapter")
check(lead.get(f"/anleitungen/buch/{b_sec}/bearbeiten").status_code == 403 and post(lead, f"/anleitungen/buch/{b_sec}/loeschen", confirm="LÖSCHEN").status_code == 403, "editor cannot manage book")
check(post(lead, f"/anleitungen/seite/{p_all}/bearbeiten", title="x", place=f"b:{b_all}", body="x").status_code == 403, "editor only for granted book")
check(post(lead, "/anleitungen/vorschau", body="**x**").status_code == 200 and post(sh, "/anleitungen/vorschau", body="x").status_code == 403, "preview for editors")
post(adm, f"/anleitungen/buch/{b_sec}/bearbeiten", title="Kameras", visible="admin", sort="0")
check(sh.get(f"/anleitungen/seite/{p_sec}").status_code == 404 and lead.get(f"/anleitungen/seite/{p_sec}/bearbeiten").status_code == 404, "grants revoked")

# --- Anhänge: nur Bilder, PDF, ZIP; ZIP wird geprüft, nie entpackt, nur als Download
import zipfile
def mkzip(entries, symlink=None):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for n, d in entries: z.writestr(n, d)
        if symlink:
            zi = zipfile.ZipInfo(symlink); zi.external_attr = (0o120777 << 16); z.writestr(zi, "/etc/passwd")
    return b.getvalue()
def up(data, name):
    return adm.post(f"/anleitungen/seite/{pv}/datei", data={"csrf": "t", "datei": (io.BytesIO(data), name)},
                    content_type="multipart/form-data", headers={"X-Requested-With": "fetch"})
r = up(mkzip([("unifi/config.json", '{"vlan": 40}'), ("unifi/readme.txt", "x"), ("leer/", "")]), "UniFi Backup.zip")
j = r.get_json(); check(r.status_code == 200 and j["kind"] == "zip", "zip accepted")
info = json.loads(db.execute("SELECT info FROM doc_files WHERE id=?", (j["id"],)).fetchone()[0])
check(info["count"] == 2 and ["unifi/config.json", 12] in info["files"], "zip listing stored")
d = adm.get(f"/anleitungen/datei/{j['id']}/x.zip")
check(d.headers["Content-Disposition"].startswith("attachment") and "sandbox" in d.headers["Content-Security-Policy"]
      and d.mimetype == "application/zip" and d.data.startswith(b"PK"), "zip only as sandboxed download")
check("unifi/config.json" in txt(adm.get(f"/anleitungen/seite/{pv}")) and "ZIP-Archiv" in txt(adm.get(f"/anleitungen/seite/{pv}")), "zip listed on page")
for data, name, why in ((mkzip([("../../etc/cron.d/x", "x")]), "a.zip", "traversal"), (mkzip([("/etc/x", "x")]), "b.zip", "absolute"),
                        (mkzip([("ok.txt", "x")], symlink="link"), "c.zip", "symlink"), (b"PK\x03\x04kaputt", "d.zip", "broken"),
                        (mkzip([("bomb.bin", b"\0" * (30 * 1024 * 1024))]), "e.zip", "bomb"),
                        (b"server=1", "router.conf", "plain config"), (b"#!/bin/sh\nrm -rf /", "x.sh", "script"),
                        (b"<?php echo 1;", "x.php", "php"), (mkzip([("a", "b")]), "x.zip.exe", "double ext"), (b"", "leer.pdf", "empty")):
    r = up(data, name)
    check(r.status_code == 400 and r.get_json().get("error"), f"rejected: {why}")
check(sh.post(f"/anleitungen/seite/{pv}/datei", data={"csrf": "t", "datei": (io.BytesIO(b"%PDF-1"), "x.pdf")}, content_type="multipart/form-data").status_code == 403, "upload needs edit right")
r = adm.post(f"/anleitungen/datei/{j['id']}/loeschen", data={"csrf": "t"}, headers={"X-Requested-With": "fetch"})
check(r.get_json() == {"ok": True} and not db.execute("SELECT 1 FROM doc_files WHERE id=?", (j["id"],)).fetchone(), "json delete")
check("ico" in txt(adm.get("/anleitungen")) and "📘" not in txt(adm.get("/anleitungen")), "svg icons, no emoji")
print("HANDBUCH OK", ok)
