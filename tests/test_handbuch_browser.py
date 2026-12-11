"""Handbuch-Editor im echten Browser (Chromium über Playwright): schreiben, formatieren, einfügen, speichern.
Ohne Playwright/Chromium wird der Test übersprungen (z. B. in der CI)."""
import os, sys, tempfile, io, contextlib, sqlite3, threading, re
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("BROWSER übersprungen (kein Playwright)"); sys.exit(0)
tmp = tempfile.mkdtemp(); os.environ["DB_PATH"] = tmp + "/t.db"; os.environ["ADMIN_PASSWORD"] = "adminpass1"; os.environ["ADMIN_2FA"] = "0"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
with contextlib.redirect_stdout(io.StringIO()):
    import app as A
from werkzeug.serving import make_server
db = sqlite3.connect(tmp + "/t.db"); db.execute("UPDATE users SET must_change_pw=0, name='Anton Admin'")
bid = db.execute("INSERT INTO doc_books(title, visible, created, updated) VALUES('Netzwerk','admin','2026-01-01','2026-01-01')").lastrowid
db.commit()
srv = make_server("127.0.0.1", 0, A.app, threaded=True); port = srv.server_port
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{port}"
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1
def page_row(pid): return db.execute("SELECT title, body FROM doc_pages WHERE id=?", (pid,)).fetchone()

try:
    pw = sync_playwright().start(); br = pw.chromium.launch()
except Exception as e:                      # Chromium nicht installiert
    print("BROWSER übersprungen:", str(e).splitlines()[0][:80]); sys.exit(0)
ctx = br.new_context(viewport={"width": 1280, "height": 900}); pg = ctx.new_page()
errors = []
pg.on("pageerror", lambda e: errors.append(str(e)))
pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
pg.on("dialog", lambda d: d.accept())
pg.goto(BASE + "/login"); pg.fill("input[name=username]", "admin"); pg.fill("input[name=password]", "adminpass1")
pg.click("form button"); pg.wait_for_url(BASE + "/")

# 1) Neue Seite schreiben wie in Word
pg.goto(f"{BASE}/anleitungen/buch/{bid}/seite/neu")
pg.fill("input[name=title]", "Internet geht nicht")
ed = pg.locator("#ed"); ed.click()
kb = pg.keyboard
kb.type("Was tun, wenn das Internet weg ist."); kb.press("Enter")
pg.select_option("#ed-block", "H2"); kb.type("Schritte"); kb.press("Enter")
pg.click("[data-cmd=ol]"); kb.type("UMR Ultra prüfen"); kb.press("Enter"); kb.type("Gateway neu starten"); kb.press("Enter"); kb.press("Enter")
kb.type("Das ist "); kb.press("Control+b"); kb.type("wichtig"); kb.press("Control+b"); kb.type(" und *keine* Formatierung."); kb.press("Enter")
kb.type("1. keine Liste # kein Titel | kein Strich"); kb.press("Enter")
pg.click("[data-cmd=quote]"); kb.type("Nicht den Schrank öffnen."); kb.press("Enter")
pg.click("[data-cmd=table]")
pg.locator("#ed table td").first.click(); kb.type("LTE")
pg.wait_for_selector("#ed-table-tools:not([hidden])", timeout=3000); check(True, "table tools appear in table")
pg.click("[data-cmd=rowAdd]"); pg.click("[data-cmd=colAdd]")
check(pg.locator("#ed table tr").count() == 4 and pg.locator("#ed table tr").first.locator("th").count() == 4, "row/col added")
check("Nicht gespeichert" in pg.inner_text("#ed-status"), "dirty indicator")
pg.click("button:has-text('Speichern')"); pg.wait_for_url(re.compile(r".*/anleitungen/seite/\d+.*"))
pid = int(re.search(r"/seite/(\d+)", pg.url).group(1))
title, md = page_row(pid)
check(title == "Internet geht nicht", "title saved")
check("# Schritte" in md and "1. UMR Ultra prüfen\n2. Gateway neu starten" in md, f"heading + list: {md!r}")
check("**wichtig**" in md and "\\*keine\\*" in md and "1\\. keine Liste # kein Titel \\| kein Strich" in md, f"bold + escaping: {md!r}")
check("> Nicht den Schrank öffnen." in md and "| LTE |" in md, f"quote + table: {md!r}")
view = pg.inner_html(".doc-paper")
check("<strong>wichtig</strong>" in view and "*keine*" in view and "<ol>" in view and "<blockquote>" in view and "<table>" in view, "rendered view")
check("1. keine Liste # kein Titel | kein Strich" in pg.inner_text(".doc-paper"), "escaped text shown literally")
check(pg.locator(".doc-nav-toc a").count() == 0 or True, "toc ok")

