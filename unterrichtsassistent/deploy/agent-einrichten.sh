#!/usr/bin/env bash
# Lokalen Material-Agenten (Claude Code) in einem unprivilegierten Debian-13-LXC einrichten.
# Der Agent liest das Unterrichtsmaterial (NAS, nur lesen, unter /srv/material), arbeitet in
# /srv/arbeit und pusht nur Abgeleitetes auf Branches material/*. Anleitung: docs/betrieb-agent.md
#
# Aufruf (als root, beliebig oft wiederholbar):
#   bash agent-einrichten.sh git@github.com:<besitzer>/<fach>-unterrichtsassistent.git
# Optional:
#   MIT_BROWSER=1 bash agent-einrichten.sh …    # zusätzlich Chromium (PDF-Export, Tests); ca. 500 MB
#   PRAEFIX=/tmp/probe TROCKEN=1 bash agent-einrichten.sh <repo>   # nur Dateien schreiben (Test)
set -euo pipefail

REPO="${1:?Aufruf: bash agent-einrichten.sh git@github.com:<besitzer>/<repo>.git}"
P="${PRAEFIX:-}"                       # Test: alle Dateien unter diesem Ordner
TROCKEN="${TROCKEN:-}"                 # Test: kein apt, kein Benutzer, kein runuser
NUTZER=agent
HEIM="$P/home/$NUTZER"
KLON="$HEIM/$(basename "$REPO" .git)"   # Klon des Fach-Repos, z. B. ~/chemie-unterrichtsassistent
ARBEIT="$P/srv/arbeit"
MATERIAL="$P/srv/material"
SCHLUESSEL="$HEIM/.ssh/id_ed25519"
als() { if [ -n "$TROCKEN" ]; then "$@"; else runuser -u "$NUTZER" -- "$@"; fi; }
warnung() { printf '\n\033[1;31mACHTUNG:\033[0m %s\n' "$*"; }

# 1. Pakete: Git, Python, Pandoc, poppler (pdftotext), rsvg-convert (SVG mit PNG-Ersatzbild in Word), LibreOffice ohne Oberfläche (.doc/.ppt
#    umwandeln), Schriften (Carlito/Caladea = maßgleich zu Calibri/Cambria), Node.js, tmux
if [ -z "$TROCKEN" ]; then
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -q
  apt-get install -y -q --no-install-recommends \
    git openssh-client ca-certificates curl gnupg tmux \
    python3 python3-venv python3-pip pandoc poppler-utils librsvg2-bin unzip \
    libreoffice-writer-nogui libreoffice-impress-nogui \
    fonts-liberation fonts-dejavu-core fonts-crosextra-carlito fonts-crosextra-caladea \
    nodejs npm

  # 2. Claude Code aus der signierten apt-Paketquelle von Anthropic (Kanal stable),
  #    laut https://code.claude.com/docs/en/setup („Install with Linux package managers“).
  #    Updates kommen mit apt (apt update && apt upgrade), nicht automatisch.
  FP_CLAUDE="31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE"
  if [ ! -f /etc/apt/sources.list.d/claude-code.list ]; then
    install -d -m 0755 /etc/apt/keyrings
    curl -fsSL https://downloads.claude.ai/keys/claude-code.asc -o /etc/apt/keyrings/claude-code.asc
    fp=$(gpg --show-keys --with-colons /etc/apt/keyrings/claude-code.asc | awk -F: '$1=="fpr"{print $10; exit}')
    if [ "$fp" != "$FP_CLAUDE" ]; then
      rm -f /etc/apt/keyrings/claude-code.asc
      echo "Der Signaturschlüssel für Claude Code passt nicht zum veröffentlichten Fingerabdruck. Abbruch."; exit 1
    fi
    echo "deb [signed-by=/etc/apt/keyrings/claude-code.asc] https://downloads.claude.ai/claude-code/apt/stable stable main" \
      > /etc/apt/sources.list.d/claude-code.list
    apt-get update -q
  fi
  apt-get install -y -q claude-code

  # 3. Benutzer ohne Sonderrechte (kein sudo); Claude läuft nur als dieser Benutzer
  id "$NUTZER" >/dev/null 2>&1 || useradd --create-home --shell /bin/bash "$NUTZER"
fi
mkdir -p "$HEIM/.ssh"
chmod 700 "$HEIM/.ssh"

# 4. Deploy-Key MIT Schreibrecht (der Agent pusht Branches material/*) und github.com festnageln
if [ ! -f "$SCHLUESSEL" ]; then
  ssh-keygen -q -t ed25519 -N "" -C "material-agent@$(hostname 2>/dev/null || echo ct)" -f "$SCHLUESSEL"
fi
GITHUB_FP="SHA256:+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU"   # GitHub-Doku „SSH key fingerprints“
if [[ "$REPO" == git@github.com:* ]] && ! grep -q "^github.com " "$HEIM/.ssh/known_hosts" 2>/dev/null; then
  zeile=$(ssh-keyscan -t ed25519 github.com 2>/dev/null)
  if [ "$(ssh-keygen -lf - <<<"$zeile" | awk '{print $2}')" != "$GITHUB_FP" ]; then
    echo "Der Schlüssel von github.com passt nicht zum bekannten Fingerabdruck. Abbruch."; exit 1
  fi
  echo "$zeile" >> "$HEIM/.ssh/known_hosts"
fi
cat > "$HEIM/.ssh/config" <<EOF
Host github.com
  IdentityFile ~/.ssh/id_ed25519
  IdentitiesOnly yes
  StrictHostKeyChecking yes
EOF
[ -n "$TROCKEN" ] || chown -R "$NUTZER:" "$HEIM"

