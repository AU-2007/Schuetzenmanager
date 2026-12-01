"""install.sh: Erstinstallation mit Attrappen für apt-get, docker und curl (kein echter Server nötig)."""
import os, subprocess, tempfile, shutil, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1
d = tempfile.mkdtemp(); b = os.path.join(d, "bin"); os.makedirs(b)
for name, body in (("apt-get", "exit 0"), ("systemd-detect-virt", "exit 0"), ("docker", f'echo "$@" >> {d}/docker.log; exit 0'),
                   ("curl", 'case "$*" in *healthz*) echo ok;; esac')):
    open(os.path.join(b, name), "w").write(f"#!/bin/sh\n{body}\n"); os.chmod(os.path.join(b, name), 0o755)
repo = os.path.join(d, "repo")
shutil.copytree(ROOT, repo, ignore=shutil.ignore_patterns("data", ".env", "__pycache__", "Caddyfile.local", "caddy-certs"))
subprocess.run("git add -A && git -c user.name=t -c user.email=t@t commit -qm t --allow-empty", shell=True, cwd=repo, check=True,
               capture_output=True)
branch = subprocess.run(["git", "-C", repo, "branch", "--show-current"], capture_output=True, text=True).stdout.strip()
def run(n, **env):
    e = dict(os.environ, PATH=b + ":" + os.environ["PATH"], INSTALL_DIR=os.path.join(d, n), REPO_URL=repo, BRANCH=branch,
             SKIP_EINRICHTEN="1", PROXY_CERT_TRIES="1", **env)
    r = subprocess.run(["bash", os.path.join(ROOT, "install.sh")], env=e, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return r, re.sub(r"\x1b\[[0-9;]*m", "", r.stdout + r.stderr)
env_of = lambda n: open(os.path.join(d, n, ".env")).read()
if os.geteuid() == 0:   # das Skript verlangt root (wie auf dem Server)
    r, out = run("a", VEREIN_NAME='SV "Tell" $(id) `id`', MODUS="heimnetz")
    check(r.returncode == 0 and "Fertig! Die App läuft." in out, out[-1500:])
    e = env_of("a"); pw = re.search(r"Startpasswort:\s+(\S+)", out).group(1)
    check(re.search(r"^SECRET_KEY=[0-9a-f]{64}$", e, re.M) and "ADMIN_PASSWORD=\n" in e and len(pw) == 16, e)
    check("VEREIN_NAME=SV Tell (id) id\n" in e and "$" not in e.split("VEREIN_NAME=")[1].split("\n")[0], "name sanitized")
    check("BIND_IP=0.0.0.0" in e and "COOKIE_SECURE=0" in e, "heimnetz values")
    check(oct(os.stat(os.path.join(d, "a", ".env")).st_mode & 0o777) == "0o600"
          and oct(os.stat(os.path.join(d, "a", "data")).st_mode & 0o777) == "0o700", "permissions")
    # halber Umlaut (Rücktaste löscht nur ein Byte von „ü“): darf nicht abstürzen
    r, out = run("utf", VEREIN_NAME="Sch\udcc3tzen SV Gr\u00fcn", MODUS="heimnetz")
    check(r.returncode == 0 and "VEREIN_NAME=Schtzen SV Grün\n" in env_of("utf"), out[-1500:])
    # abgebrochener Lauf hat ein leeres .env hinterlassen: neuer Lauf installiert trotzdem
    open(os.path.join(d, "utf", ".env"), "w").close()
    r, out = run("utf", VEREIN_NAME="SV Neu", MODUS="heimnetz")
    check(r.returncode == 0 and "Fertig! Die App läuft." in out and "VEREIN_NAME=SV Neu\n" in env_of("utf"), out[-1500:])
    r, out = run("a", VEREIN_NAME="X", MODUS="heimnetz")
    check(r.returncode == 0 and "schon installiert" in out and env_of("a") == e, "second run changes nothing")
    r, out = run("t", VEREIN_NAME="SV", MODUS="tunnel")
    check("BIND_IP=127.0.0.1" in env_of("t") and "TRUST_PROXY=1" in env_of("t") and "localhost:8000" in out, "tunnel")
    r, out = run("dm", VEREIN_NAME="SV", MODUS="domain", DOMAIN="https://App.SV-Test.de/", EMAIL="a@b.de")
    e = env_of("dm")
    check(r.returncode == 0 and "COMPOSE_FILE=docker-compose.yml:docker-compose.caddy.yml" in e and "ALLOWED_HOSTS=app.sv-test.de" in e
          and "https://app.sv-test.de" in out, out[-1200:])
    for n, kw, msg in (("x1", {"MODUS": "domain", "DOMAIN": "evil.de;rm -rf /"}, "keine gültige Domain"),
                       ("x2", {"MODUS": "quatsch"}, "MODUS muss"), ("x3", {"MODUS": "domain", "DOMAIN": "a.de", "EMAIL": "x"}, "E-Mail")):
        r, out = run(n, VEREIN_NAME="SV", **kw)
        check(r.returncode != 0 and msg in out and not os.path.exists(os.path.join(d, n)), f"{n}: {out[-300:]}")
    os.makedirs(os.path.join(d, "voll")); open(os.path.join(d, "voll", "x"), "w").close()
    r, out = run("voll", VEREIN_NAME="SV", MODUS="heimnetz")
    check(r.returncode != 0 and "nicht leer" in out, "non-empty dir refused")
    check(subprocess.run(["bash", "-n", os.path.join(ROOT, "install.sh")]).returncode == 0, "syntax")
else:
    print("  (ohne root nur Syntaxprüfung)")
    check(subprocess.run(["bash", "-n", os.path.join(ROOT, "install.sh")]).returncode == 0, "syntax")
print("INSTALL OK", ok)
