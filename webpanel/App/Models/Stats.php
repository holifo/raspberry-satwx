<?php

namespace App\Models;

# What the station's own history says (v1.10.0): the Statistics page (/stats) and the quality to
# expect from an upcoming Meteor pass (Passes, Home, Satellites).
#
# A finished Meteor pass counts when the station tried it: it made a capture or has a failure
# reason. Its outcome is the capture's quality (0 for a capture without pictures or a pass that
# failed). A pass with neither was not recorded (the station was off or busy) and says nothing
# about the antenna or the sky, so it is left out, like night passes of a satellite sending only daylight channels (fail_reason daylight_only), passes the satellite itself spoiled (sat_fault) and
# passes the station couldn't record (no_sdr, sdr_busy): they say nothing about the sky.
class Stats extends \Lib\Model {
  const EXPECT_DAYS = 60;           # history the expected quality is learned from
  const EXPECT_MIN = 4;             # passes an elevation band needs before it gives an expectation
  const BANDS = [[15, 25], [25, 35], [35, 50], [50, 70], [70, 91]];   # max elevation bands (°)
  const SKIP = ['daylight_only', 'sat_fault', 'no_sdr', 'sdr_busy'];
  const CARRIER = 120;              # s of bare carrier (the satellite's fault, v1.16.0) that spoil a pass
  const PROCESSED = 1200;           # a pass is processed within about 20 minutes of its end

  private $expectCache = null;

