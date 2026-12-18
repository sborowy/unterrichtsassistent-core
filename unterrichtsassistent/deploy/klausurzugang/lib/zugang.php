<?php
// Klausurzugang nur für Lehrkräfte (Konzept: docs/klausurzugang.md). Liegt auf dem Webspace in ~/klausurzugang/lib/,
// außerhalb von public_html. Ablauf: anfordern.php (Schulnummer + Klausur) → Mail an die Lehrkraft mit Freigabe-Link →
// freigabe.php (Freigeben/Ablehnen) → Mail mit Download-Link an <Schulnummer>@schule.nrw.de → laden.php liefert das Paket
// aus ~/klausurzugang/dateien/. Links: 32 Zufallsbytes, gespeichert wird nur der SHA-256-Hash. GET verbraucht nie etwas
// (Link-Scanner der Mailserver), erst der Knopf (POST). Keine IP im Protokoll; fürs Rate-Limit nur ein HMAC mit täglich
// wechselndem Datum, nach 24 Stunden gelöscht.
declare(strict_types=1);

const KZ_STATUS_OFFEN = 'offen';
const KZ_STATUS_FREI = 'freigegeben';
const KZ_STATUS_ABGELEHNT = 'abgelehnt';
const KZ_STATUS_VERFALLEN = 'verfallen';

// ---------------------------------------------------------------- Grundlagen

function kz_json(string $pfad): array {
  $roh = @file_get_contents($pfad);
  $d = $roh === false ? null : json_decode($roh, true);
  return is_array($d) ? $d : [];
}

function kz_kontext(string $privat): array {
  static $k = null;
  if ($k !== null) return $k;
  $einst = kz_json($privat . '/einstellungen.json');
  if (!$einst) kz_fehlerseite(503, 'Der Klausurzugang ist gerade nicht eingerichtet.');
  @mkdir($privat . '/daten', 0700, true);
  $k = [
    'privat' => $privat,
    'einst' => $einst,
    'index' => kz_json($privat . '/index.json'),
    'db' => kz_db($privat . '/daten/zugang.sqlite'),
    'jetzt' => time(),
  ];
  kz_aufraeumen($k);
  return $k;
}

function kz_db(string $pfad): PDO {
  $db = new PDO('sqlite:' . $pfad, null, null, [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION]);
  $db->exec('PRAGMA busy_timeout = 5000');
  $db->exec('CREATE TABLE IF NOT EXISTS anfragen (
      id INTEGER PRIMARY KEY, schulnummer TEXT NOT NULL, klausur TEXT NOT NULL, erstellt INTEGER NOT NULL,
      status TEXT NOT NULL, freigabe_hash TEXT, entschieden INTEGER, laden_hash TEXT, gueltig_bis INTEGER,
      downloads INTEGER NOT NULL DEFAULT 0)');
  $db->exec('CREATE TABLE IF NOT EXISTS ereignisse (art TEXT NOT NULL, schluessel TEXT NOT NULL, zeit INTEGER NOT NULL)');
  $db->exec('CREATE INDEX IF NOT EXISTS ereignisse_i ON ereignisse (art, schluessel, zeit)');
  return $db;
}

function kz_aufraeumen(array $k): void {
  $j = $k['jetzt']; $e = $k['einst'];
  $k['db']->prepare('DELETE FROM ereignisse WHERE zeit < ?')->execute([$j - 86400]);
  $k['db']->prepare('UPDATE anfragen SET status = ?, freigabe_hash = NULL WHERE status = ? AND erstellt < ?')
    ->execute([KZ_STATUS_VERFALLEN, KZ_STATUS_OFFEN, $j - 86400 * (int)$e['anfrage_tage']]);
  $k['db']->prepare('UPDATE anfragen SET laden_hash = NULL WHERE laden_hash IS NOT NULL AND gueltig_bis < ?')->execute([$j]);
  $k['db']->prepare('DELETE FROM anfragen WHERE erstellt < ?')->execute([$j - 86400 * 31 * (int)$e['protokoll_monate']]);
}

function kz_token(): array {
  $t = rtrim(strtr(base64_encode(random_bytes(32)), '+/', '-_'), '=');
  return [$t, hash('sha256', $t)];
}

function kz_hash_aus_anfrage(string $feld): ?string {
  $t = (string)($_POST[$feld] ?? $_GET[$feld] ?? '');
  return preg_match('/^[A-Za-z0-9_-]{43}$/', $t) ? hash('sha256', $t) : null;
}

