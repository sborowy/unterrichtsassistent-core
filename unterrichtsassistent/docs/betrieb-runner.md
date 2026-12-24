# Betrieb: Prüfung und Bau auf einem eigenen Runner

Stand 20.12.2026. Ziel: Für ein privates Fach-Repo verbraucht nichts mehr automatisch GitHub-Actions-Minuten. Prüfung, Website-Bau
und Upload laufen auf einem **selbst gehosteten Runner** auf eigener Hardware (z. B. dem Debian-13-Container des Material-Agenten
oder einem eigenen Container auf demselben Proxmox). Laut GitHub-Abrechnungsdoku (*GitHub Actions billing*, „The following usage
remains free … Self-hosted runners“) sind selbst gehostete Runner kostenlos und zählen nicht gegen die Inklusivminuten. Eine
für März 2026 angekündigte Gebühr je Minute für selbst gehostete Runner (Changelog vom 16.12.2025) hat GitHub verschoben; vor
größeren Änderungen in der Doku nachsehen, ob sich das geändert hat.

## Ablauf mit Runner
| Was | Wann | Wo |
|---|---|---|
| Schnelle Prüfungen (`tests/pruefen.sh` im Fach-Repo) | vor jedem Push von Hand; Pflichtprüfung „bauen“ auf dem Sammel-PR | lokal bzw. Runner |
| Website bauen, testen, auf Branch `site` | bei jedem Push auf einen Sammel-Branch (`claude/sammel-*`) | nur Runner (ohne Runner gar nicht) |
| Webserver der VM holt `site` | alle 5 min (`betrieb-server.md`) | VM |
| Öffentliche Fassung hochladen (FTPS) | wöchentlich (Zeitplan) oder per Hand | GitHub, bis FTPS am Runner freigegeben ist (`RUNNER_UPLOAD`) |

So zeigt die VM-Website das Material, das am selben Tag in die Sammlung der Woche gekommen ist; die öffentliche Domain bekommt
neue Inhalte einmal pro Woche. `main` ändert sich nur mit dem wöchentlichen Sammel-PR.

Die Workflows wählen den Runner über die **Repo-Variable `RUNNER`** (*Settings → Secrets and variables → Actions → Variables*):
`runs-on: ${{ vars.RUNNER || 'ubuntu-24.04' }}`. Wert `vm` = Runner mit dem Label `vm`; leer = GitHub. Die Bau-Umgebung richtet
`.github/actions/umgebung` im Fach-Repo für beide Fälle ein (auf dem Runner: venv je `requirements.txt` unter `~/venvs/`,
Chromium unter `~/.cache/ms-playwright`, exportierte Blätter dauerhaft unter `~/zwischenspeicher/<repo>/export` statt
`actions/cache`). Workflows, die per FTPS hochladen, nehmen die eigene Variable **`RUNNER_UPLOAD`**: Sie bleibt leer (GitHub),
solange die Firewall des Containers FTPS sperrt (siehe „Netz“).

## Einrichten (einmal, als root im Container)
```bash
curl -fsSLO https://raw.githubusercontent.com/<besitzer>/unterrichtsassistent-core/main/unterrichtsassistent/deploy/runner-einrichten.sh
bash runner-einrichten.sh https://github.com/<besitzer>/<fach>-unterrichtsassistent
```
1. Der erste Lauf installiert Pandoc, Schriften, poppler, rsvg-convert, Python, Node.js, lftp, PHP, die Systembibliotheken von
   Chromium und das Runner-Programm (Release von `github.com/actions/runner`, Prüfsumme), legt den Benutzer `runner` an (kein
   sudo, Heimordner 700) und hält an.
2. GitHub: *Repository → Settings → Actions → Runners → New self-hosted runner*; aus der Zeile `./config.sh --url … --token …`
   nur den Token kopieren (gilt eine Stunde).
