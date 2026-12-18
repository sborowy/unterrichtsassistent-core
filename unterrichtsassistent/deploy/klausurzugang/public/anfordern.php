<?php
// Klausurzugang (docs/klausurzugang.md): Einstieg. Der Code liegt außerhalb von public_html in ~/klausurzugang/lib/.
$privat = getenv('KLAUSURZUGANG_PRIVAT');
if (!$privat) {
  $pw = function_exists('posix_getpwuid') ? posix_getpwuid(posix_geteuid()) : null;
  $privat = ($pw['dir'] ?? '') . '/klausurzugang';
}
require $privat . '/lib/zugang.php';
kz_anfordern($privat);