function kz_ip_schluessel(array $k): string {
  $datei = $k['privat'] . '/daten/ip-schluessel';
  $s = @file_get_contents($datei);
  if ($s === false || strlen($s) !== 64) {
    $s = bin2hex(random_bytes(32));
    @file_put_contents($datei, $s, LOCK_EX);
    @chmod($datei, 0600);
  }
  return hash_hmac('sha256', ($_SERVER['REMOTE_ADDR'] ?? '') . '|' . gmdate('Y-m-d', $k['jetzt']), $s);
}

function kz_zaehle(array $k, string $art, string $schluessel, array $grenze): bool {
  [$anzahl, $stunden] = $grenze;
  $st = $k['db']->prepare('SELECT COUNT(*) FROM ereignisse WHERE art = ? AND schluessel = ? AND zeit >= ?');
  $st->execute([$art, $schluessel, $k['jetzt'] - 3600 * (int)$stunden]);
  return (int)$st->fetchColumn() < (int)$anzahl;
}

function kz_merke(array $k, string $art, string $schluessel): void {
  $k['db']->prepare('INSERT INTO ereignisse (art, schluessel, zeit) VALUES (?, ?, ?)')->execute([$art, $schluessel, $k['jetzt']]);
}

function kz_schulen(array $k): array {
  return kz_json($k['privat'] . '/schulnummern.json');
}

// Klausuren einer Anfrage (JSON-Liste in der Spalte klausur), nur die noch im Katalog stehen.
function kz_klausuren(array $k, string $spalte): array {
  $ids = json_decode($spalte, true);
  if (!is_array($ids)) $ids = [$spalte];
  return array_values(array_filter($ids, fn($id) => is_string($id) && isset($k['index'][$id])));
}

function kz_titel(array $k, array $ids): array {
  return array_map(fn($id) => (string)$k['index'][$id]['titel'], $ids);
}

function kz_url(array $k, string $skript, string $token): string {
  return rtrim($k['einst']['adresse'], '/') . '/' . $k['einst']['ordner'] . '/' . $skript . '?t=' . $token;
}

function kz_datum(int $t): string {
  $d = new DateTime('@' . $t);
  $d->setTimezone(new DateTimeZone('Europe/Berlin'));
  return $d->format('d.m.Y, H:i') . ' Uhr';
}

// ---------------------------------------------------------------- Mail

// Fachname aus einstellungen.json (tools/klausurzugang.py aus fach.yaml)
function kz_fach(array $k): string {
  return trim((string)($k['einst']['fach'] ?? ''));
}

function kz_mail(array $k, string $an, string $betreff, string $text): bool {
  $absender = $k['einst']['absender'];
  if (getenv('KLAUSURZUGANG_MAIL_DATEI')) {      // Tests: Mail als Datei statt Versand
    $ordner = $k['privat'] . '/daten/mails';
    @mkdir($ordner, 0700, true);
    $n = count(glob($ordner . '/*.txt') ?: []) + 1;
    return file_put_contents(sprintf('%s/%03d.txt', $ordner, $n), "An: $an\nBetreff: $betreff\n\n$text") !== false;
  }
  $kopf = implode("\r\n", [
    'From: Klausurzugang ' . kz_fach($k) . ' <' . $absender . '>',
    'Reply-To: ' . $k['einst']['freigabe_an'],
    'MIME-Version: 1.0',
    'Content-Type: text/plain; charset=UTF-8',
    'Content-Transfer-Encoding: 8bit',
    'Auto-Submitted: auto-generated',
  ]);
  return mail($an, mb_encode_mimeheader($betreff, 'UTF-8', 'Q'), str_replace("\n", "\r\n", $text), $kopf, '-f' . $absender);
}

// ---------------------------------------------------------------- Seiten

function kz_kopfzeilen(): void {
  header('Content-Type: text/html; charset=utf-8');
  header('Cache-Control: no-store');
  header('X-Robots-Tag: noindex');
  header('Referrer-Policy: no-referrer');
  header('X-Frame-Options: DENY');
  header("Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'");
}

