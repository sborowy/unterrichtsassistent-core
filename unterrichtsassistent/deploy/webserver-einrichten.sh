#!/usr/bin/env bash
# Webserver für den Unterrichtsassistenten auf einer Debian-13-VM (oder einem LXC) einrichten.
# Die VM baut nichts: Sie holt alle 5 Minuten den fertigen Branch `site` von GitHub und
# liefert ihn mit nginx aus. Anleitung: docs/betrieb-server.md
#
# Aufruf (als root, beliebig oft wiederholbar):
#   bash webserver-einrichten.sh git@github.com:<besitzer>/<fach>-unterrichtsassistent.git
# Optional:
#   PASSWORT_BENUTZER=fachschaft bash webserver-einrichten.sh …   # Basic Auth (fragt das Passwort)
#   PRAEFIX=/tmp/probe TROCKEN=1 bash webserver-einrichten.sh …   # nur Dateien schreiben (Test)
#   PFAD=informatik-unterrichtsmaterial bash webserver-einrichten.sh git@github.com:<besitzer>/<informatik-repo>.git
#       # weiteres Fach auf derselben VM (eigener Pfad, eigener Ordner, eigener Schlüssel, eigener Timer)
set -euo pipefail

REPO="${1:?Aufruf: bash webserver-einrichten.sh git@github.com:<besitzer>/<repo>.git}"
P="${PRAEFIX:-}"                       # Test: alle Dateien unter diesem Ordner
TROCKEN="${TROCKEN:-}"                 # Test: kein apt, kein Benutzer, kein systemctl
NUTZER=assistent                       # Systembenutzer, dem die Website-Kopie gehört
HEIM="$P/var/lib/$NUTZER"
# Adresse auf der VM: http://<VM>/<PFAD>/ (Lehrkraft 07.12.2026). Standard: vm_pfad aus fach.yaml des Fach-Repos
# (UA_FACH bzw. Arbeitsverzeichnis), sonst chemie-unterrichtsmaterial (erste Einrichtung). Auf der VM ohne Klon: PFAD=… setzen.
FACH_YAML="${UA_FACH:-$(pwd)}/fach.yaml"
VM_PFAD=$( [ -f "$FACH_YAML" ] && sed -n 's/^vm_pfad:[[:space:]]*\([a-z0-9-]*\).*/\1/p' "$FACH_YAML" | head -1 || true)
PFAD="${PFAD:-${VM_PFAD:-chemie-unterrichtsmaterial}}"
if [ "$PFAD" = chemie-unterrichtsmaterial ]; then   # Chemie behält Ordner und Schlüssel der ersten Einrichtung
  WEB="$P/var/www/unterrichtsassistent"; SCHLUESSEL="$HEIM/.ssh/deploy_key"
else
  WEB="$P/var/www/$PFAD"; SCHLUESSEL="$HEIM/.ssh/deploy_key_$PFAD"
fi
DIENST="$PFAD-aktualisieren"            # systemd-Dienst und -Timer zum Abholen
HTPASSWD="$P/etc/nginx/unterrichtsassistent.htpasswd"
als() { if [ -n "$TROCKEN" ]; then "$@"; else runuser -u "$NUTZER" -- "$@"; fi; }

# 1. Pakete und Benutzer
if [ -z "$TROCKEN" ]; then
  apt-get update -q
  apt-get install -y -q nginx git openssh-client ${PASSWORT_BENUTZER:+apache2-utils}
  id "$NUTZER" >/dev/null 2>&1 || useradd --system --home-dir "$HEIM" --create-home --shell /usr/sbin/nologin "$NUTZER"
fi
mkdir -p "$HEIM/.ssh" "$(dirname "$WEB")"

# 2. Deploy-Key (nur Lesen) erzeugen und github.com als bekannten Rechner eintragen
if [ ! -f "$SCHLUESSEL" ]; then
  ssh-keygen -q -t ed25519 -N "" -C "unterrichtsassistent-vm" -f "$SCHLUESSEL"
