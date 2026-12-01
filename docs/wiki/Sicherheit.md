# Sicherheit

## Was eingebaut ist

**Anmeldung**
- Passwörter werden nur als Hash gespeichert, mindestens 8 Zeichen, beim ersten Login muss jeder sein eigenes festlegen.
- Zwei-Faktor-Anmeldung mit Passkey oder Authenticator-App, für alle wählbar und für Admins Pflicht. Dazu 10
  Wiederherstellungscodes, jeder nur einmal gültig.
- Nach 10 Fehlversuchen in 10 Minuten ist Schluss, gezählt pro IP und pro Benutzername. Ob es einen Benutzernamen gibt,
  lässt sich an Meldung und Antwortzeit nicht erkennen.
- Sitzungen stehen auch in der Datenbank. Abmelden und Passwortwechsel machen kopierte Cookies ungültig.

**Webseite**
- Schutz gegen gefälschte Formulare (CSRF) bei jeder Aktion, gegen Cross-Site-Scripting, SQL-Injection und
  Weiterleitungen auf fremde Seiten
- Sicherheits-Header: Content-Security-Policy, Schutz vor Einbetten in fremde Seiten, kein Caching persönlicher Seiten,
  HSTS bei HTTPS
- Profilbilder und Logo werden geprüft und neu gespeichert, nur JPEG, PNG, WebP und GIF, Uploads höchstens 10 MB

**Server**
- Der Container läuft ohne Root und mit schreibgeschütztem Dateisystem.
- Die App führt keine Befehle auf dem Server aus. Der Wartungsdienst kennt nur feste Aktionen und prüft jeden Auftrag.
- Die Wartungsskripte laufen als root, folgen im Datenordner aber keinen Symlinks (`scripts/safeio.py`). Ein übernommener
  Container kann so keine Systemdateien lesen oder überschreiben.
- Python-Pakete werden bei jedem Update neu installiert, höchstens einmal am Tag.

**Daten nach außen**
- Kalender-Abo-Links enthalten 256 Bit Zufall und lassen sich jederzeit erneuern.
- Push-Nachrichten gehen nur an die bekannten Push-Dienste (Google, Apple, Mozilla, Microsoft) und sind verschlüsselt.

## Geprüft

Bei jedem Push laufen automatische Angriffstests mit. Sie probieren unter anderem Skripte in Namen, fremde IDs in der
Adresse, Admin-Seiten ohne Rechte, getarnte Dateien beim Upload, das mehrfache Einlösen von Codes und SQL-Injection.
Dazu ruft ein Test jede Seite und jedes Formular der App mit kaputten Eingaben auf, als Admin, als Schütze und ohne
Anmeldung.

## Checkliste vor dem Livegang

- [ ] `SECRET_KEY` mit `openssl rand -hex 32` gesetzt (macht das Installationsskript)
- [ ] Startpasswort geändert und zweiter Faktor für den Admin eingerichtet
- [ ] Nur über HTTPS erreichbar, `COOKIE_SECURE=1` und `TRUST_PROXY=1`
- [ ] `BIND_IP=127.0.0.1`, Port 8000 nie direkt ins Internet
- [ ] Server in einem eigenen VLAN oder einer DMZ
- [ ] Sicherungen eingerichtet, `data/` und der Sicherungsordner mit `chmod 700`
- [ ] Mitglieder informiert, dass Anmeldungen mit IP und Gerät 90 Tage protokolliert werden

## Datenschutz

Wer die App betreibt, ist Verantwortlicher im Sinne der DSGVO. Gespeichert werden Namen, Pass-Nummern, Jahrgang,
Ergebnisse, Rückmeldungen und Anmeldeprotokolle mit IP und Gerät (90 Tage). Daten gehen nicht an Dritte. Ausnahme:
Wer Push-Benachrichtigungen einschaltet, bekommt sie über den Push-Dienst seines Browsers zugestellt, verschlüsselt.

## Eine Lücke gefunden?

Bitte nicht mit Details als öffentliches Issue melden. Ist im Repository unter *Security* die vertrauliche Meldung
eingeschaltet, dort *Report a vulnerability* nutzen. Sonst ein Issue ohne Details anlegen und um Kontakt bitten.