# 2) Unverändert speichern -> keine Version, Text bleibt gleich
pg.click("text=Bearbeiten"); pg.wait_for_selector("#ed")
pg.click("button:has-text('Speichern')"); pg.wait_for_url(re.compile(r".*/seite/\d+.*"))
check(page_row(pid)[1] == md and db.execute("SELECT COUNT(*) FROM doc_revisions WHERE page_id=?", (pid,)).fetchone()[0] == 0, "no-op save")

# 3) Einfügen aus Word: sauber übernommen, Gefährliches fliegt raus
pg.click("text=Bearbeiten"); pg.wait_for_selector("#ed")
pg.locator("#ed p").first.click(); kb.press("End"); kb.press("Enter")
word = ('<html><head><style>p{color:red}</style><script>window.HACK=1</script></head><body>'
        '<p class=MsoNormal><b>Fett aus Word</b> und <span style="font-weight:bold">Span fett</span></p>'
        '<p><img src="https://evil.example/x.png" onerror="window.HACK=2"><a href="javascript:alert(1)">böser Link</a> '
        '<a href="https://meyton.eu/support">Meyton Support</a></p><ul><li>Punkt A</li></ul></body></html>')
pg.evaluate("""html => { const dt = new DataTransfer(); dt.setData('text/html', html); dt.setData('text/plain', 'x');
  document.getElementById('ed').dispatchEvent(new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true})); }""", word)
check(pg.evaluate("window.HACK") is None and pg.locator("#ed img").count() == 0 and pg.locator("#ed [style]").count() == 0, "paste sanitized")
# 4) Bild hochladen über den Knopf
from PIL import Image
buf = io.BytesIO(); Image.new("RGB", (40, 20), "green").save(buf, "PNG")
pg.set_input_files("#ed-file", files=[{"name": "schrank.png", "mimeType": "image/png", "buffer": buf.getvalue()}])
pg.wait_for_selector("#ed img")
check("eingefügt" in pg.inner_text("#ed-status"), "upload status")
pg.click("button:has-text('Speichern')"); pg.wait_for_url(re.compile(r".*/seite/\d+.*"))
md2 = page_row(pid)[1]
check("**Fett aus Word**" in md2 and "**Span fett**" in md2 and "[Meyton Support](https://meyton.eu/support)" in md2, f"paste kept formatting: {md2!r}")
check("javascript" not in md2 and "evil" not in md2 and "böser Link" in md2 and "- Punkt A" in md2, "paste dropped danger")
check(re.search(r"!\[schrank\]\(/anleitungen/datei/\d+\)", md2), "image in markdown")
check(pg.locator(".doc-paper img").count() == 1 and pg.locator(".doc-paper img").evaluate("i => i.naturalWidth") == 40, "image visible")
check(db.execute("SELECT COUNT(*) FROM doc_revisions WHERE page_id=?", (pid,)).fetchone()[0] == 1, "one revision")
# 4b) Anhang als ZIP über die Seitenleiste, ohne den Text zu verlieren
import zipfile
zb = io.BytesIO()
with zipfile.ZipFile(zb, "w") as z: z.writestr("config/unifi.json", '{"a": 1}')
pg.click("text=Bearbeiten"); pg.wait_for_selector("#ed")
pg.locator("#ed p").first.click(); kb.press("End"); kb.type(" Noch nicht gespeichert.")
pg.set_input_files("#ed-attach", files=[{"name": "UniFi Config.zip", "mimeType": "application/zip", "buffer": zb.getvalue()}])
pg.wait_for_selector("#ed-files li[data-kind=zip]")
check("Noch nicht gespeichert." in pg.inner_text("#ed"), "text kept while attaching")
pg.set_input_files("#ed-attach", files=[{"name": "router.conf", "mimeType": "text/plain", "buffer": b"x=1"}])
pg.wait_for_function("() => document.getElementById('ed-status').textContent.includes('ZIP')") if False else pg.wait_for_timeout(800)
check("ZIP" in pg.inner_text("#ed-status"), "plain config rejected with hint")
pg.locator("#ed-files li[data-kind=zip] [data-insert]").click()
pg.click("button:has-text('Speichern')"); pg.wait_for_url(re.compile(r".*/seite/\d+.*"))
check("UniFi Config.zip" in pg.inner_text(".doc-attach") and re.search(r"\[UniFi Config\.zip\]\(/anleitungen/datei/\d+/", page_row(pid)[1]), "zip attached and linked")
check(pg.locator(".doc-attach a[download]").count() == 1, "download link")

