# Betrieb: lokaler Material-Agent (LXC auf Proxmox)

Dein Unterrichtsmaterial (Word, PowerPoint, Videos, Bilder) bleibt auf dem NAS. Ein lokaler
Agent (Claude Code) läuft in einem eigenen Container, liest das Material **nur**, wertet es aus und
schreibt **Abgeleitetes** (Herkunftsverzeichnis, Analyseberichte, Stilleitfaden, Arbeitsblätter
in Markdown) auf eigene Branches `material/<thema>`. Die Cloud-Sitzung prüft, ordnet ein, baut und
testet; du entscheidest, was nach `main` kommt. Regeln für den Agenten: `docs/material-agent.md`.

## Container anlegen (Proxmox)
- CT-Vorlage Debian 13, **unprivilegiert** (Haken „Unprivileged container“), 2 Kerne, 4 GB RAM,
  16 GB Platte, Netz mit Haken „Firewall“. Kein Nesting, kein Docker nötig.
- NAS-Ordner **auf dem Proxmox-Host** einhängen und schreibgeschützt durchreichen. Beispiel SMB:
  ```bash
  # /etc/fstab auf dem Host (eigener NAS-Benutzer mit nur Leserecht ist am sichersten)
  //nas/schule/Unterrichtsmaterial /mnt/nas-material cifs ro,credentials=/root/.nas-zugang,uid=101000,gid=101000,file_mode=0444,dir_mode=0555,iocharset=utf8 0 0
  mount /mnt/nas-material
  pct set <id> -mp0 /mnt/nas-material,mp=/srv/material,ro=1
  ```
  uid-Zuordnung: Im unprivilegierten Container ist Benutzer 1000 (`agent`) auf dem Host 101000.
  Deshalb `uid=101000` (oder Dateien für alle lesbar); sonst sieht der Agent nur „nobody“ und
  darf nichts lesen.

## Firewall (Proxmox → CT → Firewall)
Proxmox filtert nach IP-Adressen, nicht nach Namen. Daher: Heimnetz sperren, Internet nur über
SSH/HTTP/HTTPS. Firewall auch unter *Datacenter → Firewall → Options* einschalten (Web-Oberfläche
und SSH des Hosts aus dem Heimnetz bleiben erreichbar; vorher prüfen).
```text
# /etc/pve/firewall/<id>.fw
[OPTIONS]
enable: 1
policy_in: DROP
policy_out: DROP

[RULES]
IN SSH(ACCEPT) -source <IP-deines-Rechners>
OUT DNS(ACCEPT) -dest <IP-deines-Routers>
OUT REJECT -dest 10.0.0.0/8
OUT REJECT -dest 172.16.0.0/12
OUT REJECT -dest 192.168.0.0/16
OUT SSH(ACCEPT)
OUT HTTPS(ACCEPT)
OUT HTTP(ACCEPT)
```
Gebraucht werden: `github.com` (SSH, HTTPS), `claude.ai`, `api.anthropic.com`,
`downloads.claude.ai`, Debian-Spiegel, `pypi.org`/`files.pythonhosted.org` (Python-Pakete).
Das NAS braucht der Container nicht: Es ist über den Host eingehängt.

## Einrichten (einmal, als root im Container)
```bash
apt-get update && apt-get install -y curl
curl -fsSLO https://raw.githubusercontent.com/sborowy/unterrichtsassistent-core/main/unterrichtsassistent/deploy/agent-einrichten.sh
bash agent-einrichten.sh git@github.com:<besitzer>/chemie-unterrichtsassistent.git
```
1. Erster Lauf: installiert Git, Python, Pandoc, poppler, `librsvg2-bin` (`rsvg-convert`), `unzip`, LibreOffice ohne
   Oberfläche, Schriften, Node.js, tmux und Claude Code (signierte apt-Quelle von Anthropic), legt `agent` an und zeigt
   einen Schlüssel `ssh-ed25519 …`.