# 5. Zugriff prüfen; ohne eingetragenen Key hier anhalten
if ! als git ls-remote --exit-code "$REPO" >/dev/null 2>&1; then
  echo
  echo "Noch kein Zugriff auf $REPO."
  echo "Diesen Schlüssel bei GitHub eintragen: Repository → Settings → Deploy keys → Add deploy key,"
  echo "Titel z. B. \"Material-Agent (Proxmox)\", Haken bei \"Allow write access\" SETZEN."
  echo "Warum Schreibrecht: Der Agent pusht seine Ergebnisse auf Branches material/<thema>."
  echo "Damit er main nicht ändern kann, auf GitHub die Regel für main einrichten (docs/betrieb-agent.md)."
  echo "Danach dieses Skript noch einmal starten."
  echo
  cat "$SCHLUESSEL.pub"
  exit 1
fi

# 6. Repo klonen; Git-Name für die Commits des Agenten
if [ ! -d "$KLON/.git" ]; then
  als git clone -q "$REPO" "$KLON"
fi
als git -C "$KLON" config user.name "Material-Agent"
als git -C "$KLON" config user.email "material-agent@localhost"
als git -C "$KLON" config push.default current
# Zusätzliche Sperre (die eigentliche Sperre ist die Regel auf GitHub): nur material/* pushen
cat > "$KLON/.git/hooks/pre-push" <<'EOF'
#!/bin/sh
# Eingerichtet von deploy/agent-einrichten.sh: Der Material-Agent pusht nur Branches material/*.
while read -r lokal _ ziel _; do
  case "$ziel" in
    refs/heads/material/*) ;;
    *) echo "Push nach $ziel abgelehnt: nur Branches material/<thema> (docs/material-agent.md)." >&2; exit 1 ;;
  esac
  [ "$lokal" = "(delete)" ] && { echo "Löschen von Branches ist dem Agenten nicht erlaubt." >&2; exit 1; }
done
exit 0
EOF
chmod 755 "$KLON/.git/hooks/pre-push"
[ -n "$TROCKEN" ] || chown "$NUTZER:" "$KLON/.git/hooks/pre-push"

# 7. Python-Umgebung mit den Paketen des Repos (feste Versionen aus requirements.txt)
if [ -z "$TROCKEN" ]; then
  [ -x "$HEIM/venv/bin/python" ] || als python3 -m venv "$HEIM/venv"
  als "$HEIM/venv/bin/pip" install -q -r "$KLON/requirements.txt"
  if [ -n "${MIT_BROWSER:-}" ]; then          # optional: Chromium für PDF-Export und Tests
    (cd "$KLON" && als npm ci --no-audit --no-fund && npx --yes playwright install-deps chromium \
      && als npx playwright install chromium) || warnung "Chromium nicht eingerichtet (nur für PDF/Tests nötig)."
  fi
fi
grep -q 'venv/bin/activate' "$HEIM/.bashrc" 2>/dev/null || cat >> "$HEIM/.bashrc" <<EOF
# Material-Agent (deploy/agent-einrichten.sh)
[ -f "\$HOME/venv/bin/activate" ] && . "\$HOME/venv/bin/activate"
cd "\$HOME/$(basename "$KLON")" 2>/dev/null || true
EOF

# 8. Arbeitsordner (Auszüge, Zwischenstände, Berichte) – kommt NIE ins Repo
mkdir -p "$ARBEIT"
chmod 750 "$ARBEIT"
[ -n "$TROCKEN" ] || chown "$NUTZER:" "$ARBEIT"

# 9. Materialordner prüfen: muss vorhanden, lesbar und schreibgeschützt sein
MAT_OK=""
if [ ! -d "$MATERIAL" ]; then
  warnung "${MATERIAL#"$P"} fehlt. Auf dem Proxmox-Host einhängen: pct set <id> -mp0 /mnt/<nas>/<ordner>,mp=/srv/material,ro=1"
elif ! als test -r "$MATERIAL" -a -x "$MATERIAL"; then
  warnung "${MATERIAL#"$P"} ist für $NUTZER nicht lesbar (Rechte bzw. uid-Zuordnung, siehe docs/betrieb-agent.md)."
elif als test -w "$MATERIAL" || ! findmnt -no OPTIONS --target "$MATERIAL" 2>/dev/null | grep -qE '(^|,)ro(,|$)'; then
  warnung "${MATERIAL#"$P"} ist NICHT schreibgeschützt eingehängt. Bitte mit ro=1 einhängen, bevor der Agent startet!"
else
  MAT_OK=1
fi

echo
echo "Fertig eingerichtet."
echo "  Repo:          ${KLON#"$P"}"
echo "  Arbeitsordner: ${ARBEIT#"$P"} (nie ins Repo)"
echo "  Material:      ${MATERIAL#"$P"} $([ -n "$MAT_OK" ] && echo '(nur lesen: ok)' || echo '(siehe Warnung oben)')"
echo
echo "Nächste Schritte:"
echo "  1. Auf GitHub die Regel für main einrichten (docs/betrieb-agent.md, Abschnitt GitHub)."
echo "  2. Als agent anmelden:   su - agent      (oder: ssh agent@<IP>, Schlüssel vorher hinterlegen)"
echo "  3. In tmux starten:      tmux new -s agent   und dann   claude"
echo "     Beim ersten Start den angezeigten Link im Browser öffnen und mit deinem Claude-Konto anmelden."
echo "  4. Auftrag einfügen:     docs/agent-auftraege/pilot-q07-fette.md"
echo "  Beenden: /exit (Sitzung), /logout (Zugang entfernen); tmux verlassen ohne Beenden: Strg+B, dann D."
