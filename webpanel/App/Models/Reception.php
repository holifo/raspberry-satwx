<?php

namespace App\Models;

# Admin > Reception (v2.17.0): what the station's own passes say about its receiver.
# - ppm():     the frequency error SatDump's carrier loop measured on each Meteor pass, after the
#              Doppler shift (decoded_passes.freq_offset, Hz), as PPM, and the PPM to set
# - gains():   Meteor quality and SNR per gain used, per satellite
# - horizon(): where across the sky the Meteor decoder held lock (decoded_passes.sky), as a polar
#              map of sectors, and per direction the lowest elevation that usually decodes
# - spurs():   the steady lines (interference) heard on the Meteor passes (decoded_passes.spurs,
#              v1.6.0), grouped by frequency: how many passes had each, how strong, inside LRPT
class Reception extends \Lib\Model {
  const METEOR_MHZ = 137.9;
  const AZ_STEP = 15;
  const EL_EDGES = [0, 10, 20, 30, 45, 60, 90];
  const MIN_N = 3;

  # Admin's status strip (v1.21.0): the newest measured Meteor pass's peak SNR and the average of 30 days
  public function lastSignal() {
    $from = "FROM decoded_passes d JOIN predict_passes p ON p.pass_start = d.pass_start
             WHERE p.sat_name LIKE 'METEOR%' AND d.snr_peak IS NOT NULL AND IFNULL(p.fail_reason, '') != 'sat_fault'";
    $last = $this->db_conn->querySingle("SELECT d.snr_peak $from ORDER BY d.pass_start DESC LIMIT 1");
    if ($last === null || $last === false) { return null; }
    $avg = $this->db_conn->querySingle("SELECT AVG(d.snr_peak) $from AND d.pass_start > " . (time() - 30 * 86400));
    return array('last' => (float) $last, 'avg' => $avg === null ? null : (float) $avg);
  }

  private static function median($a) {
    $a = array_values(array_filter($a, function ($v) { return $v !== null; }));
    $n = count($a);
    if ($n == 0) { return null; }
    sort($a);
    return $n % 2 ? $a[intdiv($n, 2)] : ($a[$n / 2 - 1] + $a[$n / 2]) / 2;
  }

