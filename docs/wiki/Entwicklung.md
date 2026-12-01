# Entwicklung

## Aufbau

Die App ist mit Flask 3, SQLite und Jinja2 gebaut und läuft mit gunicorn in einem Docker-Container. Es gibt keinen
Build-Schritt und kein JavaScript-Framework. Das bisschen JavaScript liegt in `app/static/js/`.

```
app/
  app.py          Routen, Datenbank, Logik
  sicherheit.py   Passkeys (WebAuthn), Authenticator-Codes (TOTP), QR-Code
  webpush.py      Push-Benachrichtigungen (RFC 8291/8292)
  templates/      Jinja2-Vorlagen
  static/         CSS, JavaScript, neutrales Logo, Service Worker
scripts/          Wartung auf dem Server: runner.py, safeio.py, proxy.py, Sicherung, Updates
tests/            alle Tests, auch die Angriffstests
docs/wiki/        dieses Wiki
install.sh        Erstinstallation
update.sh         Update mit Sicherung und automatischem Rückfall
```

## Lokal starten

```bash
pip install -r requirements.txt
DB_PATH=/tmp/verein.db ADMIN_PASSWORD=testpasswort1 python3 app/app.py
```

Danach läuft die App unter `http://127.0.0.1:8000`.

## Tests

```bash
python3 tests/run_all.py              # App
sudo python3 tests/run_all.py --root  # zusätzlich Wartungsskripte und Installation
```

Bei jedem Push laufen alle Tests als GitHub Action. Die Datenbank wird beim Start automatisch erweitert
(`MIGRATIONS` in `app.py`). Migrationen fügen nur Spalten hinzu, damit ältere Versionen weiter laufen.

## Das Wiki bearbeiten

Die Seiten liegen in `docs/wiki/` im Repository. Nach jedem Push auf `main` überträgt eine GitHub Action sie ins Wiki.
Änderungen deshalb dort machen und nicht direkt im Wiki, sonst werden sie beim nächsten Push überschrieben.
