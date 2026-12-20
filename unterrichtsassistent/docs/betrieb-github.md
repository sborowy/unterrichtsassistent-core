# Betrieb: Branch-Regeln auf GitHub (Rulesets)

Vorschlag vom 23.11.2026, nachdem die Lehrkraft die GitHub-Education-Lizenz hat (Rulesets auch für private
Repositories). Die Regeln stellt die Lehrkraft selbst in GitHub ein (*Settings → Rules → Rulesets*); die
Werte stehen unten, damit nichts geraten werden muss. Der Workflow `.github/workflows/site.yml` ist dafür schon
vorbereitet: Er läuft jetzt auch bei Pull Requests nach `main` (**nicht** veröffentlichen). Seit 10.12.2026 (Lehrkraft:
GitHub-Minuten sparen) laufen auf Pull Requests nur die schnellen Prüfungen ohne Website-Bau (etwa 5 min); Website-Bau und
-Tests laufen vor dem Push lokal und nach dem Merge auf `main` (mit Zwischenspeicher). Merges werden gesammelt: ein
Sammel-PR am Tag statt vieler einzelner PRs. Seit 11.12.2026 laufen Website-Bau, Veröffentlichung (`site`) und Upload
(„Unterrichtsmaterial“) nur noch einmal pro Woche, sonntags 18 Uhr MEZ, oder per Hand (*Run workflow*).
Seit 20.12.2026 (Budget, nichts soll automatisch Minuten verbrauchen): ein Sammel-PR pro **Woche**; die Pflichtprüfung „bauen“
und der Website-Bau laufen auf dem selbst gehosteten Runner (Repo-Variable `RUNNER`, `betrieb-runner.md`), die Liste der schnellen
Prüfungen steht im Fach-Repo in `tests/pruefen.sh` (lokal vor dem Push aufrufen). Der Job heißt weiter „bauen“, das Ruleset bleibt
unverändert.

## Reihenfolge
1. Die Änderung am Workflow (PR-Trigger) auf `main` bringen.
2. Einen beliebigen PR anlegen, damit die Prüfung **„bauen“** einmal gelaufen ist. Erst dann lässt sie sich in
   einem Ruleset als „Required status check“ auswählen.
3. Rulesets anlegen (siehe unten), Wirkung prüfen (letzter Abschnitt).

## Ruleset 1: `main` schützen
*Settings → Rules → Rulesets → New branch ruleset*: Name „main schützen“, **Enforcement: Active**,
Target branches: *Include default branch*.
- **Restrict deletions:** an.
- **Block force pushes:** an.
- **Require a pull request before merging:** an; *Required approvals:* **0** (die Lehrkraft arbeitet allein,
  eine Pflichtfreigabe wäre nur mit zweitem Konto erfüllbar). Alles andere in diesem Block aus.
- **Require status checks to pass:** an; Check **„bauen“** hinzufügen (der Job des Workflows „Website“).
  *Require branches to be up to date before merging:* aus (sonst muss nach jedem anderen Merge neu gebaut
  werden; die Prüfung nach dem Merge läuft ohnehin auf `main`).
- **Require linear history:** aus (die Historie besteht aus Merge-Commits „Merge pull request #…“).
- **Bypass list:** leer. Die Regel gilt auch für die Lehrkraft; im Notfall das Ruleset kurz auf *Disabled*
  stellen und danach wieder auf *Active*.

## Ruleset 2: `site` (nur der Workflow schreibt)
Name „site“, Enforcement *Active*, Target: Include by pattern `site`.
- **Restrict deletions:** an.
- **Block force pushes:** **aus lassen.** Der Workflow schreibt den Branch bei jedem Bau neu (`git push --force`,
  ohne Verlauf; die VM holt mit `git fetch --depth 1` und `git reset --hard`).
- Wer nicht Workflow ist, soll nicht auf `site` schreiben: *Restrict updates* nur einschalten, wenn sich
  **GitHub Actions** in der Bypass list auswählen lässt (nicht von der Sitzung aus geprüft). Sonst weglassen;
  die Lehrkraft pusht dort ohnehin nie (`CLAUDE.md`: „nie `main`/`site`“).
- Der Deploy Key der VM bleibt **ohne Schreibrecht** (`docs/betrieb-server.md`).

## Ruleset 3: `material/*` (Arbeitsbranches des lokalen Agenten)
Name „material“, Enforcement *Active*, Target: Include by pattern `material/*`.
- **Block force pushes:** an. **Restrict deletions:** an (der Agent liefert bisher Patches als ZIP; wenn er
  pusht, dann nur neue Commits, nie Umschreiben).
- Keine Pflicht für einen PR auf diesen Branches; gemergt wird nach `main` ohnehin nur per PR (Ruleset 1).

## Ohne Regeln
`feature/*`, `agent/*`, `docs/*`, `auftrag/*`: frei (Arbeitsbranches der Sitzungen). Kein Merge nach `main` ohne PR.

## Weitere Einstellungen (Settings → General)
- **Automatically delete head branches:** an (alte Branches verschwinden nach dem Merge).
- **Pull Requests:** *Allow merge commits* an; *Allow squash merging* und *Allow rebase merging* aus, damit
  die Historie wie bisher aussieht.
- **Allow auto-merge:** optional an (dann kann ein PR nach grünem Lauf selbst mergen).
- **Settings → Actions → General → Workflow permissions:** *Read repository contents* als Standard; der Workflow
  verlangt `contents: write` selbst (nur zum Schreiben von `site`). *Allow GitHub Actions to create and approve
  pull requests:* aus.

## Prüfen, ob es wirkt
1. Direkter Push auf `main` (z. B. Testbranch `git push origin HEAD:main`) wird abgelehnt.
2. Ein PR zeigt unten „bauen“ als Pflicht; der Merge-Knopf ist erst nach grünem Lauf aktiv (etwa 10 bis 15 Minuten).
3. Nach dem Merge läuft der Workflow auf `main` und aktualisiert `site` wie bisher (Link in `betrieb.json`).
4. Bei einem PR läuft **keine** Veröffentlichung: Der Schritt „Auf Branch site veröffentlichen“ wird übersprungen.

## Folgen für die Arbeit mit der KI-Sitzung
- Fehler zeigt jetzt schon der PR (rotes „bauen“); die Sitzung sieht das Ergebnis und kann es beheben, ohne dass
  `main` kaputt geht.
- PRs legt die Sitzung weiter nur auf Wunsch an. Gemergt wird nur durch die Lehrkraft.
- Neue Prüfungen gehören in `tests/pruefen.sh` des Fach-Repos (der Schritt „Prüfungen ohne Website“ ruft das Skript auf),
  sonst erscheinen sie nicht in der Pflichtprüfung.
- Läuft kein Runner (Variable `RUNNER` gesetzt, Dienst aus), wartet die Pflichtprüfung bis zu 24 Stunden. Dann den Runner starten
  oder die Variable kurz löschen (Prüfung läuft auf GitHub, ~10 min).
