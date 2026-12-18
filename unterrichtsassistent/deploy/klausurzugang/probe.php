<?php
// Einmalige Machbarkeitsprobe für den Klausurzugang (Issue #89). Wird vom Workflow
// .github/workflows/klausurzugang-probe.yml unter einem Zufallsnamen hochgeladen, einmal mit
// Schlüssel abgerufen und sofort wieder gelöscht. Sendet keine Mail, gibt keine Zugangsdaten aus.
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Robots-Tag: noindex');
$schluessel = '__SCHLUESSEL__';
if (!hash_equals($schluessel, (string)($_GET['k'] ?? ''))) { http_response_code(404); exit; }

// Kandidaten für das FTP-Heimverzeichnis (public_html kann ein Link sein, dann ist dirname(__DIR__) nicht das Heim)
$pw = function_exists('posix_getpwuid') ? @posix_getpwuid(posix_geteuid()) : null;
$kandidaten = array_values(array_unique(array_filter([
  dirname(__DIR__), getenv('HOME') ?: null, $pw['dir'] ?? null,
  dirname((string)($_SERVER['DOCUMENT_ROOT'] ?? '')) ?: null,
])));
$heim = null;
foreach ($kandidaten as $k) { if (@is_file($k . '/klausurzugang/probe-lesen.txt')) { $heim = $k; break; } }
$ordner = ($heim ?? dirname(__DIR__)) . '/klausurzugang';
$lesen = $ordner . '/probe-lesen.txt';
$schreiben = $ordner . '/probe-schreiben.txt';

$ergebnis = [
  'php_version' => PHP_VERSION,
  'sapi' => PHP_SAPI,
  'open_basedir' => ini_get('open_basedir'),
  'disable_functions' => ini_get('disable_functions'),
  'memory_limit' => ini_get('memory_limit'),
  'max_execution_time' => ini_get('max_execution_time'),
  'upload_max_filesize' => ini_get('upload_max_filesize'),
  'sendmail_path' => ini_get('sendmail_path'),
  'mail_funktion' => function_exists('mail'),
  'erweiterungen' => [
    'pdo_sqlite' => extension_loaded('pdo_sqlite'),
    'sqlite3' => extension_loaded('sqlite3'),
    'openssl' => extension_loaded('openssl'),
    'mbstring' => extension_loaded('mbstring'),
    'json' => extension_loaded('json'),
    'sodium' => extension_loaded('sodium'),
  ],
  'random_bytes' => strlen(bin2hex(random_bytes(16))) === 32,
  'dir' => __DIR__,
  'dir_real' => realpath(__DIR__),
  'document_root' => $_SERVER['DOCUMENT_ROOT'] ?? null,
  'kandidaten' => $kandidaten,
  'heim_gefunden' => $heim,
  'ordner_ausserhalb_existiert' => @is_dir($ordner),
  'ordner_ausserhalb_lesen' => @file_get_contents($lesen) === "probe-lesen\n",
  'ordner_ausserhalb_schreiben' => @file_put_contents($schreiben, "ok\n", LOCK_EX) === 3,
  'flock' => false,
  'readfile_ausserhalb' => false,
];
if ($ergebnis['ordner_ausserhalb_schreiben']) {
  $h = @fopen($schreiben, 'c+');
  $ergebnis['flock'] = $h && flock($h, LOCK_EX) && flock($h, LOCK_UN);
  if ($h) fclose($h);
  @unlink($schreiben);
}
if ($ergebnis['ordner_ausserhalb_lesen']) {
  ob_start(); $n = @readfile($lesen); ob_end_clean();
  $ergebnis['readfile_ausserhalb'] = $n === 12;
}
if ($ergebnis['erweiterungen']['pdo_sqlite'] && $ergebnis['ordner_ausserhalb_schreiben']) {
  try {
    $db = new PDO('sqlite:' . $ordner . '/probe.sqlite');
    $db->exec('CREATE TABLE t (x)'); $db->exec("INSERT INTO t VALUES (1)");
    $ergebnis['sqlite_ausserhalb'] = (int)$db->query('SELECT x FROM t')->fetchColumn() === 1;
    $db = null;
  } catch (Throwable $e) { $ergebnis['sqlite_ausserhalb'] = 'Fehler: ' . get_class($e); }
  @unlink($ordner . '/probe.sqlite');
}
echo json_encode($ergebnis, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE), "\n";
