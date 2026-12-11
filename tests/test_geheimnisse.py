"""Das Repository ist öffentlich: keine Schlüssel, Passwörter, Datenbanken oder echten Kontaktdaten einchecken.
Prüft alle Dateien, die Git verwaltet. Schlägt an, bevor etwas auf GitHub landet (läuft auch in GitHub Actions)."""
import os, re, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1

try:
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
except (OSError, subprocess.CalledProcessError):
    print("GEHEIMNISSE übersprungen (kein Git)"); sys.exit(0)

BAD_FILES = re.compile(r"(^|/)(\.env|.*\.(db|sqlite|db-wal|db-shm|pem|key|p12|pfx|tar\.gz|bak))$")
SECRETS = {
    "privater Schlüssel": r"-----BEGIN [A-Z ]*PRIVATE KEY-----(\\n|\s)*[A-Za-z0-9+/=\s]{100,}",
    "GitHub-Token": r"\b(ghp|gho|ghs|ghu)_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}",
    "AWS-Schlüssel": r"\bAKIA[0-9A-Z]{16}\b",
    "Slack-Token": r"\bxox[abpr]-[A-Za-z0-9-]{10,}",
    "Cloudflare-Tunnel-Token": r"\beyJhIjoi[A-Za-z0-9+/=]{40,}",
    "gesetztes Passwort/Secret": r"""^\s*(SECRET_KEY|ADMIN_PASSWORD|SMTP_PASS\w*|API_KEY|TOKEN)\s*=\s*(?!bitte-aendern\s*$)[^\s#$<{('"][^\s#(),'"]{7,}\s*(#.*)?$""",
    "UniFi-Konsolen-ID": r"\b[0-9A-F]{40,}:\d{6,}\b",
}
# Echte Adressen: alles außer Beispiel-/Test-Domains
MAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+\.)+[A-Za-z]{2,}\b")
MAIL_OK = re.compile(r"@(example\.(com|org|net|de)|beispiel\.de|meinverein\.de|sv-musterdorf\.de|b\.de|y\.de|test\.de|verein\.local|"
                     r"users\.noreply\.github\.com|anthropic\.com|meyton\.eu)$", re.I)

for f in files:
    check(not BAD_FILES.search(f), f"Datei gehört nicht ins Repository: {f}")
    if f.endswith((".png", ".jpg", ".ico", ".pdf")):
        continue
    try:
        text = open(os.path.join(ROOT, f), encoding="utf-8", errors="replace").read()
    except OSError:
        continue
    for name, rx in SECRETS.items():
        m = re.search(rx, text, re.M)
        check(not m, f"{name} in {f}: {m.group(0)[:40] if m else ''}")
    for m in MAIL.finditer(text):
        check(MAIL_OK.search(m.group(0)), f"echte E-Mail-Adresse in {f}: {m.group(0)}")
print("GEHEIMNISSE OK", ok)
