#!/usr/bin/env python3
"""Zeitpläne und Aufbewahrung der Sicherungen über die App-Konfiguration ändern. Läuft als root (über runner.py).

Aufruf:  zeitplan.py "TAGE|NEUBAU|MANUELL|SICHERUNG|PRUEFUNG|WARTUNG_AN|WARTUNG_TAG|WARTUNG_ZEIT|APP_UPDATE|NEUSTART"

  TAGE          1–365   tägliche Sicherungen so viele Tage aufheben
  NEUBAU        1–20    Sicherungen vor einem Neubau: so viele behalten
  MANUELL       1–50    Sicherungen von Hand: so viele behalten
  SICHERUNG     HH:MM   Uhrzeit der täglichen Sicherung
  PRUEFUNG      HH:MM   Uhrzeit der täglichen Update-Prüfung
  WARTUNG_AN    1/0     automatische Wartung (Sicherung, Updates, Neubau) an oder aus
  WARTUNG_TAG   Mon … Sun oder taeglich
  WARTUNG_ZEIT  HH:MM
  APP_UPDATE    1/0     bei der Wartung neue App-Versionen einspielen (0 = nur neu bauen)
  NEUSTART      HH:MM oder aus: Neustart nach Kernel-Updates

Sicherheit: Jeder Wert wird hier streng geprüft; geschrieben werden nur feste Bausteine.
"""
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import safeio   # noqa: E402
from proxy import env_with, write_root_file, read   # noqa: E402  gleiche sichere Schreibfunktionen

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SYSTEMD_DIR = os.environ.get("ZEITPLAN_SYSTEMD_DIR", "/etc/systemd/system")
APT_CONF = os.environ.get("ZEITPLAN_APT_CONF", "/etc/apt/apt.conf.d/52schuetzen-upgrades")
TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
DAYS = {"Mon": "Montag", "Tue": "Dienstag", "Wed": "Mittwoch", "Thu": "Donnerstag", "Fri": "Freitag",
        "Sat": "Samstag", "Sun": "Sonntag", "taeglich": "täglich"}
DEFAULT = {"tage": 14, "neubau": 3, "manuell": 5, "sicherung": "03:15", "pruefung": "06:30", "wartung_an": True,
           "wartung_tag": "Sun", "wartung_zeit": "04:00", "app_update": True, "neustart": "04:30"}


def _num(v, lo, hi, name):
    if not v.isdigit() or not lo <= int(v) <= hi:
        raise ValueError(f"{name}: bitte eine Zahl von {lo} bis {hi}.")
    return int(v)


def _time(v, name, allow_off=False):
    if allow_off and v == "aus":
        return v
    if not TIME_RE.match(v):
        raise ValueError(f"{name}: bitte eine Uhrzeit wie 03:15.")
    return v


def parse(param):
    """Parameter prüfen -> dict. Wirft ValueError mit deutscher Meldung."""
    parts = (param or "").split("|")
    if len(parts) != 10:
        raise ValueError("Ungültige Zeitplan-Angabe.")
    t, n, m, s, p, on, day, wt, upd, rb = parts
    if on not in ("0", "1") or upd not in ("0", "1"):
        raise ValueError("Ungültige Zeitplan-Angabe.")
    if day not in DAYS:
        raise ValueError("Wartung: unbekannter Wochentag.")
    return {"tage": _num(t, 1, 365, "Tägliche Sicherungen"), "neubau": _num(n, 1, 20, "Sicherungen vor Neubau"),
            "manuell": _num(m, 1, 50, "Sicherungen von Hand"), "sicherung": _time(s, "Sicherung"),
            "pruefung": _time(p, "Update-Prüfung"), "wartung_an": on == "1", "wartung_tag": day,
            "wartung_zeit": _time(wt, "Wartung"), "app_update": upd == "1", "neustart": _time(rb, "Neustart", True)}


def calendar(cfg, name):
    if name == "backup":
        return f"*-*-* {cfg['sicherung']}:00"
    if name == "pruefen":
        return f"*-*-* {cfg['pruefung']}:00"
    day = "" if cfg["wartung_tag"] == "taeglich" else cfg["wartung_tag"] + " "
    return f"{day}*-*-* {cfg['wartung_zeit']}:00"


