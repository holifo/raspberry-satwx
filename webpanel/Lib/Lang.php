<?php

namespace Lib;

use Config\Config;

# The web panel's language: the visitor's choice from the language button (cookie
# sw1-lang), otherwise lang_setting from settings.yml. Only languages in SWITCHABLE can be
# picked; the station default (lang_setting) is one of them too, else English.
class Lang {
  # the language menu: code => [name in that language, flag file in public/assets/img/flags].
  # The EU's five most spoken languages (English, German, French, Italian, Spanish) and Greek
  # for the station, then Chinese, Hindi and Arabic.
  const SWITCHABLE = [
    'en' => ['English', 'gb'],
    'de' => ['Deutsch', 'de'],
    'fr' => ['Français', 'fr'],
    'it' => ['Italiano', 'it'],
    'es' => ['Español', 'es'],
    'gr' => ['Ελληνικά', 'gr'],
    'cn' => ['中文', 'cn'],
    'hi' => ['हिन्दी', 'in'],
    'ar' => ['العربية', 'sa'],
  ];
  # BCP 47 tags for the HTML lang attribute, Intl date names and JS
  const LOCALES = ['gr' => 'el', 'cn' => 'zh-CN'];
  # languages written right to left
  const RTL = ['ar'];

  public static function code() {
    $c = $_COOKIE['sw1-lang'] ?? ($_COOKIE['rl1-lang'] ?? '');   # rl1-: before v1.59.0
    if (isset(self::SWITCHABLE[$c])) { return $c; }
    return isset(self::SWITCHABLE[Config::LANG]) ? Config::LANG : 'en';
  }

  public static function dir() {
    return in_array(self::code(), self::RTL, true) ? 'rtl' : 'ltr';
  }

  public static function locale() {
    $c = self::code();
    return self::LOCALES[$c] ?? $c;
  }

  # what this machine is called (scripts/tools/machine.py; the install writes the file): Pi, BRIX, …
  public static function machine() {
    $f = dirname(__DIR__) . '/MACHINE';
    $m = is_readable($f) ? trim((string) file_get_contents($f)) : '';
    return $m !== '' ? $m : 'Pi';
  }

  # English strings first, so a key missing in the chosen language falls back to English
  public static function strings() {
    static $cache = [];
    $c = self::code();
    if (!isset($cache[$c])) {
      $dir = dirname(__DIR__) . '/App/Lang/';
      $en = include($dir . 'en.php');
      $cache[$c] = ($c === 'en' || !is_file($dir . $c . '.php')) ? $en : array_merge($en, include($dir . $c . '.php'));
      $m = self::machine();
      foreach ($cache[$c] as $k => $v) {
        if (is_string($v)) { $cache[$c][$k] = str_replace('{machine}', $m, $v); }
      }
    }
    return $cache[$c];
  }
}

?>