2. GitHub: *Settings → Deploy keys → Add deploy key*, **„Allow write access“ zunächst NICHT ankreuzen**
   (Schutzregel für `main` greift erst mit GitHub Pro/Team, siehe unten; solange arbeitet der Agent
   lokal, Pilot-Auftrag im Modus „kein Push“). Später auf Schreibzugriff umstellen (Schlüssel neu
   eintragen). Danach das Skript noch einmal starten: Es klont das Repo nach
   `/home/agent/chemie-unterrichtsassistent`, legt `/srv/arbeit` an und prüft `/srv/material`
   (Warnung, wenn es fehlt oder beschreibbar ist).

### Fehlende Programme nachinstallieren (Stand 06.12.2026)
Die Prüfungen und Exporte brauchen `rsvg-convert` (Paket `librsvg2-bin`: SVG → PNG für die docx-Fassung) und `unzip` (Prüfung der
docx-Dateien). In der VM fehlten beide (Nachtläufe 05./06.12.: alle Läufe arbeiteten mit Ersatzprogrammen im Scratchpad, die sich
gegenseitig überschrieben). Einmal als root im Container:
```bash
apt-get update && apt-get install -y librsvg2-bin unzip
rsvg-convert --version && unzip -v | head -1      # Kontrolle
```
Neue Container bekommen beide Pakete über `deploy/agent-einrichten.sh`.

## GitHub: main schützen
Achtung: Auf **privaten** Repos setzt GitHub Schutzregeln nur mit Pro, Team oder Enterprise durch;
mit Free zeigt GitHub einen Hinweis und die Regel wirkt nicht. Nach dem Anlegen immer testen:
`git commit --allow-empty -m Test && git push origin HEAD:main` muss vom Container aus abgelehnt
werden, erst dann Schreibzugriff vergeben.

Der Schlüssel darf schreiben; deshalb muss `main` geschützt sein. *Settings → Rules → Rulesets →
New branch ruleset*: Name „main schützen“, Enforcement *Active*, Target *Default branch*, Regeln
*Restrict updates*, *Restrict deletions*, *Block force pushes*; Bypass list: *Repository admin*
(du). Der Deploy-Key steht nicht auf der Liste, also kann der Agent `main` nicht ändern.
Im Container sperrt zusätzlich ein `pre-push`-Hook alles außer `material/*` (auch Tags, Löschen).
Branch `site`: siehe offene Frage in `docs/arbeitsstand.md`.

## Claude starten, steuern, beenden
```bash
ssh agent@<IP>             # vom eigenen Rechner (Schlüssel hinterlegt); auf dem Host als root: su - agent
tmux new -A -s agent       # läuft weiter, wenn du die Verbindung trennst
claude                     # im Repo-Ordner; erster Start: Link im Browser öffnen, anmelden
```
- Auftrag: Inhalt von `docs/agent-auftraege/pilot-q07-fette.md` einfügen.
- Mehrere Läufe nacheinander oder parallel (Nachtauftrag): Verteiler nach `docs/agent-auftraege/vorlage-verteiler.md`
  (je Lauf eigener Worktree und eigener Arbeitsordner, Warteschlange, Fortsetzen nach Abbruch).
- Unbeaufsichtigt: tmux verlassen mit Strg+B, dann D; zurück mit `tmux attach -t agent`.
- Vom Handy/Browser: in Claude `/remote-control` eingeben (oder `claude remote-control` statt
  `claude`) und die Sitzung in der Claude-App bzw. auf claude.ai/code öffnen.
- Beenden: `/exit`. Zugang ganz entfernen: `/logout`. Notfall: `tmux kill-session -t agent`.
- Updates: `apt update && apt upgrade` (als root), dann Skript erneut starten (Python-Pakete).

## Was ist Zustand, was muss gesichert werden?
Nichts Wichtiges. Wertvoll ist nur, was im Repo (GitHub) oder auf dem NAS liegt. `/srv/arbeit`
enthält Auszüge und Zwischenstände, die sich jederzeit neu erzeugen lassen. Geht der Container
verloren: neu anlegen, Skript starten, neuen Deploy-Key eintragen (alten auf GitHub löschen).