def write_dropin(name, when):
    """Eigene Uhrzeit als Ergänzung zum Timer aus einrichten.sh (die Originaldatei bleibt unverändert)."""
    d = os.path.join(SYSTEMD_DIR, f"schuetzen-{name}.timer.d")
    os.makedirs(d, mode=0o755, exist_ok=True)
    if os.path.islink(d):
        raise ValueError(f"{d} ist ein Symlink.")
    path = os.path.join(d, "zeitplan.conf")
    tmp = path + ".neu"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o644)
    with os.fdopen(fd, "w") as fh:
        fh.write(f"# Von der App-Konfiguration gesetzt\n[Timer]\nOnCalendar=\nOnCalendar={when}\n")
    os.replace(tmp, path)


def apt_conf(cfg):
    on = cfg["neustart"] != "aus"
    return ("// Neustart nach Kernel-Updates nachts, die App und der Tunnel starten danach von selbst\n"
            "// Von der App-Konfiguration gesetzt\n"
            f'Unattended-Upgrade::Automatic-Reboot "{"true" if on else "false"}";\n'
            f'Unattended-Upgrade::Automatic-Reboot-Time "{cfg["neustart"] if on else "04:30"}";\n'
            'Unattended-Upgrade::Remove-Unused-Dependencies "true";\n')


def systemctl(*args):
    if os.environ.get("ZEITPLAN_NO_SYSTEMCTL"):
        print("systemctl", *args)
        return 0
    return subprocess.run(["systemctl", *args], capture_output=True).returncode


def main(param):
    cfg = parse(param)
    print(f"Sicherung täglich {cfg['sicherung']} (aufheben: {cfg['tage']} Tage, vor Neubau {cfg['neubau']}, "
          f"von Hand {cfg['manuell']}) · Update-Prüfung {cfg['pruefung']} · Wartung "
          f"{(DAYS[cfg['wartung_tag']] + ' ' + cfg['wartung_zeit']) if cfg['wartung_an'] else 'aus'}"
          f"{'' if cfg['app_update'] else ' (ohne neue App-Version)'} · Neustart nach Kernel-Updates "
          f"{cfg['neustart'] if cfg['neustart'] != 'aus' else 'aus'}", flush=True)
    env = read(".env") or ""
    write_root_file(".env", env_with(env, {
        "BACKUP_KEEP_TAGE": str(cfg["tage"]), "BACKUP_KEEP_NEUBAU": str(cfg["neubau"]),
        "BACKUP_KEEP_MANUELL": str(cfg["manuell"]), "WARTUNG_APP_UPDATE": "1" if cfg["app_update"] else "0"}), 0o600)
    for name in ("backup", "pruefen", "wartung"):
        write_dropin(name, calendar(cfg, name))
    if os.path.isdir(os.path.dirname(APT_CONF)):
        tmp = APT_CONF + ".neu"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o644)
        with os.fdopen(fd, "w") as fh:
            fh.write(apt_conf(cfg))
        os.replace(tmp, APT_CONF)
    rc = systemctl("daemon-reload")
    for name in ("backup", "pruefen"):
        rc |= systemctl("restart", f"schuetzen-{name}.timer")
    if cfg["wartung_an"]:
        rc |= systemctl("enable", "--now", "schuetzen-wartung.timer")
        rc |= systemctl("restart", "schuetzen-wartung.timer")
    else:
        rc |= systemctl("disable", "--now", "schuetzen-wartung.timer")
    safeio.update_json(os.path.join(APP_DIR, "data", "wartung.json"),
                       {"zeitplan": cfg, "keep": {"neubau": str(cfg["neubau"]), "manuell": str(cfg["manuell"]),
                                                  "taeglich_tage": str(cfg["tage"])}})
    if rc:
        print("Hinweis: systemd hat nicht alle Zeitpläne bestätigt. Auf dem Server prüfen: systemctl list-timers 'schuetzen-*'")
        return 1
    print("Gespeichert. Die neuen Aufbewahrungszahlen gelten ab der nächsten Sicherung.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else ""))
    except ValueError as e:
        print(f"Abgelehnt: {e}")
        sys.exit(2)
