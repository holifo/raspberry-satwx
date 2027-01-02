<?php

namespace Lib;

use Config\Config;

# The status strip at the top of Admin (v1.21.0, Views/Admin/status.html): one line in green, orange or
# red, four tiles (receiver, last signal, disk space, next pass) and what needs attention, each with a link.
# The problems are the ones scripts/alerts.sh finds every 10 minutes (live/alerts.json) and the nightly
# backup's result (live/backup.json); the tiles are read now.
class AdminStatus {
  # where each problem is looked into, and how bad it is: bad = no pictures until it is fixed
  const PROBLEMS = array(
    'passes' => array('bad', '/passes'), 'sdr' => array('warn', '/log'), 'meteor_sdr' => array('warn', '/admin/settings#meteor'),
    'schedule' => array('bad', '/log'), 'orbits' => array('bad', '/log'), 'disk' => array('bad', '/admin/captures'),
    'hot' => array('warn', '/log'), 'power' => array('warn', '/log'), 'cert' => array('warn', '/log'),
    'signal' => array('warn', '/admin/reception'));

  private static function live($name) {
    $j = @json_decode((string) @file_get_contents(Config::IMAGE_PATH . '/live/' . $name), true);
    return is_array($j) ? $j : null;
  }

  # $next: the next scheduled pass or null; $signal: Reception::lastSignal()
  public static function build($next, $signal) {
    $now = time();
    $todo = array();
    $keys = array();
    $add = function ($level, $key, $link, $detail = '', $version = '') use (&$todo, &$keys) {
      $todo[] = array('level' => $level, 'key' => $key, 'link' => $link, 'detail' => $detail, 'version' => $version);
      $keys[] = $key;
    };
    $on = Config::METEOR_ON;
    $rx = self::receiver();

    $a = self::live('alerts.json');
    if ($a && ($a['made'] ?? 0) > $now - 3600) {
      foreach ($a['alerts'] ?? array() as $al) {
        $k = $al['key'] ?? '';
        if (!isset(self::PROBLEMS[$k])) { continue; }
        list($level, $link) = self::PROBLEMS[$k];
        $text = (string) ($al['text'] ?? '');
        if ($k === 'sdr' && $rx['state'] === 'bad') { $level = 'bad'; }
        if ($k === 'meteor_sdr' && strncmp($text, 'No ', 3) === 0) { $level = 'bad'; }
        $add($level, $k === 'passes' ? 'ov_passes' : 'home_a_' . $k, $link, $text);
      }
    } else {
      $add('warn', 'ov_nochecks', '/log');
    }
    if ($on && $rx['state'] === 'bad' && !array_intersect(array('home_a_sdr', 'home_a_meteor_sdr'), $keys)) {
      $add('bad', 'home_sdr_missing', '/log');
    }
    $b = self::live('backup.json');
    if ($b && empty($b['ok'])) {
      $add('warn', 'home_a_backup', '/log', (string) ($b['text'] ?? ''));
    } elseif ($b && ($b['made'] ?? 0) < $now - 2 * 86400) {
      $add('warn', 'home_a_backup_old', '/log');
    }
    $upd = Update::status();
    if ($upd && in_array($upd['status'], array('update', 'install'), true)) {
      $add('info', $upd['status'] === 'update' ? 'home_n_update' : 'home_n_install', '/about#station', '', $upd['latest'] ?? ($upd['repo'] ?? ''));
    }
    $rank = array('bad' => 0, 'warn' => 1, 'info' => 2);
    usort($todo, function ($x, $y) use ($rank) { return $rank[$x['level']] - $rank[$y['level']]; });

    $level = 'ok';
    if ($todo && $todo[0]['level'] !== 'info') { $level = $todo[0]['level']; }
    if (!$on && $level === 'ok') { $level = 'off'; }

    if ($signal) { $signal['state'] = in_array('home_a_signal', $keys, true) ? 'warn' : 'ok'; }
    return array('level' => $level, 'todo' => $todo, 'receiver' => $rx, 'signal' => $signal, 'disk' => self::disk(),
                 'next' => $next, 'under_way' => $next && $next['pass_start'] <= $now);
  }

  # the Meteors' receiver: for RTL-SDRs the one with that role, else whichever is plugged in
  private static function receiver() {
    if (Config::RECEIVER_TYPE === 'rtltcp') { return array('state' => 'none', 'name' => 'rtl_tcp', 'sub' => Config::RTLTCP_ADDRESS); }
    if (Config::RECEIVER_TYPE !== 'rtlsdr') {
      $name = \App\Controllers\LogController::sdrOnUsb();
      return array('state' => $name ? 'ok' : 'bad', 'sub' => $name ?: Config::RECEIVER_TYPE);
    }
    $all = Dongles::all();
    $mine = array_values(array_filter($all, function ($d) { return strpos($d['role'], 'meteor') !== false; }));
    $here = array_values(array_filter($mine ?: $all, function ($d) { return $d['present']; }));
    $d = $here ? $here[0] : ($mine ? $mine[0] : null);
    return array('state' => $here ? 'ok' : 'bad',
                 'sub' => $d ? trim(($d['model'] ?: $d['maker']) . ' · ' . $d['serial'], ' ·') : 'RTL-SDR');
  }

  private static function disk() {
    $total = @disk_total_space(Config::IMAGE_PATH);
    $free = @disk_free_space(Config::IMAGE_PATH);
    if (!$total || $free === false) { return null; }
    $pct = (int) round(100 * (1 - $free / $total));
    return array('free' => $free / 1e9, 'pct' => $pct, 'state' => $pct >= 95 ? 'bad' : ($pct >= 90 ? 'warn' : 'ok'));
  }
}