fi
# Fingerabdruck laut GitHub-Dokumentation („GitHub's SSH key fingerprints“)
GITHUB_FP="SHA256:+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU"
if [[ "$REPO" == git@github.com:* ]] && ! grep -q "^github.com " "$HEIM/.ssh/known_hosts" 2>/dev/null; then
  zeile=$(ssh-keyscan -t ed25519 github.com 2>/dev/null)
  if [ "$(ssh-keygen -lf - <<<"$zeile" | awk '{print $2}')" != "$GITHUB_FP" ]; then
    echo "Der Schlüssel von github.com passt nicht zum bekannten Fingerabdruck. Abbruch."; exit 1
  fi
  echo "$zeile" >> "$HEIM/.ssh/known_hosts"
fi
[ -n "$TROCKEN" ] || chown -R "$NUTZER:" "$HEIM"
export GIT_SSH_COMMAND="ssh -i $SCHLUESSEL -o IdentitiesOnly=yes"

# 3. Zugriff prüfen; ohne eingetragenen Key hier anhalten
if ! als env GIT_SSH_COMMAND="$GIT_SSH_COMMAND" git ls-remote --exit-code "$REPO" site >/dev/null 2>&1; then
  echo
  echo "Kein Zugriff auf $REPO (Branch site)."
  echo "Diesen Schlüssel bei GitHub eintragen: Repository → Settings → Deploy keys → Add deploy key"
  echo "(Haken bei \"Allow write access\" NICHT setzen). Danach dieses Skript noch einmal starten."
  echo
  cat "$SCHLUESSEL.pub"
  exit 1
fi

# 4. Website-Kopie anlegen (nur der Branch site, nur der letzte Stand)
if [ ! -d "$WEB/.git" ]; then
  [ -n "$TROCKEN" ] || install -d -o "$NUTZER" "$WEB"
  als env GIT_SSH_COMMAND="$GIT_SSH_COMMAND" git clone -q --branch site --single-branch --depth 1 "$REPO" "$WEB"
fi
als git -C "$WEB" config core.sshCommand "$GIT_SSH_COMMAND"

# 5. Alle 5 Minuten abholen. reset statt pull: GitHub überschreibt den Branch site bei jedem Bau.
MIN_MB="${MIN_MB:-1024}"               # so viel muss frei sein: neuer Stand (~350 MB) plus Umpacken beim Aufräumen
mkdir -p "$P/usr/local/bin" "$P/etc/systemd/system"
cat > "$P/usr/local/bin/$DIENST" <<EOF
#!/bin/sh
# Holt den neuesten Stand des Branches site (eingerichtet von deploy/webserver-einrichten.sh).
set -e
cd "$WEB"
# Frühere Stände löschen: Jeder Bau ersetzt site durch einen neuen Commit; ohne das hier halten Reflog und Schonfrist sie wochenlang fest.
aufraeumen() { git reflog expire --expire=now --expire-unreachable=now --all; git gc -q --prune=now; }
frei() { df -Pm . | awk 'NR==2 {print \$4}'; }
if [ "\$(frei)" -lt $MIN_MB ]; then
  aufraeumen || true
  if [ "\$(frei)" -lt $MIN_MB ]; then
    echo "Zu wenig Speicherplatz: \$(frei) MB frei, nötig sind $MIN_MB MB. Die Website bleibt auf dem alten Stand." >&2
    exit 1
  fi
fi
alt=\$(git rev-parse HEAD)
git fetch -q --depth 1 origin site
git reset -q --hard origin/site
git clean -qfd
if [ "\$(git rev-parse HEAD)" != "\$alt" ]; then aufraeumen; fi
EOF
chmod 755 "$P/usr/local/bin/$DIENST"
cat > "$P/etc/systemd/system/$DIENST.service" <<EOF
[Unit]
Description=Unterrichtsassistent: Website von GitHub abholen
Wants=network-online.target
After=network-online.target

[Service]
Type=oneshot
User=$NUTZER
ExecStart=/usr/local/bin/$DIENST
EOF
cat > "$P/etc/systemd/system/$DIENST.timer" <<EOF
[Unit]
Description=Unterrichtsassistent alle 5 Minuten abholen

[Timer]
OnBootSec=1min
OnUnitActiveSec=5min

[Install]
WantedBy=timers.target
EOF

