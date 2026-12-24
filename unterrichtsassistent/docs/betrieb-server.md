# Betrieb: Website auf einer kleinen VM

Die VM ist nur ein Webserver. Gebaut wird im Workflow `.github/workflows/site.yml` des Fach-Repos: Die Website entsteht neu,
wird getestet und landet im Branch `site`. Die VM holt `site` alle 5 Minuten ab und liefert die Dateien mit nginx aus. Kein
API-Schlüssel, kein eigener Dienst des Webservers. KI nutzt du über AIS.chat (Kopieren/Einfügen in der Kompaktwoche).

Seit 20.12.2026 läuft der Bau auf einem selbst gehosteten Runner (keine GitHub-Minuten, `betrieb-runner.md`), bei jedem Push auf
den Sammel-Branch der Woche (`claude/sammel-*`): Die VM-Website zeigt so das Material vom selben Tag, auch bevor es mit dem
wöchentlichen Sammel-PR auf `main` kommt. Der Runner kann im selben Container wie der Webserver laufen oder in einem anderen; er
schreibt nur den Branch `site`, der Webserver braucht weiterhin nur einen lesenden Deploy-Key.

## Was die VM braucht
- Debian 13 als VM oder LXC-Container auf Proxmox. 1 CPU, 512 MB RAM, 4 GB Platte reichen.
- Netz: eingehend nur Port 80 aus dem Schulnetz/Heimnetz oder über VPN; ausgehend nur HTTPS (443)
  und SSH (22) zu `github.com` sowie die Debian-Paketquellen. In Proxmox: Firewall der VM
  einschalten und eingehend nur Port 80 aus dem LAN erlauben. Nicht ins Internet freigeben.

## Einrichten (einmal, als root)
Das Skript `deploy/webserver-einrichten.sh` macht alle Schritte; du kannst es beliebig oft starten.
```bash
# Skript aus dem Kern (öffentliches Repo unterrichtsassistent-core) auf die VM holen:
curl -fsSLO https://raw.githubusercontent.com/sborowy/unterrichtsassistent-core/main/unterrichtsassistent/deploy/webserver-einrichten.sh
# PFAD = vm_pfad aus fach.yaml des Fach-Repos (Chemie: chemie-unterrichtsmaterial)
PFAD=chemie-unterrichtsmaterial bash webserver-einrichten.sh git@github.com:<besitzer>/chemie-unterrichtsassistent.git
```
1. Beim ersten Lauf installiert es `nginx` und `git`, legt den Benutzer `assistent` an und erzeugt
   einen Schlüssel. Es zeigt den öffentlichen Schlüssel (`ssh-ed25519 …`) und hält an.
2. Auf GitHub: Repository → *Settings* → *Deploy keys* → *Add deploy key*, Schlüssel einfügen,
   **„Allow write access“ nicht ankreuzen** (nur lesen).
3. Skript noch einmal starten. Es holt den Branch `site` nach `/var/www/unterrichtsassistent`,
   richtet nginx und das Abholen ein. Fertig: `http://<IP-der-VM>/chemie-unterrichtsmaterial/` (die Wurzel `/` leitet dorthin weiter).

Mit Passwort (Basic Auth): `PASSWORT_BENUTZER=fachschaft bash webserver-einrichten.sh …`
(fragt das Passwort; weitere Benutzer: Befehl mit anderem Namen wiederholen). Ohne HTTPS geht das
Passwort unverschlüsselt durchs Netz; im Heimnetz/VPN ist das meist vertretbar.

## Was das Skript einrichtet
- Schlüssel unter `/var/lib/assistent/.ssh/`; den Rechnerschlüssel von `github.com` trägt es nur
  ein, wenn er zum veröffentlichten Fingerabdruck passt.
- Abholen: Timer `assistent-aktualisieren.timer` (alle 5 Minuten). Kern ist dieser Einzeiler:
  ```bash
  cd /var/www/unterrichtsassistent && git fetch --depth 1 origin site && git reset --hard origin/site
  ```
  `reset` statt `pull`, weil GitHub den Branch `site` bei jedem Bau neu schreibt (kein Verlauf).
  Danach löscht das Skript frühere Stände (Reflog leeren, `git gc --prune=now`); unter 1 GB freiem Platz holt es nichts und meldet das im Protokoll.
  Ohne systemd ginge auch Cron:
  `*/5 * * * * assistent cd /var/www/unterrichtsassistent && git fetch -q --depth 1 origin site && git reset -q --hard origin/site`
- nginx (`/etc/nginx/sites-available/unterrichtsassistent`): nur statische Dateien, `.git` und
  andere versteckte Dateien gesperrt (404), Dateitypen aus `/etc/nginx/mime.types` (svg, docx,
  zip, pdf) plus `md`, `Cache-Control: no-cache`, damit neue Stände sofort sichtbar sind.

## Mehrere Orte auf einer VM (Lehrkraft 07.12.2026)
Das Chemie-Material liegt unter `/chemie-unterrichtsmaterial/`, `/` leitet dorthin weiter (`START`). Jeder Ort legt seinen
nginx-`location`-Block in `/etc/nginx/unterrichtsassistent.d/<pfad>.conf` ab; der Server bindet alle ein. Ein weiteres Fach auf
derselben VM: `PFAD=informatik-unterrichtsmaterial bash webserver-einrichten.sh <Repo-Adresse des Fachs>` (eigener Ordner
`/var/www/<PFAD>`, eigener Deploy-Key `deploy_key_<PFAD>`, eigener Timer `<PFAD>-aktualisieren`). Der Kursplaner
(`deploy/vm-vorbereiten.sh` im Repo `kursplaner`) legt `/kursplaner/` dazu. Reihenfolge: zuerst dieses Skript, dann der Kursplaner.
Ist ein Passwort eingerichtet (optional, `PASSWORT_BENUTZER`), gilt es für alle Orte; ohne gibt es keins.

## Seiten für Lernende auf der VM (22.12.2026)
Die interne Website enthält auch die Seiten, die Lernende öffentlich bekommen: Lernlandkarten und Klausurseiten (`lernende/`),
Kurzpfade der Ü-Blätter (`<code>/`) und AR-Modelle (`ar/`), verlinkt auf der Seite „Für Lernende“. nginx leitet `/<code>` und
`/ar/…` in den Ort `START` weiter und liefert USDZ mit dem Typ `model/vnd.usdz+zip`. Wurde die VM vor Kern 0.12.0 eingerichtet, das
Skript einmal erneut starten (neu herunterladen, gleicher Aufruf). Der Klausurzugang braucht PHP und Mailversand und fehlt hier.

## Prüfen
- Welcher Stand läuft? `http://<IP-der-VM>/chemie-unterrichtsmaterial/betrieb.json` (Commit, Bauzeit, Link zum GitHub-Lauf).
- Abholen von Hand: `systemctl start assistent-aktualisieren`; Protokoll:
  `journalctl -u assistent-aktualisieren -n 20`.
- Bau: Reiter *Actions* → „Website“ (Läufe des Runners stehen dort genauso). Schlägt ein Test fehl, bleibt `site` beim alten Stand.
  `betrieb.json` nennt den Branch, aus dem gebaut wurde.
- Ohne VM ansehen: `python3 tools/website.py`, dann `export/site/index.html` im Browser öffnen
  oder `python3 -m http.server -d export/site 8000`.
