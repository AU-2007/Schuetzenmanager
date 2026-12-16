# Fehlerbehebung

## Anmeldung

**Passwort vergessen.** Der Admin öffnet den Benutzer und setzt ein neues Passwort. Beim nächsten Login muss es geändert
werden.

**Handy verloren, Passkey oder Authenticator weg.** Erst einen der Wiederherstellungscodes probieren. Sonst setzt der Admin
unter *Benutzer → Zugang → 2FA zurücksetzen* zurück. Admins, die sich selbst ausgesperrt haben:
`docker compose exec -w /srv/app mannschaften flask --app app reset-2fa BENUTZERNAME`

**„Zu viele Fehlversuche“.** Nach 10 falschen Versuchen ist das Konto 10 Minuten gesperrt. Der Admin kann die Sperre in der
Benutzerliste sofort aufheben.

**Passkey-Fehler mit „tabs.update“ oder „unsupported by Firefox“.** Das kommt von einer Browser-Erweiterung, meistens einem
Passwort-Manager wie Bitwarden. Dort die Passkey-Funktion ausschalten, einen anderen Browser nehmen oder die
Authenticator-App einrichten.

**Nach einem Update muss ich mich neu anmelden.** Das passiert einmalig, wenn sich die Sitzungsverwaltung geändert hat.

## Handy

**Kalender bleibt auf dem Handy leer.** In der Google-Kalender-App unter *Einstellungen* den Kalender antippen und
*Synchronisieren* einschalten. Google holt neue Termine nur alle paar Stunden ab.

**Keine Push-Nachrichten.** Im Profil auf dem Gerät neu einschalten und *Test-Nachricht schicken*. Auf dem iPhone muss die
App auf dem Home-Bildschirm liegen und von dort geöffnet werden. Sind Benachrichtigungen für die Seite im Browser
blockiert, dort erlauben.

**Das Logo auf dem Startbildschirm ist noch das alte.** Handys merken sich das Symbol. Die App vom Startbildschirm
entfernen und neu hinzufügen.

## Server

**Die App ist nicht erreichbar.** Auf dem Server:
```bash
cd /opt/schuetzenverein
./scripts/status.sh
docker compose ps
docker compose logs --tail 50
```

**Ein Update hat etwas kaputt gemacht.** *Wartung → Zurückrollen* auf die vorige Version oder
`./update.sh --rollback <commit>`. Daten mit *Sicherung einspielen* zurückholen.

**Docker startet im Proxmox-LXC nicht.** Beim Container unter *Optionen → Features* „Nesting“ einschalten und neu starten.

**Die Wartungsseite meldet, dass Port 8000 offen ist.** In der `.env` `BIND_IP=127.0.0.1` setzen, wenn Tunnel oder Caddy
auf demselben Server laufen, dann `docker compose up -d`.

**Caddy holt kein Zertifikat.** Die Domain muss per DNS-A-Eintrag auf den Server zeigen, und die Ports 80 und 443 müssen
von außen erreichbar sein. Den Stand zeigt *App-Einstellungen → Server & Wartung → Caddy (Proxy)*.

**Die Wartungsknöpfe tun nichts.** Der Wartungsdienst fehlt. Einmal `sudo bash scripts/einrichten.sh` ausführen.

## Noch etwas?

In der App gibt es unter *Profil → Anleitungen* kurze Schritt-für-Schritt-Hilfen, passend zur eigenen Rolle. Fehler im
Programm bitte als [Issue](https://github.com/AU-2007/Schuetzenmanager/issues) melden.