3. `TOKEN=<Token> bash runner-einrichten.sh https://github.com/<besitzer>/<fach>-unterrichtsassistent` registriert den Runner mit
   dem Label `vm` und startet ihn als systemd-Dienst. Unter *Settings → Actions → Runners* steht er dann als „Idle“.
4. Repo-Variable `RUNNER` = `vm` anlegen. Ab jetzt laufen die Jobs dort.

Platz und Leistung: Ein voller Neubau ohne Zwischenspeicher dauert auf 2 Kernen etwa eine Stunde, danach nur die geänderten
Blätter. Platzbedarf ~3 GB (Runner, Chromium, venv, Zwischenspeicher).

## Netz
Der Runner baut nur **ausgehende** HTTPS-Verbindungen auf (kein eingehender Port): `github.com`, `api.github.com`,
`*.actions.githubusercontent.com`, `codeload.github.com`, `objects.githubusercontent.com`, `pkg.actions.githubusercontent.com`,
`results-receiver.actions.githubusercontent.com`, `*.blob.core.windows.net` (Protokolle), dazu `pypi.org`,
`files.pythonhosted.org`, `registry.npmjs.org`, die Playwright-Downloads (`cdn.playwright.dev`, `playwright.download.prss.microsoft.com`)
und für den Upload der FTPS-Server des Webspace (Port 21 und passive Ports). Die Proxmox-Firewall aus `betrieb-agent.md` erlaubt
ausgehend HTTPS, also alles außer dem Upload. FTPS verschlüsselt auch den Steuerkanal, darum kann die Firewall die passiven
Datenports nicht selbst erkennen: Wer den Upload auf den Runner holen will, gibt ausgehend Port 21 und den passiven Portbereich
des Webspace-Anbieters frei (Anbieter-Doku) und setzt dann `RUNNER_UPLOAD` = `vm`. Sonst bleibt der wöchentliche Upload auf
GitHub (rund 3 bis 5 Stunden im Monat).

## Sicherheit
- Das Repo ist privat; Workflows laufen nur mit Code von Personen mit Schreibrecht. Für ein **öffentliches** Repo keinen selbst
  gehosteten Runner verwenden (fremde Pull Requests könnten Code auf dem Rechner ausführen).
- Der Runner bekommt während eines Laufs die Secrets des Workflows (z. B. FTP-Zugang). Er läuft als eigener Benutzer ohne sudo;
  andere Benutzer im Container (z. B. `agent`) können seinen Heimordner nicht lesen.
- Ein Job läuft nach dem anderen (ein Runner). Läuft er nicht, warten Jobs bis zu 24 Stunden und brechen dann ab; es werden
  keine GitHub-Minuten verbraucht.

## Prüfen und Pflege
- Dienst: `systemctl status 'actions.runner.*'`, Protokoll: `journalctl -u 'actions.runner.*' -n 50`.
- Das Runner-Programm aktualisiert sich selbst. Systempakete: `apt update && apt upgrade`.
- Zwischenspeicher leeren (erzwingt vollen Neubau): `rm -rf /home/runner/zwischenspeicher/<repo>`.
- Speicherplatz: Ein Lauf braucht rund 1 GB freien Platz, der Workflow prüft am Anfang auf 3 GB und bricht sonst gleich ab. Nachsehen:
  `df -h /`, dann `du -xh --max-depth=2 /home /srv /var /tmp | sort -h | tail -20`. Teilt sich der Runner den Container mit dem Agenten,
  belegen oft alte Worktrees des Agenten den meisten Platz.
- Abmelden: Token unter *Settings → Actions → Runners → <Runner> → Remove*, dann
  `ENTFERNEN=1 TOKEN=<Token> bash runner-einrichten.sh https://github.com/<besitzer>/<repo>`; Variable `RUNNER` löschen.
- Zurück auf GitHub-Runner: Variable `RUNNER` löschen (kostet wieder Minuten).