# 6. Optional: Passwortschutz (Basic Auth)
if [ -n "${PASSWORT_BENUTZER:-}" ]; then
  mkdir -p "$(dirname "$HTPASSWD")"
  neu=(); [ -f "$HTPASSWD" ] || neu=(-c)
  htpasswd "${neu[@]}" "$HTPASSWD" "$PASSWORT_BENUTZER"      # fragt das Passwort
  chown root:www-data "$HTPASSWD"; chmod 640 "$HTPASSWD"
fi
AUTH=""
if [ -f "$HTPASSWD" ]; then
  AUTH="auth_basic \"Unterrichtsassistent\"; auth_basic_user_file /etc/nginx/unterrichtsassistent.htpasswd;"
fi

# 7. nginx: ein Server für die VM (Port 80, Passwort für alle Orte), der /etc/nginx/unterrichtsassistent.d/*.conf einbindet.
#    Jedes Fach legt dort seinen Ort ab (dieses Skript: /<PFAD>/, nur statische Dateien, .git gesperrt, Typen für
#    svg/docx/zip/md); der Kursplaner (Repo kursplaner, deploy/vm-vorbereiten.sh) legt /kursplaner/ dazu.
#    Die Website nutzt nur relative Adressen und läuft deshalb unter jedem Pfad. / leitet auf START weiter.
START="${START:-chemie-unterrichtsmaterial}"
mkdir -p "$P/etc/nginx/sites-available" "$P/etc/nginx/sites-enabled" "$P/etc/nginx/unterrichtsassistent.d"
cat > "$P/etc/nginx/sites-available/unterrichtsassistent" <<EOF
# Eingerichtet von deploy/webserver-einrichten.sh (Repo $(basename "$REPO" .git)). Nicht von Hand ändern.
server {
    listen 80 default_server;
    listen [::]:80 default_server;
    server_name _;
    charset utf-8;
    $AUTH
    add_header X-Content-Type-Options nosniff;

    location = / { return 302 /$START/; }
    # Kurzpfade der Ü-Blätter (/sdkf) und AR-Modelle (/ar/…) wie auf der öffentlichen Domain, liegen unter START
    location ~ "^/([a-z]{4})/?\$" { return 302 /$START/\$1/; }
    location /ar/ { return 302 /$START\$request_uri; }
    include /etc/nginx/unterrichtsassistent.d/*.conf;
}
EOF
cat > "$P/etc/nginx/unterrichtsassistent.d/$PFAD.conf" <<EOF
# Eingerichtet von deploy/webserver-einrichten.sh (PFAD=$PFAD). Nicht von Hand ändern.
location = /$PFAD { return 301 /$PFAD/; }
location /$PFAD/ {
    alias ${WEB#$P}/;
    index index.html;
    include /etc/nginx/mime.types;           # svg, docx, zip, pdf, js, css …
    types { text/markdown md; model/vnd.usdz+zip usdz; }   # usdz: AR Quick Look (iPad, iPhone)
    add_header Cache-Control "no-cache";     # nach jedem Abholen sofort aktuell
    add_header X-Content-Type-Options nosniff;
    location ~ /\. { return 404; }          # .git und andere versteckte Dateien
    try_files \$uri \$uri/ =404;
}
EOF
ln -sf ../sites-available/unterrichtsassistent "$P/etc/nginx/sites-enabled/unterrichtsassistent"
rm -f "$P/etc/nginx/sites-enabled/default"

if [ -z "$TROCKEN" ]; then
  nginx -t
  systemctl reload nginx || systemctl restart nginx
  systemctl daemon-reload
  if [ -f /etc/systemd/system/assistent-aktualisieren.timer ]; then   # Name der ersten Einrichtung (bis 07.12.2026)
    systemctl disable --now assistent-aktualisieren.timer || true
    rm -f /etc/systemd/system/assistent-aktualisieren.{timer,service} /usr/local/bin/assistent-aktualisieren
    systemctl daemon-reload
  fi
  systemctl enable --now "$DIENST.timer"
  systemctl start "$DIENST.service"
fi

echo
echo "Fertig. Im Browser: http://$(hostname -I 2>/dev/null | awk '{print $1}')/$PFAD/"
echo "Ausgelieferter Stand: http://<adresse>/$PFAD/betrieb.json"
