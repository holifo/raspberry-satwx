<?php

namespace Lib;

use Config\Config;

# Likes on a capture's pictures (v1.7.0, setting image_likes): one like per browser and picture.
# A browser is told apart by a random id in the sw1_like cookie (HttpOnly, two years); the table
# keeps only a hash of it, so the station never learns who liked what. A second click takes the
# like back. HOUR_CAP likes an hour from one address stop a script that throws its cookie away.
# Banned addresses (Lib\Security) never get this far.
class Likes {
  const COOKIE = 'sw1_like';
  const HOUR_CAP = 120;
  # a picture's name as Capture::getEnhancements lists it: "-MSA_corrected.jpg"
  const IMAGE_RE = '/^-[A-Za-z0-9_.()+\-]{1,120}\.(jpg|png)$/';
  const PASS_RE = '#^[A-Za-z0-9_./\-]{1,160}$#';

  private static $db = null;

  public static function on() {
    return defined('Config\\Config::IMAGE_LIKES') && Config::IMAGE_LIKES;
  }

  private static function db() {
    if (self::$db === null) {
      self::$db = new \SQLite3(Config::DB_FILE);
      self::$db->busyTimeout(1500);
    }
    return self::$db;
  }

  # this browser's id (hashed), or null when it has none and $create is false
  public static function viewer($create = false) {
    $t = $_COOKIE[self::COOKIE] ?? '';
    if (!preg_match('/^[a-f0-9]{32}$/', $t)) {
      if (!$create) { return null; }
      $t = bin2hex(random_bytes(16));
      setcookie(self::COOKIE, $t, ['expires' => time() + 2 * 365 * 86400, 'path' => '/',
        'httponly' => true, 'samesite' => 'Lax', 'secure' => Security::https()]);
      $_COOKIE[self::COOKIE] = $t;
    }
    return substr(hash('sha256', 'sw1-like|' . $t), 0, 32);
  }

  # [image => count] for one capture, and the images this browser liked
  public static function forPass($pass) {
    $out = ['counts' => [], 'mine' => []];
    if (!self::on() || !preg_match(self::PASS_RE, (string) $pass)) { return $out; }
    try {
      $st = self::db()->prepare('SELECT image, count() AS n FROM image_likes WHERE pass = :p GROUP BY image');
      $st->bindValue(':p', $pass);
      $r = $st->execute();
      while ($r && ($row = $r->fetchArray(SQLITE3_ASSOC))) { $out['counts'][$row['image']] = (int) $row['n']; }
      $v = self::viewer();
      if ($v) {
        $st = self::db()->prepare('SELECT image FROM image_likes WHERE pass = :p AND viewer = :v');
        $st->bindValue(':p', $pass);
        $st->bindValue(':v', $v);
        $r = $st->execute();
        while ($r && ($row = $r->fetchArray(SQLITE3_ASSOC))) { $out['mine'][$row['image']] = true; }
      }
    } catch (\Throwable $e) {
      error_log('Likes::forPass: ' . $e->getMessage());
    }
    return $out;
  }

  # [file_path => total likes] for a list of captures (Captures and Best-of cards)
  public static function totals($passes) {
    $out = [];
    $passes = array_values(array_unique(array_filter($passes, function ($p) {
      return is_string($p) && preg_match(self::PASS_RE, $p);
    })));
    if (!self::on() || !$passes) { return $out; }
    try {
      $marks = implode(',', array_fill(0, count($passes), '?'));
      $st = self::db()->prepare("SELECT pass, count() AS n FROM image_likes WHERE pass IN ($marks) GROUP BY pass");
      foreach ($passes as $i => $p) { $st->bindValue($i + 1, $p); }
      $r = $st->execute();
      while ($r && ($row = $r->fetchArray(SQLITE3_ASSOC))) { $out[$row['pass']] = (int) $row['n']; }
    } catch (\Throwable $e) {
      error_log('Likes::totals: ' . $e->getMessage());
    }
    return $out;
  }

  # like or take back a like; ['liked' => bool, 'count' => n] or ['error' => 'busy|failed']
  public static function toggle($pass, $image) {
    $v = self::viewer(true);
    $db = self::db();
    $ipk = substr(hash('sha256', 'sw1-like-ip|' . Security::ip() . '|' . gmdate('Ymd')), 0, 16);
    try {
      $st = $db->prepare('SELECT 1 FROM image_likes WHERE pass = :p AND image = :i AND viewer = :v');
      foreach ([':p' => $pass, ':i' => $image, ':v' => $v] as $k => $x) { $st->bindValue($k, $x); }
      $r = $st->execute();
      $had = $r && $r->fetchArray();
      if ($had) {
        $st = $db->prepare('DELETE FROM image_likes WHERE pass = :p AND image = :i AND viewer = :v');
      } else {
        $st = $db->prepare('SELECT count() FROM image_likes WHERE ipk = :k AND ts > :t');
        $st->bindValue(':k', $ipk);
        $st->bindValue(':t', time() - 3600);
        $r = $st->execute();
        if ($r && ($n = $r->fetchArray()) && $n[0] >= self::HOUR_CAP) { return ['error' => 'busy']; }
        $st = $db->prepare('INSERT OR IGNORE INTO image_likes (pass, image, viewer, ts, ipk) VALUES (:p, :i, :v, :t, :k)');
        $st->bindValue(':t', time());
        $st->bindValue(':k', $ipk);
      }
      foreach ([':p' => $pass, ':i' => $image, ':v' => $v] as $k => $x) { $st->bindValue($k, $x); }
      $st->execute();
      $st = $db->prepare('SELECT count() FROM image_likes WHERE pass = :p AND image = :i');
      $st->bindValue(':p', $pass);
      $st->bindValue(':i', $image);
      $r = $st->execute();
      $n = $r ? $r->fetchArray() : [0];
      return ['liked' => !$had, 'count' => (int) $n[0]];
    } catch (\Throwable $e) {
      error_log('Likes::toggle: ' . $e->getMessage());
      return ['error' => 'failed'];
    }
  }
}
