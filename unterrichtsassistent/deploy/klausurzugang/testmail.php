<?php
// Einmalige Testmail für den Klausurzugang (Issue #89). Wird vom Workflow klausurzugang-testmail.yml unter einem
// Zufallsnamen hochgeladen, einmal mit Schlüssel abgerufen und sofort wieder gelöscht. Empfänger fest im Workflow.
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
if (!hash_equals('__SCHLUESSEL__', (string)($_GET['k'] ?? ''))) { http_response_code(404); exit; }
$absender = '__ABSENDER__';
$ergebnis = ['php_version' => PHP_VERSION];
foreach (explode(',', '__AN__') as $an) {
  $text = "Testmail des Klausurzugangs __FACH__ (" . gmdate('Y-m-d H:i') . " UTC).\r\n\r\n"
    . "Diese Mail prüft nur, ob Mails vom Webspace ankommen. Bitte nicht beantworten; Sie können sie löschen.\r\n";
  $kopf = implode("\r\n", ['From: Klausurzugang __FACH__ <' . $absender . '>', 'MIME-Version: 1.0',
    'Content-Type: text/plain; charset=UTF-8', 'Content-Transfer-Encoding: 8bit', 'Auto-Submitted: auto-generated']);
  $ergebnis[$an] = mail($an, mb_encode_mimeheader('Test: Klausurzugang __FACH__', 'UTF-8', 'Q'), $text, $kopf, '-f' . $absender);
}
echo json_encode($ergebnis, JSON_PRETTY_PRINT), "\n";
