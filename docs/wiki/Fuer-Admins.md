# Für Admins

Der Admin darf alles, was ein Mannschaftsführer darf, und zwar bei jeder Mannschaft. Dazu kommen Benutzer, Verein und
Wartung. Der Admin ist kein Schütze. Seine Übersicht zeigt statt Terminen den Zustand der App.

## Admin-Übersicht

Solange noch nicht alles eingerichtet ist, steht ganz oben die Liste **Einrichtung**: Vereinsname, Logo, zweiter Faktor,
Mitglieder, Mannschaften mit Mannschaftsführer, Mailversand und erste Sicherung. Jeder Punkt führt zur passenden Seite.
Wenn alles erledigt ist, verschwindet sie.

- Wer gerade online ist und die letzten Anmeldungen mit Zeit, Gerät und IP, auch Fehlversuche
- das Fehlerprotokoll mit Details zu jedem Serverfehler
- offene Aufgaben: Verlegungsanträge, Wettkämpfe ohne Ergebnis, Mannschaften ohne Mannschaftsführer, Mitglieder, die sich
  nie angemeldet haben
- unter *Server & Wartung* den Zustand des Servers und ein Datenbank-Backup zum Herunterladen

Protokolle werden nach 90 Tagen gelöscht.

## Benutzer

- **Viele auf einmal:** In der Liste nach Verein, Rolle, Mannschaft, Gruppe oder „nie angemeldet“ filtern, anhaken und
  sperren, entsperren, die Rolle ändern oder löschen. Zum Löschen muss `LÖSCHEN` eingetippt werden.
- **Sperren:** Der Benutzer ist sofort auf allen Geräten abgemeldet, seine Ergebnisse bleiben. Das ist der richtige Weg
  bei Austritt oder Pause.
- **Vorübergehend gesperrt:** Nach 10 falschen Passwörtern ist ein Konto 10 Minuten gesperrt. In der Liste lässt sich
  die Sperre sofort aufheben.
- **Endgültig löschen:** Zeigt vorher, was mit gelöscht wird. Der Benutzername muss eingetippt werden.
- **Passwort zurücksetzen:** Benutzer öffnen, neues Passwort eintragen. Beim nächsten Login muss er es ändern.
- **2FA zurücksetzen:** Benutzer öffnen, *Zugang → 2FA zurücksetzen*. Nur wenn das Handy weg ist und keine
  Wiederherstellungscodes mehr da sind.

Sich selbst kann der Admin weder sperren noch löschen.

## Import

Unter *Verein → Daten importieren* Schützen (Name, Schützen-ID, Pass-Nr., Verein) oder Gegner aus einer CSV-Datei,
etwa aus dem DISAG-Stammdaten-Export oder Excel. Bei Schützen mit Vereinsspalte fragt die App je Verein, ob sie als
Mitglieder, als Gegnerschützen oder gar nicht übernommen werden.

## Gegner

Oben rechts *Gegner*: Gegnervereine mit Ort, Mannschaften und Schützen. Ein RWK-Import verknüpft passende Gegner
automatisch. Neue Vereine aus dem Import landen unter „Bitte zuordnen“. Doppelte Vereine lassen sich zusammenführen.

## Neue Saison

*Mannschaften → Neue Saison*. Saison prüfen (z. B. 2027/28) und Mannschaften auswählen. Sie werden mit Stamm- und
Ersatzschützen, Mannschaftsführer und Bearbeitern übernommen. Die alten Mannschaften kommen mit allen Ergebnissen ins
Archiv. Danach bei jeder Mannschaft Liga und RWK-Link prüfen und den neuen Plan importieren.

## E-Mail-Versand

*Verein → E-Mail-Versand*: Server, Port, Verschlüsselung (meist STARTTLS auf Port 587), Benutzer, Passwort und Absender
eines Postfachs eintragen, speichern, dann *Test-Mail schicken*. Danach können alle im Profil E-Mail als Weg für
Benachrichtigungen wählen.

- Nehmt ein eigenes Vereinspostfach. Bei Gmail, GMX, Web.de und Co. braucht es meist ein App-Passwort.
- Das Passwort wird nie angezeigt. Leer lassen beim Speichern behält das alte.
- Es liegt in der Datenbank, also auch in Sicherungen und im Datenbank-Download. Behandelt die Sicherungen entsprechend.
- Feld *Server* leer speichern schaltet den Versand ab und löscht das Passwort.

## Logo

*Verein → Logo*: PNG oder JPG hochladen, am besten quadratisch. Es erscheint oben in der App, auf der Anmeldeseite, im
Browser-Tab und auf dem Handy-Startbildschirm. Gespeichert wird es nur auf eurem Server unter `data/logo/` und damit auch
in den Sicherungen. *Neutrales Logo verwenden* stellt das Standard-Logo wieder her.

## Zwei-Faktor-Anmeldung

Für Admins ist ein zweiter Faktor Pflicht. Ohne ihn leitet die App auf die Seite *Sicherheit & Anmeldung* um. Den
letzten Faktor kann ein Admin nicht entfernen.

Wer als Admin ausgesperrt ist und keine Wiederherstellungscodes mehr hat:

```bash
cd /opt/schuetzenverein
docker compose exec -w /srv/app mannschaften flask --app app reset-2fa BENUTZERNAME
```

Danach mit Passwort anmelden und sofort neu einrichten.