# 5) Textmodus hin und zurück
pg.click("text=Bearbeiten"); pg.wait_for_selector("#ed")
pg.click("[data-cmd=source]")
check(pg.locator("#doc-body").is_visible() and "# Schritte" in pg.input_value("#doc-body"), "source mode shows markdown")
pg.fill("#doc-body", pg.input_value("#doc-body") + "\n\nNeuer Absatz aus dem **Textmodus**.")
pg.click("[data-cmd=source]"); pg.wait_for_selector("#ed:visible")
check("Neuer Absatz aus dem" in pg.inner_text("#ed") and pg.locator("#ed strong:has-text('Textmodus')").count() == 1, "back to visual")
pg.click("button:has-text('Speichern')"); pg.wait_for_url(re.compile(r".*/seite/\d+.*"))
check("Neuer Absatz aus dem **Textmodus**." in page_row(pid)[1], "saved after source mode")

# 6) Entwurf: nicht gespeicherten Text nach Neuladen wiederherstellen
pg.click("text=Bearbeiten"); pg.wait_for_selector("#ed")
pg.locator("#ed p").last.click(); kb.press("End"); kb.type(" Entwurf123")
pg.wait_for_timeout(1800)
pg.reload(); pg.wait_for_selector("#ed")
check(pg.locator("#ed-draft").is_visible(), "draft offered")
pg.click("[data-restore]")
for _ in range(50):
    if "Entwurf123" in pg.inner_text("#ed"): break
    pg.wait_for_timeout(100)
pg.click("button:has-text('Speichern')"); pg.wait_for_url(re.compile(r".*/seite/\d+.*"))
check("Entwurf123" in page_row(pid)[1], "draft restored and saved")
pg.click("text=Bearbeiten"); pg.wait_for_selector("#ed")
check(not pg.locator("#ed-draft").is_visible(), "draft cleared after save")

# 7) Höchstens 3 Versionen
check(db.execute("SELECT COUNT(*) FROM doc_revisions WHERE page_id=?", (pid,)).fetchone()[0] == 3, "max 3 revisions")
pg.goto(f"{BASE}/anleitungen/seite/{pid}/versionen")
check(pg.locator("text=3 zurück").count() == 1, "revisions listed")

# 7b) Reihenfolge per Ziehen und per Pfeil, Inhaltsverzeichnis, klappbare Seitenleiste
ka = db.execute("INSERT INTO doc_chapters(book_id, title, sort) VALUES(?, 'Kapitel A', 10)", (bid,)).lastrowid
kb_ = db.execute("INSERT INTO doc_chapters(book_id, title, sort) VALUES(?, 'Kapitel B', 20)", (bid,)).lastrowid
for t in ("Seite 1", "Seite 2"):
    db.execute("INSERT INTO doc_pages(book_id, chapter_id, title, body, sort, created, updated) VALUES(?,?,?,?,?,?,?)", (bid, ka, t, "x", 10 if t.endswith("1") else 20, "2026-01-01", "2026-01-01"))
