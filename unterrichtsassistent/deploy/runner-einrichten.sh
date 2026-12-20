#!/usr/bin/env bash
# Selbst gehosteten GitHub-Actions-Runner für ein Fach-Repo in einem Debian-13-Container (LXC) oder einer VM einrichten.
# Zweck: Prüfung, Website-Bau und Upload laufen auf eigener Hardware statt auf GitHub (selbst gehostete Runner kosten keine
# Actions-Minuten). Anleitung: docs/betrieb-runner.md
#
# Aufruf (als root, beliebig oft wiederholbar):
#   bash runner-einrichten.sh https://github.com/<besitzer>/<fach>-unterrichtsassistent
#     → installiert Pakete, Benutzer `runner` und das Runner-Programm; ohne TOKEN hält es danach an.
#   TOKEN=<Registrierungs-Token> bash runner-einrichten.sh https://github.com/<besitzer>/<fach>-unterrichtsassistent
#     → registriert den Runner (Label `vm`) und startet ihn als Dienst.
# Der Token kommt aus GitHub: Repository → Settings → Actions → Runners → New self-hosted runner (Zeile `--token …`);
# er gilt eine Stunde und wird nicht gespeichert.
# Optional:
#   LABEL=vm              Label, auf das die Workflows zielen (Repo-Variable RUNNER = dieses Label)
#   RUNNER_VERSION=2.339.1  Version des Runner-Programms (danach aktualisiert es sich selbst)
#   PLAYWRIGHT=1.63.0     Playwright-Version für die Systembibliotheken von Chromium (wie package.json des Fach-Repos)
#   ENTFERNEN=1 TOKEN=<Entfernen-Token> bash runner-einrichten.sh <repo>   Runner abmelden und Dienst entfernen
# Mehrere Fach-Repos: Skript je Repo einmal aufrufen; jedes bekommt einen eigenen Ordner ~runner/<repo>/ und eigenen Dienst.
set -euo pipefail

REPO_URL="${1:?Aufruf: bash runner-einrichten.sh https://github.com/<besitzer>/<repo>}"
REPO_URL="${REPO_URL%.git}"
case "$REPO_URL" in https://github.com/*/*) ;; *) echo "Repo als https://github.com/<besitzer>/<repo> angeben"; exit 1;; esac
REPO="$(basename "$REPO_URL")"
NUTZER=runner
HEIM=/home/$NUTZER
ORDNER="$HEIM/$REPO"
LABEL="${LABEL:-vm}"
RUNNER_VERSION="${RUNNER_VERSION:-2.339.1}"
# Prüfsumme von actions-runner-linux-x64-2.339.1.tar.gz (selbst berechnet am 20.12.2026 nach Download von github.com);
# bei anderer Version: RUNNER_SHA256=<Prüfsumme aus den Release-Hinweisen> mitgeben.
RUNNER_SHA256="${RUNNER_SHA256:-$([ "$RUNNER_VERSION" = 2.339.1 ] && echo 54f810059f43463d2caf9d57fec2fc04fab8f57fd207c6d77be57ff7f07ba11f)}"
PLAYWRIGHT="${PLAYWRIGHT:-1.63.0}"
als() { runuser -u "$NUTZER" -- "$@"; }
[ "$(id -u)" = 0 ] || { echo "Bitte als root starten."; exit 1; }

if [ -n "${ENTFERNEN:-}" ]; then
  [ -n "${TOKEN:-}" ] || { echo "ENTFERNEN braucht TOKEN (Settings → Actions → Runners → Runner → Remove)."; exit 1; }
  cd "$ORDNER"
  ./svc.sh stop || true
  ./svc.sh uninstall || true
  als ./config.sh remove --token "$TOKEN"
  echo "Runner für $REPO abgemeldet."
  exit 0
fi

# 1. Pakete wie auf dem GitHub-Runner (.github/actions/umgebung des Fach-Repos): Pandoc, Schriften, poppler, rsvg-convert,
#    Python mit venv, Node.js, lftp (Upload per FTPS), PHP (Tests des Klausurzugangs), openssl, jq
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -y -q --no-install-recommends \
  git ca-certificates curl jq openssl unzip rsync \
  python3 python3-venv python3-pip pandoc poppler-utils librsvg2-bin \
  fonts-liberation fonts-dejavu-core fonts-crosextra-carlito fonts-crosextra-caladea \
  nodejs npm lftp php-cli php-sqlite3

# 2. Benutzer ohne Sonderrechte (kein sudo); Heimordner nur für ihn lesbar (Secrets der Workflows liegen während des Laufs dort)
id "$NUTZER" >/dev/null 2>&1 || useradd --create-home --shell /bin/bash "$NUTZER"
chmod 700 "$HEIM"

# 3. Systembibliotheken für Chromium (Playwright); den Browser selbst lädt der erste Lauf nach ~/.cache/ms-playwright
npx --yes "playwright@$PLAYWRIGHT" install-deps chromium

# 4. Runner-Programm (offizielles Release von github.com/actions/runner, Prüfsumme)
if [ ! -x "$ORDNER/config.sh" ]; then
  [ -n "$RUNNER_SHA256" ] || { echo "Für Version $RUNNER_VERSION RUNNER_SHA256 angeben."; exit 1; }
  datei="actions-runner-linux-x64-$RUNNER_VERSION.tar.gz"
  als mkdir -p "$ORDNER"
  als curl -fsSL -o "$ORDNER/$datei" "https://github.com/actions/runner/releases/download/v$RUNNER_VERSION/$datei"
  if ! echo "$RUNNER_SHA256  $ORDNER/$datei" | sha256sum -c --quiet; then
    rm -f "$ORDNER/$datei"; echo "Prüfsumme des Runner-Programms passt nicht. Abbruch."; exit 1
  fi
  als tar -xzf "$ORDNER/$datei" -C "$ORDNER"
  rm -f "$ORDNER/$datei"
  "$ORDNER/bin/installdependencies.sh"
fi

# 5. Registrieren und als Dienst starten
if [ -f "$ORDNER/.runner" ]; then
  echo "Runner für $REPO ist schon registriert."
elif [ -z "${TOKEN:-}" ]; then
  cat <<EOF

Pakete und Runner-Programm sind installiert. Jetzt registrieren:
  1. GitHub: $REPO_URL/settings/actions/runners/new  → Token aus der Zeile „./config.sh --url … --token …“ kopieren
  2. TOKEN=<Token> bash $0 $REPO_URL
EOF
  exit 0
else
  (cd "$ORDNER" && als ./config.sh --unattended --url "$REPO_URL" --token "$TOKEN" \
     --name "$(hostname)-$REPO" --labels "$LABEL" --work _work --replace)
fi
cd "$ORDNER"
[ -f .service ] || ./svc.sh install "$NUTZER"
./svc.sh start || true
./svc.sh status | head -5 || true
cat <<EOF

Fertig. Letzter Schritt auf GitHub: $REPO_URL/settings/variables/actions → New repository variable
  Name: RUNNER   Wert: $LABEL
Danach laufen die Workflows auf diesem Rechner (keine GitHub-Minuten). Ohne die Variable laufen sie wie bisher auf GitHub.
EOF
