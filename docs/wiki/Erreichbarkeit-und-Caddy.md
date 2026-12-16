# Erreichbarkeit und Caddy

Die App gehört nur mit HTTPS ins Internet. Port 8000 sollte nie direkt freigegeben werden.

## Welcher Weg passt?

| Weg | Wann | Kosten |
|---|---|---|
| Cloudflare Tunnel | Server zu Hause, kein offener Port nötig | kostenlos |
| Caddy hinter dem Tunnel | wie oben, plus eigene Regeln | kostenlos |
| Caddy direkt | Cloud-Server ohne Tunnel, Ports 80 und 443 offen | kostenlos |

## Cloudflare Tunnel

1. In der `.env`: `BIND_IP=127.0.0.1`, `TRUST_PROXY=1`, `COOKIE_SECURE=1`. Das Installationsskript setzt das bei
   „Cloudflare Tunnel“ schon so.
2. Auf [one.dash.cloudflare.com](https://one.dash.cloudflare.com) unter *Networks → Tunnels* einen Tunnel anlegen
   (Typ Cloudflared).
3. Den angezeigten Befehl für Debian/Ubuntu auf dem Server ausführen.
4. Public Hostname: eure Domain, Service **HTTP**, Ziel `localhost:8000`.

## Caddy über die App einrichten

Unter *App-Einstellungen → Server & Wartung → Caddy (Proxy)*:

- **Caddy benutzen:** an oder aus
- **Wie kommen die Anfragen an?**
  - *Über den Cloudflare Tunnel:* Caddy lauscht auf `http://localhost:8080`. Im Cloudflare-Dashboard das Tunnel-Ziel
    dorthin ändern, erst dann greifen die Regeln.
  - *Direkt aus dem Internet:* Caddy auf Port 80 und 443 mit Zertifikat.
- **Domains:** eine pro Zeile, die erste ist die Hauptadresse
- **Zertifikat** (nur bei „direkt“):
  - *Automatisch:* Let's Encrypt, kostenlos, Caddy kümmert sich ums Verlängern. Optional mit E-Mail für Warnungen.
  - *Eigenes Zertifikat:* z. B. das Origin-Zertifikat aus dem Cloudflare-Dashboard (SSL/TLS → Origin Server). Zertifikat
    und Schlüssel im PEM-Format einfügen.
  - *Selbst signiert:* nur zum Testen, Browser zeigen eine Warnung.
- **Regeln:** komprimiert ausliefern, größte erlaubte Anfrage in MB, Wartungsseite nur aus bestimmten Netzen

Dazu die Knöpfe *Übernehmen*, *Caddy ausschalten* (behält die Einstellungen) und *Standardwerte*.

Vor dem Umschalten lässt der Server Caddy die neue Einstellung prüfen. Klappt etwas nicht, stellt er die alte
Einstellung wieder her. Steht in der Netzliste deine eigene Adresse nicht drin, lehnt die App die Einstellung ab,
damit du dich nicht aus der Wartung aussperrst.

## Nur über HTTPS und die Domain

Im Modus „direkt“ kommt man nur noch über `https://` und die eingetragenen Domains auf die App:

| Aufruf | Ergebnis |
|---|---|
| `http://eure-domain.de` | Weiterleitung auf HTTPS |
| `https://eure-domain.de` | App |
| `http://<Server-IP>` | Verbindung wird abgebrochen |
| `https://<Server-IP>` | abgelehnt, kein Zertifikat |
| fremde Domain, die auf den Server zeigt | abgelehnt |

Außerdem lauscht die App nur noch lokal (`BIND_IP=127.0.0.1`) und nimmt nur die Domains an (`ALLOWED_HOSTS`). Docker
öffnet veröffentlichte Ports an der Firewall vorbei. Ist Port 8000 trotzdem von außen erreichbar, warnt die Wartungsseite.

## Zertifikatsstatus

Im Bereich *Caddy (Proxy)* steht, von wem das Zertifikat ist, bis wann es gilt und ob es öffentlich vertrauenswürdig
ist. Der Stand wird nach dem Umschalten und bei jedem *Auf Updates prüfen* neu abgefragt.