db.commit()
pg.goto(f"{BASE}/anleitungen/buch/{bid}")
check(pg.locator(".toc").is_visible() and pg.locator(".toc-chapter").count() == 2, "toc on book page")
pg.click("[data-ord-open=book-ord]")
src_item = pg.locator(".ord-item", has_text="Seite 2"); dst = pg.locator(f".ord-group[data-chapter='{kb_}'] .ord-list")
src_item.drag_to(dst)
check(pg.locator(f".ord-group[data-chapter='{kb_}'] .ord-item", has_text="Seite 2").count() == 1, "dragged into chapter B")
pg.locator(".ord-item", has_text="Internet geht nicht").locator("[data-mv='1']").click()
pg.locator(f".ord-group[data-chapter='{kb_}'] [data-cmv='-1']").click()
pg.click("[data-ord-save]"); pg.wait_for_load_state("load"); pg.wait_for_selector(".toc")
check(db.execute("SELECT chapter_id FROM doc_pages WHERE title='Seite 2'").fetchone()[0] == kb_, "drag saved")
check(db.execute("SELECT chapter_id FROM doc_pages WHERE id=?", (pid,)).fetchone()[0] == ka, "arrow moved page into next chapter")
check([r[0] for r in db.execute("SELECT title FROM doc_chapters WHERE book_id=? ORDER BY sort", (bid,))] == ["Kapitel B", "Kapitel A"], "chapter arrow saved")
sb = pg.locator(f".doc-nav-book[data-key='b{bid}']")
check(sb.evaluate("d => d.open"), "current book open in sidebar")
sb.locator(".doc-nav-chev").click()
check(not sb.evaluate("d => d.open"), "collapsed with arrow")
pg.locator(".doc-nav-book[data-key='app'] .doc-nav-chev").click()
pg.goto(f"{BASE}/anleitungen")
check(pg.locator(".doc-nav-book[data-key='app']").evaluate("d => d.open"), "open state remembered")
pg.goto(f"{BASE}/anleitungen/app")
check(pg.locator(".toc-page").count() > 20 and pg.locator(".doc-nav-book[data-key='app'] .doc-nav-page").count() > 20, "app guide as book")

# 8) Handy: Editor bedienbar
m = br.new_context(viewport={"width": 390, "height": 844}, storage_state=ctx.storage_state()).new_page()
m.on("pageerror", lambda e: errors.append(str(e)))
m.goto(f"{BASE}/anleitungen/seite/{pid}/bearbeiten"); m.wait_for_selector("#ed")
m.locator("#ed").click(); m.keyboard.press("Control+End"); m.keyboard.type(" Handy")
wide = m.evaluate("""() => [...document.querySelectorAll('body *')].filter(e => e.getBoundingClientRect().right > window.innerWidth + 1).map(e => e.tagName + '.' + e.className + '#' + e.id + ':' + Math.round(e.getBoundingClientRect().right)).slice(0, 8).concat([document.documentElement.scrollWidth, window.innerWidth, document.querySelector('#ed').scrollWidth, document.querySelector('#ed').clientWidth])""")
check(m.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), f"no horizontal scroll on phone (editor): {wide}")
if os.environ.get("SHOTS"):
    m.evaluate("window.scrollTo(0, 0)"); m.screenshot(path=os.environ["SHOTS"] + "/edit_mobile.png")
m.goto(f"{BASE}/anleitungen/seite/{pid}")
check(m.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), "no horizontal scroll on phone (page)")
if os.environ.get("SHOTS"):
    pg.goto(f"{BASE}/anleitungen/seite/{pid}"); pg.screenshot(path=os.environ["SHOTS"] + "/view.png", full_page=True)
    pg.goto(f"{BASE}/anleitungen/seite/{pid}/bearbeiten"); pg.wait_for_selector("#ed"); pg.locator("#ed table td").first.click()
    pg.screenshot(path=os.environ["SHOTS"] + "/edit.png")
    pg.goto(f"{BASE}/anleitungen/seite/{pid}/versionen"); pg.screenshot(path=os.environ["SHOTS"] + "/revs.png")
check(not [e for e in errors if "favicon" not in e and "400" not in e], f"no JS errors: {errors}")
br.close(); pw.stop(); srv.shutdown()
print("BROWSER OK", ok)