  # every finished Meteor pass since $since: sat, start, max_elev, daylight, quality (0..100),
  # pictures (bool), id (capture or null), fail (reason or '')
  public function outcomes($since) {
    $since = intval($since);
    $cut = time() - self::PROCESSED;
    $skip = "'" . implode("','", self::SKIP) . "'";
    $q = $this->db_conn->query("SELECT p.sat_name, p.pass_start, p.max_elev, p.fail_reason,
                                       d.id, d.quality, d.img_count, IFNULL(d.decoded, 1) AS decoded,
                                       d.daylight_pass
                                FROM predict_passes p
                                LEFT JOIN decoded_passes d ON d.pass_start = p.pass_start
                                WHERE p.sat_name LIKE 'METEOR%' AND p.pass_start >= $since AND p.pass_end < $cut
                                  AND (d.id IS NOT NULL OR IFNULL(p.fail_reason, '') != '')
                                  AND IFNULL(p.fail_reason, '') NOT IN ($skip)
                                  AND NOT (IFNULL(d.carrier_s, 0) >= " . self::CARRIER . " AND IFNULL(d.quality, 0) < 70)
                                ORDER BY p.pass_start ASC");
    $out = [];
    while ($q && ($r = $q->fetchArray(SQLITE3_ASSOC))) {
      $pics = $r['id'] && (int) $r['decoded'] === 1 && (int) $r['img_count'] > 0;
      $out[] = [
        'sat' => $r['sat_name'], 'start' => (int) $r['pass_start'], 'max_elev' => (int) $r['max_elev'],
        'daylight' => $r['daylight_pass'] === null ? null : (int) $r['daylight_pass'],
        'quality' => $pics && $r['quality'] !== null ? (int) $r['quality'] : 0,
        'measured' => $r['quality'] !== null || !$r['id'] || !$pics,
        'pictures' => $pics, 'id' => $r['id'] ? (int) $r['id'] : null, 'fail' => (string) $r['fail_reason'],
      ];
    }
    return $out;
  }

  public static function band($elev) {
    foreach (self::BANDS as $i => $b) {
      if ($elev >= $b[0] && $elev < $b[1]) { return $i; }
    }
    return null;
  }

  # [sat => [band => {q, ok, n}]] and '*' for both satellites together
  public function expectTable() {
    if ($this->expectCache !== null) { return $this->expectCache; }
    $rows = $this->outcomes(time() - self::EXPECT_DAYS * 86400);
    $g = [];
    foreach ($rows as $r) {
      if (!$r['measured']) { continue; }        # captures from before v1.40 have no quality
      $b = self::band($r['max_elev']);
      if ($b === null) { continue; }
      foreach ([$r['sat'], '*'] as $k) {
        $g[$k][$b]['q'][] = $r['quality'];
        $g[$k][$b]['ok'][] = $r['pictures'] ? 1 : 0;
      }
    }
    $t = [];
    foreach ($g as $k => $bands) {
      foreach ($bands as $b => $v) {
        # the average, not the median: with some failed passes in a band, it is what a pass there
        # gives on the whole (a median of 0 would hide the good ones)
        $t[$k][$b] = ['q' => (int) round(array_sum($v['q']) / count($v['q'])), 'ok' => (int) round(100 * array_sum($v['ok']) / count($v['ok'])),
                      'n' => count($v['q'])];
      }
    }
    return $this->expectCache = $t;
  }

  # what to expect from a pass of $sat reaching $elev: {q, ok, n, from: 'sat'|'all'} or null
  public function expect($sat, $elev) {
    $b = self::band((int) $elev);
    if ($b === null) { return null; }
    $t = $this->expectTable();
    foreach ([[$sat, 'sat'], ['*', 'all']] as $k) {
      $e = $t[$k[0]][$b] ?? null;
      if ($e && $e['n'] >= self::EXPECT_MIN) { return $e + ['from' => $k[1]]; }
    }
    return null;
  }

  # adds 'expect' to every pass row that hasn't ended (sat_name, max_elev, pass_end)
  # Admin > Reception (v1.11.0): when the lowest heights the station records have given no pictures
  # at all over EXPECT_DAYS (each band from the bottom with at least ADVICE_MIN passes tried), the
  # minimum elevation it could be raised to, so the RTL-SDR is free for the sibling projects then.
  # ['from' => current, 'to' => suggested, 'n' => passes tried below it] or null.
  const ADVICE_MIN = 6;
  public function minElevationAdvice($current) {
    $t = $this->expectTable()['*'] ?? [];
    $to = null; $n = 0;
    foreach (self::BANDS as $i => $b) {
      if ($b[1] <= $current) { continue; }        # wholly below the minimum: not recorded anyway
      $e = $t[$i] ?? null;
      if (!$e || $e['n'] < self::ADVICE_MIN || $e['ok'] > 0) { break; }
      $to = $b[1]; $n += $e['n'];
    }
    return ($to !== null && $to > $current) ? ['from' => (int) $current, 'to' => (int) $to, 'n' => $n, 'days' => self::EXPECT_DAYS] : null;
  }

  public function annotate(array $rows) {
    $now = time();
    foreach ($rows as $i => $r) {
      if (isset($r['sat_name'], $r['max_elev']) && (int) ($r['pass_end'] ?? 0) > $now
          && stripos((string) $r['sat_name'], 'METEOR') === 0) {
        $rows[$i]['expect'] = $this->expect($r['sat_name'], $r['max_elev']);
      }
    }
    return $rows;
  }

  # ---- the Statistics page

  # per satellite over $days: passes, with pictures, share, average quality, best pass id/quality
  public function satellites($days) {
    $rows = $this->outcomes(time() - $days * 86400);
    $s = [];
    foreach ($rows as $r) {
      $k = $r['sat'];
      $s[$k] = $s[$k] ?? ['sat' => $k, 'passes' => 0, 'pictures' => 0, 'q' => [], 'best' => null, 'best_q' => -1];
      $s[$k]['passes']++;
      if ($r['pictures']) {
        $s[$k]['pictures']++;
        if ($r['measured']) { $s[$k]['q'][] = $r['quality']; }
        if ($r['quality'] > $s[$k]['best_q']) { $s[$k]['best'] = $r['id']; $s[$k]['best_q'] = $r['quality']; }
      }
    }
    ksort($s);
    foreach ($s as $k => $v) {
      $s[$k]['share'] = $v['passes'] ? (int) round(100 * $v['pictures'] / $v['passes']) : 0;
      $s[$k]['avg_q'] = $v['q'] ? (int) round(array_sum($v['q']) / count($v['q'])) : null;
      unset($s[$k]['q']);
    }
    return array_values($s);
  }

  # the points of the quality-against-elevation chart: [elev, quality, sat, id, pictures]
  public function scatter($days) {
    $out = [];
    foreach ($this->outcomes(time() - $days * 86400) as $r) {
      if ($r['measured']) { $out[] = [$r['max_elev'], $r['quality'], $r['sat'], $r['id'], $r['pictures']]; }
    }
    return $out;
  }

  # the expectation curve for the chart: per band [from, to, median q, share with pictures, n]
  public function bands() {
    $t = $this->expectTable()['*'] ?? [];
    $out = [];
    foreach (self::BANDS as $i => $b) {
      $e = $t[$i] ?? null;
      $out[] = [$b[0], min($b[1], 90), $e ? $e['q'] : null, $e ? $e['ok'] : null, $e ? $e['n'] : 0];
    }
    return $out;
  }

  # local day (Y-m-d) => [passes, pictures, best quality] over the last $days days, for the calendar
  public function calendar($days, $tz) {
    $zone = new \DateTimeZone($tz);
    $d = [];
    foreach ($this->outcomes(time() - $days * 86400) as $r) {
      $k = (new \DateTime('@' . $r['start']))->setTimezone($zone)->format('Y-m-d');
      $d[$k] = $d[$k] ?? [0, 0, 0];
      $d[$k][0]++;
      if ($r['pictures']) { $d[$k][1]++; $d[$k][2] = max($d[$k][2], $r['quality']); }
    }
    return $d;
  }

  # local hour 0..23 => [passes, pictures, average quality of those with pictures]
  public function hours($days, $tz) {
    $zone = new \DateTimeZone($tz);
    $h = array_fill(0, 24, [0, 0, []]);
    foreach ($this->outcomes(time() - $days * 86400) as $r) {
      $k = (int) (new \DateTime('@' . $r['start']))->setTimezone($zone)->format('G');
      $h[$k][0]++;
      if ($r['pictures']) { $h[$k][1]++; if ($r['measured']) { $h[$k][2][] = $r['quality']; } }
    }
    foreach ($h as $k => $v) { $h[$k][2] = $v[2] ? (int) round(array_sum($v[2]) / count($v[2])) : null; }
    return $h;
  }

  # passes with steady interference lines (decoded_passes.spurs, v1.6.0) per ISO week
  public function interference($weeks) {
    $since = time() - $weeks * 7 * 86400;
    $out = [];
    $q = $this->db_conn->query("SELECT pass_start, spurs FROM decoded_passes
                                WHERE sat_type < 2 AND pass_start >= " . intval($since) . " AND spurs IS NOT NULL");
    while ($q && ($r = $q->fetchArray(SQLITE3_ASSOC))) {
      $k = date('o-\WW', (int) $r['pass_start']);
      $list = \Lib\Diagnose::spurs($r['spurs']);
      $out[$k] = $out[$k] ?? [0, 0, 0];
      $out[$k][0]++;
      if ($list) { $out[$k][1]++; }
      foreach ($list as $s) { if (!empty($s['inside'])) { $out[$k][2]++; break; } }
    }
    ksort($out);
    return $out;
  }

  # the most-liked pictures (v1.7.0 likes) of captures from the last $days days
  public function topLiked($limit, $days) {
    if (!\Lib\Likes::on()) { return []; }
    $since = time() - $days * 86400;
    $out = [];
    try {
      $q = $this->db_conn->query("SELECT l.pass, l.image, count() AS n, decoded_passes.id, decoded_passes.pass_start,
                                         " . Capture::SAT_NAME . " AS sat_name
                                  FROM image_likes l
                                  JOIN decoded_passes ON decoded_passes.file_path = l.pass
                                  LEFT JOIN predict_passes ON predict_passes.pass_start = decoded_passes.pass_start
                                  WHERE decoded_passes.pass_start >= " . intval($since) . "
                                  GROUP BY l.pass, l.image ORDER BY n DESC, decoded_passes.pass_start DESC LIMIT " . intval($limit));
      while ($q && ($r = $q->fetchArray(SQLITE3_ASSOC))) {
        $thumb = \Config\Config::THUMB_PATH . '/' . $r['pass'] . $r['image'];
        $out[] = $r + ['thumb' => is_file($thumb) ? $thumb : \Config\Config::IMAGE_PATH . '/' . $r['pass'] . $r['image']];
      }
    } catch (\Throwable $e) {
      error_log('Stats::topLiked: ' . $e->getMessage());
    }
    return $out;
  }

  # the station's records: highest pass with pictures, best quality, longest run of days with pictures
  public function records($days, $tz) {
    $rows = $this->outcomes(time() - $days * 86400);
    $high = null; $best = null;
    foreach ($rows as $r) {
      if (!$r['pictures']) { continue; }
      if (!$best || $r['quality'] > $best['quality']) { $best = $r; }
    }
    // lowest pass that still gave pictures: shows how low the antenna hears
    foreach ($rows as $r) {
      if ($r['pictures'] && (!$high || $r['max_elev'] < $high['max_elev'])) { $high = $r; }
    }
    $days_with = array_keys(array_filter($this->calendar($days, $tz), function ($d) { return $d[1] > 0; }));
    sort($days_with);
    $run = 0; $longest = 0; $prev = null;
    foreach ($days_with as $d) {
      $run = ($prev && (strtotime($d) - strtotime($prev)) <= 90000) ? $run + 1 : 1;
      $longest = max($longest, $run);
      $prev = $d;
    }
    return ['best' => $best, 'lowest' => $high, 'streak' => $longest, 'total' => count($rows),
            'pictures' => count(array_filter($rows, function ($r) { return $r['pictures']; }))];
  }
}