  public function ppm() {
    $q = $this->db_conn->query("SELECT d.id, d.pass_start, d.freq_offset, d.ppm, p.sat_name, p.max_elev
                                FROM decoded_passes d LEFT JOIN predict_passes p ON p.pass_start = d.pass_start
                                WHERE d.freq_offset IS NOT NULL AND d.sat_type < 3
                                ORDER BY d.pass_start DESC LIMIT 40;");
    $rows = array();
    while ($q && ($r = $q->fetchArray(SQLITE3_ASSOC))) {
      $used = $r['ppm'] === null ? 0.0 : (float) $r['ppm'];
      $r['ppm_used'] = $used;
      $r['error_ppm'] = round(-(float) $r['freq_offset'] / self::METEOR_MHZ, 2);
      $r['ppm_right'] = round($used + $r['error_ppm'], 1);
      $rows[] = $r;
    }
    $recent = array_slice($rows, 0, 10);
    $suggest = self::median(array_column($recent, 'ppm_right'));
    $err = self::median(array_column($recent, 'error_ppm'));
    $spread = null;
    if (count($recent) >= self::MIN_N) {
      $dev = array_map(function ($r) use ($suggest) { return abs($r['ppm_right'] - $suggest); }, $recent);
      $spread = round(self::median($dev), 1);
    }
    return array('rows' => array_reverse($rows), 'n' => count($recent),
                 'suggest' => $suggest === null ? null : round($suggest), 'error' => $err === null ? null : round($err, 1),
                 'used' => $rows ? $rows[0]['ppm_used'] : null, 'spread' => $spread,
                 'enough' => count($recent) >= self::MIN_N);
  }

  public function gains($days = 60) {
    $since = time() - $days * 86400;
    $q = $this->db_conn->query("SELECT d.sat_type, d.gain, d.quality, d.snr_avg, d.decoded, d.img_count,
                                       IFNULL(p.sat_name, '') AS sat_name, p.max_elev
                                FROM decoded_passes d LEFT JOIN predict_passes p ON p.pass_start = d.pass_start
                                WHERE d.pass_start > $since AND d.gain IS NOT NULL;");
    $w = array();
    while ($q && ($r = $q->fetchArray(SQLITE3_ASSOC))) {
      $g = (string) round((float) $r['gain'], 1);
      if ((int) $r['sat_type'] >= 2) { continue; }       # the dish's full disks have no pass quality
      if ($r['quality'] === null || ($r['max_elev'] !== null && (float) $r['max_elev'] < 25)) { continue; }
      $sat = $r['sat_name'] !== '' ? $r['sat_name'] : 'METEOR';
      $w[$sat][$g]['q'][] = (int) $r['quality'];
      $w[$sat][$g]['s'][] = $r['snr_avg'] === null ? null : (float) $r['snr_avg'];
    }
    $weather = array();
    foreach ($w as $sat => $by) {
      $list = array();
      foreach ($by as $g => $v) {
        $list[] = array('gain' => (float) $g, 'n' => count($v['q']), 'quality' => round(self::median($v['q'])),
                        'snr' => ($m = self::median($v['s'])) === null ? null : round($m, 1));
      }
      usort($list, function ($a, $b) { return $a['gain'] <=> $b['gain']; });
      $best = null;
      foreach ($list as $i => $r) {
        if ($r['n'] < self::MIN_N) { continue; }
        if ($best === null || $r['quality'] > $list[$best]['quality']
            || ($r['quality'] == $list[$best]['quality'] && $r['snr'] > $list[$best]['snr'])) { $best = $i; }
      }
      if ($best !== null) { $list[$best]['best'] = true; }
      $weather[] = array('sat' => $sat, 'gains' => $list, 'tried' => count($list),
                         'best' => $best === null ? null : $list[$best]['gain']);
    }
    usort($weather, function ($a, $b) { return strcmp($a['sat'], $b['sat']); });
    return array('weather' => $weather, 'days' => $days);
  }

  # sector path of an annulus between elevations el0..el1 and azimuths az0..az1 on a polar plot of
  # radius R centred at (C, C): overhead in the middle, the horizon at the edge, north up
  private static function sector($az0, $az1, $el0, $el1, $C, $R) {
    $r0 = $R * (90 - $el1) / 90;
    $r1 = $R * (90 - $el0) / 90;
    $p = function ($az, $r) use ($C) {
      $a = deg2rad($az);
      return sprintf('%.1f %.1f', $C + $r * sin($a), $C - $r * cos($a));
    };
    $d = 'M' . $p($az0, $r1) . ' A' . sprintf('%.1f %.1f', $r1, $r1) . ' 0 0 1 ' . $p($az1, $r1)
       . ' L' . $p($az1, $r0);
    if ($r0 > 0.5) { $d .= ' A' . sprintf('%.1f %.1f', $r0, $r0) . ' 0 0 0 ' . $p($az0, $r0); }
    return $d . ' Z';
  }

  public function horizon($days = 90) {
    $since = time() - $days * 86400;
    $q = $this->db_conn->query("SELECT sky FROM decoded_passes WHERE sky IS NOT NULL AND sat_type < 3 AND pass_start > $since;");
    $na = intdiv(360, self::AZ_STEP);
    $ne = count(self::EL_EDGES) - 1;
    $sum = array_fill(0, $na, array_fill(0, $ne, 0));
    $cnt = array_fill(0, $na, array_fill(0, $ne, 0));
    $passes = 0;
    while ($q && ($r = $q->fetchArray(SQLITE3_ASSOC))) {
      $pts = json_decode((string) $r['sky'], true);
      if (!is_array($pts)) { continue; }
      $passes++;
      foreach ($pts as $p) {
        if (!is_array($p) || count($p) < 3 || $p[1] < 0) { continue; }
        $a = intdiv(((int) $p[0] % 360 + 360) % 360, self::AZ_STEP);
        $e = 0;
        while ($e < $ne - 1 && $p[1] >= self::EL_EDGES[$e + 1]) { $e++; }
        $sum[$a][$e] += (int) $p[2];
        $cnt[$a][$e]++;
      }
    }
    $C = 160; $R = 150;
    $cells = array();
    for ($a = 0; $a < $na; $a++) {
      for ($e = 0; $e < $ne; $e++) {
        $n = $cnt[$a][$e];
        $cells[] = array('d' => self::sector($a * self::AZ_STEP, ($a + 1) * self::AZ_STEP, self::EL_EDGES[$e], self::EL_EDGES[$e + 1], $C, $R),
                         'lock' => $n >= 2 ? (int) round($sum[$a][$e] / $n) : null, 'n' => $n,
                         'az' => $a * self::AZ_STEP, 'el0' => self::EL_EDGES[$e], 'el1' => self::EL_EDGES[$e + 1]);
      }
    }
    # per compass direction (45° each): the lowest elevation band where lock is usually held
    $dirs = array();
    for ($k = 0; $k < 8; $k++) {
      $from = fmod($k * 45 - 22.5 + 360, 360);
      $low = null; $seen = false;
      for ($e = 0; $e < $ne && $low === null; $e++) {
        $s = 0; $n = 0;
        for ($a = 0; $a < $na; $a++) {
          $mid = ($a + 0.5) * self::AZ_STEP;
          $off = fmod($mid - $from + 360, 360);
          if ($off < 45) { $s += $sum[$a][$e]; $n += $cnt[$a][$e]; }
        }
        if ($n >= 3) {
          $seen = true;
          if ($s / $n >= 50) { $low = self::EL_EDGES[$e]; }
        }
      }
      $dirs[] = array('k' => $k, 'low' => $low, 'seen' => $seen);
    }
    $rings = array();
    foreach (self::EL_EDGES as $el) {
      if ($el < 90) { $rings[] = array('el' => $el, 'r' => round($R * (90 - $el) / 90, 1)); }
    }
    return array('cells' => $cells, 'passes' => $passes, 'days' => $days, 'C' => $C, 'R' => $R,
                 'rings' => $rings, 'dirs' => $dirs);
  }

  public function spurs($days = 30) {
    $since = time() - $days * 86400;
    $q = $this->db_conn->query("SELECT pass_start, spurs FROM decoded_passes
                                WHERE sat_type < 2 AND spurs IS NOT NULL AND pass_start > $since");
    $groups = []; $passes = 0;
    while ($q && ($r = $q->fetchArray(SQLITE3_ASSOC))) {
      $passes++;
      foreach (\Lib\Diagnose::spurs($r['spurs']) as $s) {
        $k = sprintf('%.3f', round($s['mhz'] / 0.002) * 0.002);     # 2 kHz groups
        if (!isset($groups[$k])) $groups[$k] = ['mhz' => (float) $k, 'n' => 0, 'db' => [], 'inside' => $s['inside'], 'last' => 0];
        $groups[$k]['n']++;
        $groups[$k]['db'][] = $s['db'];
        $groups[$k]['last'] = max($groups[$k]['last'], (int) $r['pass_start']);
      }
    }
    $rows = [];
    foreach ($groups as $g) {
      $g['db'] = round(array_sum($g['db']) / count($g['db']), 1);
      $g['share'] = $passes ? (int) round(100 * $g['n'] / $passes) : 0;
      $rows[] = $g;
    }
    usort($rows, function ($a, $b) { return [$b['inside'], $b['n'], $b['db']] <=> [$a['inside'], $a['n'], $a['db']]; });
    return ['rows' => array_slice($rows, 0, 15), 'passes' => $passes, 'days' => $days];
  }
}

?>