function kz_h(string $s): string {
  return htmlspecialchars($s, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
}

function kz_seite(string $titel, string $inhalt, int $code = 200): never {
  http_response_code($code);
  kz_kopfzeilen();
  echo '<!DOCTYPE html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
    . '<title>' . kz_h($titel) . '</title><style>body{font-family:system-ui,sans-serif;max-width:40rem;margin:2rem auto;padding:0 1rem;'
    . 'line-height:1.45;color:#1d2430}button{font:inherit;padding:.4rem 1rem;margin:.3rem .5rem .3rem 0}</style></head><body>'
    . '<h1>' . kz_h($titel) . '</h1>' . $inhalt . '<p><a href="./">Zurück zum Katalog</a></p></body></html>';
  exit;
}

function kz_fehlerseite(int $code, string $text): never {
  kz_seite('Klausurzugang', '<p>' . kz_h($text) . '</p>', $code);
}

function kz_nur_post_oder_get(): string {
  $m = $_SERVER['REQUEST_METHOD'] ?? 'GET';
  if ($m !== 'GET' && $m !== 'POST') kz_fehlerseite(405, 'Nicht erlaubt.');
  return $m;
}

// ---------------------------------------------------------------- 1. Anfrage

function kz_anfordern(string $privat): void {
  if (kz_nur_post_oder_get() !== 'POST') { header('Location: ./', true, 303); exit; }
  $k = kz_kontext($privat);
  $nr = trim((string)($_POST['schulnummer'] ?? ''));
  if (($_POST['alle'] ?? '') === '1') {
    $ids = array_keys($k['index']);
  } else {
    $wahl = $_POST['klausur'] ?? [];
    $wahl = array_slice(array_filter(is_array($wahl) ? $wahl : [$wahl], 'is_string'), 0, 500);
    $ids = array_values(array_unique(array_filter(array_map('strval', $wahl), fn($id) => isset($k['index'][$id]))));
    if (count($ids) !== count(array_unique(array_map('strval', $wahl)))) {
      kz_seite('Klausuren anfordern', '<p>Mindestens eine gewählte Klausur gibt es nicht (mehr) im Katalog.</p>', 422);
    }
  }
  sort($ids);
  $geprueft = '<p>Vielen Dank. Ihre Anfrage wird geprüft. Nach der Freigabe erhält das Postfach Ihrer Schule '
    . '(<code>' . kz_h(preg_match('/^\d{6}$/', $nr) ? $nr : 'Schulnummer') . '@schule.nrw.de</code>) einen Download-Link; '
    . 'das Sekretariat leitet ihn an die Fachschaft weiter.</p>';
  if (!preg_match('/^\d{6}$/', $nr)) kz_seite('Klausuren anfordern', '<p>Bitte die sechsstellige Schulnummer angeben.</p>', 422);
  if (!$ids) kz_seite('Klausuren anfordern', '<p>Bitte mindestens eine Klausur auswählen.</p>', 422);
  $klausur = json_encode($ids);
  // Ab hier sieht jede formal korrekte Anfrage gleich aus (keine Auskunft über Grenzen, Liste oder Honeypot).
  if ((string)($_POST['webseite'] ?? '') !== '' || (int)($_POST['dauer'] ?? 0) < 3) kz_seite('Anfrage eingegangen', $geprueft);
  $schulen = kz_schulen($k);
  if (!isset($schulen[$nr])) kz_seite('Anfrage eingegangen', $geprueft);
  $g = $k['einst']['grenzen'];
  $ip = kz_ip_schluessel($k);
  if (!kz_zaehle($k, 'ip', $ip, $g['ip']) || !kz_zaehle($k, 'nr', $nr, $g['schulnummer'])
      || !kz_zaehle($k, 'mail', '*', $g['gesamt'])) {
    kz_seite('Anfrage eingegangen', $geprueft);
  }
  kz_merke($k, 'ip', $ip);
  kz_merke($k, 'nr', $nr);
  $st = $k['db']->prepare('SELECT COUNT(*) FROM anfragen WHERE schulnummer = ? AND klausur = ? AND status = ?');
  $st->execute([$nr, $klausur, KZ_STATUS_OFFEN]);
  if ((int)$st->fetchColumn() > 0) kz_seite('Anfrage eingegangen', $geprueft);   // liegt schon zur Prüfung vor
  [$token, $hash] = kz_token();
  $k['db']->prepare('INSERT INTO anfragen (schulnummer, klausur, erstellt, status, freigabe_hash) VALUES (?, ?, ?, ?, ?)')
    ->execute([$nr, $klausur, $k['jetzt'], KZ_STATUS_OFFEN, $hash]);
  kz_merke($k, 'mail', '*');
  $titel = kz_titel($k, $ids);
  kz_mail($k, $k['einst']['freigabe_an'], 'Anfrage: ' . count($ids) . ' Klausur(en) für ' . $nr,
    "Neue Anfrage im Klausurzugang\n\n"
    . "Schule:     $nr – {$schulen[$nr]}\n"
    . "Klausuren:\n  - " . implode("\n  - ", $titel) . "\n"
    . "Eingang:    " . kz_datum($k['jetzt']) . "\n\n"
    . "Freigeben oder ablehnen:\n" . kz_url($k, 'freigabe.php', $token) . "\n\n"
    . "Ohne Entscheidung verfällt die Anfrage nach {$k['einst']['anfrage_tage']} Tagen.\n");
  kz_seite('Anfrage eingegangen', $geprueft);
}

// ---------------------------------------------------------------- 2. Freigabe durch die Lehrkraft

function kz_freigabe(string $privat): void {
  $methode = kz_nur_post_oder_get();
  $k = kz_kontext($privat);
  $hash = kz_hash_aus_anfrage('t');
  $a = null;
  if ($hash) {
    $st = $k['db']->prepare('SELECT * FROM anfragen WHERE freigabe_hash = ?');
    $st->execute([$hash]);
    $a = $st->fetch(PDO::FETCH_ASSOC) ?: null;
  }
  if (!$a) kz_fehlerseite(404, 'Diese Anfrage ist schon entschieden, verfallen oder unbekannt.');
  $schulen = kz_schulen($k);
  $ids = kz_klausuren($k, (string)$a['klausur']);
  $titel = kz_titel($k, $ids);
  $info = '<p><b>Schule:</b> ' . kz_h($a['schulnummer'] . ' – ' . ($schulen[$a['schulnummer']] ?? 'unbekannt')) . '<br>'
    . '<b>Eingang:</b> ' . kz_h(kz_datum((int)$a['erstellt'])) . '</p><p><b>Klausuren:</b></p><ul>'
    . implode('', array_map(fn($t) => '<li>' . kz_h($t) . '</li>', $titel)) . '</ul>';
  if ($methode === 'GET') {
    $t = kz_h((string)$_GET['t']);
    kz_seite('Anfrage prüfen', $info . '<form method="post"><input type="hidden" name="t" value="' . $t . '">'
      . '<button name="aktion" value="freigeben">Freigeben</button><button name="aktion" value="ablehnen">Ablehnen</button></form>');
  }
  $aktion = (string)($_POST['aktion'] ?? '');
  if ($aktion === 'ablehnen') {
    $k['db']->prepare('UPDATE anfragen SET status = ?, freigabe_hash = NULL, entschieden = ? WHERE id = ? AND status = ?')
      ->execute([KZ_STATUS_ABGELEHNT, $k['jetzt'], $a['id'], KZ_STATUS_OFFEN]);
    kz_seite('Anfrage abgelehnt', $info . '<p>Die Schule bekommt keine Mail.</p>');
  }
  if ($aktion !== 'freigeben') kz_fehlerseite(400, 'Bitte Freigeben oder Ablehnen wählen.');
  if (!$ids) kz_fehlerseite(410, 'Keine der Klausuren ist noch im Katalog.');
  [$token, $lhash] = kz_token();
  $bis = $k['jetzt'] + 86400 * (int)$k['einst']['link_tage'];
  $st = $k['db']->prepare('UPDATE anfragen SET status = ?, freigabe_hash = NULL, entschieden = ?, laden_hash = ?, gueltig_bis = ?
      WHERE id = ? AND status = ?');
  $st->execute([KZ_STATUS_FREI, $k['jetzt'], $lhash, $bis, $a['id'], KZ_STATUS_OFFEN]);
  if ($st->rowCount() !== 1) kz_fehlerseite(409, 'Diese Anfrage wurde gerade schon entschieden.');
  $an = $a['schulnummer'] . '@schule.nrw.de';
  $ok = kz_mail($k, $an, 'Klausuren ' . kz_fach($k) . ' für Ihre Fachschaft (' . count($ids) . ')',
    "Sehr geehrte Damen und Herren,\n\n"
    . "eine Lehrkraft Ihrer Schule hat über den Klausurzugang " . kz_fach($k) . " (" . rtrim($k['einst']['adresse'], '/') . "/"
    . $k['einst']['ordner'] . "/) diese Klausuren angefordert:\n\n  - " . implode("\n  - ", $titel) . "\n\n"
    . "Bitte leiten Sie diese Mail an die Fachschaft " . kz_fach($k) . " weiter. Die Mail hat keine Anhänge. Unter diesem Link\n"
    . "liegt jede Klausur als eigenes ZIP (Aufgaben, Material, Lösung mit Erwartungshorizont):\n\n"
    . kz_url($k, 'laden.php', $token) . "\n\n"
    . "Der Link gilt bis " . kz_datum($bis) . ".\n\n"
    . "Nutzung: im eigenen Unterricht und für Prüfungen frei, Weitergabe nur im Kollegium, keine Veröffentlichung.\n\n"
    . "Falls an Ihrer Schule niemand diese Klausur angefordert hat, können Sie die Mail ignorieren.\n"
    . "Impressum und Kontakt: " . rtrim($k['einst']['adresse'], '/') . "/impressum.html\n");
  kz_seite('Anfrage freigegeben', $info . ($ok ? '<p>Der Download-Link ist an <code>' . kz_h($an) . '</code> verschickt.</p>'
    : '<p><b>Die Mail konnte nicht verschickt werden.</b> Bitte später erneut anfordern lassen.</p>'));
}

// ---------------------------------------------------------------- 3. Download

function kz_laden(string $privat): void {
  $methode = kz_nur_post_oder_get();
  $k = kz_kontext($privat);
  $hash = kz_hash_aus_anfrage('t');
  $a = null;
  if ($hash) {
    $st = $k['db']->prepare('SELECT * FROM anfragen WHERE laden_hash = ? AND status = ?');
    $st->execute([$hash, KZ_STATUS_FREI]);
    $a = $st->fetch(PDO::FETCH_ASSOC) ?: null;
  }
  if (!$a || (int)$a['gueltig_bis'] < $k['jetzt']) kz_fehlerseite(410, 'Dieser Link ist abgelaufen oder ungültig. Bitte die Klausuren neu anfordern.');
  $ids = array_values(array_filter(kz_klausuren($k, (string)$a['klausur']), function ($id) use ($k) {
    $d = basename((string)$k['index'][$id]['datei']);
    return preg_match('/^[a-z0-9-]+\.zip$/', $d) && is_file($k['privat'] . '/dateien/' . $d);
  }));
  if (!$ids) kz_fehlerseite(410, 'Diese Klausuren sind nicht mehr verfügbar.');
  $max = (int)$k['einst']['link_downloads'] * count($ids);    // je Klausur link_downloads, zusammengezählt
  $rest = $max - (int)$a['downloads'];
  if ($rest <= 0) kz_fehlerseite(410, 'Dieser Link ist aufgebraucht. Bitte die Klausuren neu anfordern.');
  if ($methode === 'GET') {
    $t = kz_h((string)$_GET['t']);
    $liste = '';
    foreach ($ids as $id) {
      $liste .= '<li><form method="post" style="display:inline"><input type="hidden" name="t" value="' . $t . '">'
        . '<input type="hidden" name="k" value="' . kz_h($id) . '"><button>Herunterladen</button></form> '
        . kz_h((string)$k['index'][$id]['titel']) . ' <small>(' . round(filesize($k['privat'] . '/dateien/'
        . basename((string)$k['index'][$id]['datei'])) / 1048576, 1) . ' MB)</small></li>';
    }
    kz_seite('Klausuren herunterladen', '<p>Gültig bis ' . kz_h(kz_datum((int)$a['gueltig_bis'])) . ', noch ' . $rest
      . ' Downloads. Jede Klausur ist ein eigenes ZIP (Aufgaben, Material, Lösung mit Erwartungshorizont).</p><ul>' . $liste
      . '</ul><p>Nutzung im eigenen Unterricht und für Prüfungen, Weitergabe nur im Kollegium, keine Veröffentlichung.</p>');
  }
  $id = (string)($_POST['k'] ?? '');
  if (!in_array($id, $ids, true)) kz_fehlerseite(404, 'Diese Klausur gehört nicht zu diesem Link.');
  $datei = basename((string)$k['index'][$id]['datei']);
  $pfad = $k['privat'] . '/dateien/' . $datei;
  $st = $k['db']->prepare('UPDATE anfragen SET downloads = downloads + 1 WHERE id = ? AND downloads < ?');
  $st->execute([$a['id'], $max]);
  if ($st->rowCount() !== 1) kz_fehlerseite(410, 'Dieser Link ist aufgebraucht.');
  header('Content-Type: application/zip');
  header('Content-Disposition: attachment; filename="' . $datei . '"');
  header('Content-Length: ' . filesize($pfad));
  header('Cache-Control: private, no-store');
  header('X-Robots-Tag: noindex');
  header('X-Content-Type-Options: nosniff');
  readfile($pfad);
  exit;
}
