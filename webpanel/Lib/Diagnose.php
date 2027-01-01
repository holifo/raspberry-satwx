<?php

namespace Lib;

# One line on why a Meteor pass went as it did (v1.6.0), from what the station measured: the
# failure reason, peak SNR, decoder lock, quality, elevation, gain and the steady lines
# (spectrogram.py find_spurs, decoded_passes.spurs). Returns ['kind' => good|warn|bad|info,
# 'key' => language key, 'vars' => placeholders] or null when there is nothing to say.
class Diagnose {
  public static function spurs($json) {
    $a = json_decode((string) $json, true);
    if (!is_array($a)) return [];
    $out = [];
    foreach ($a as $s) {
      if (is_array($s) && count($s) >= 4) {
        $out[] = ['mhz' => (float) $s[0], 'db' => (float) $s[1], 'pct' => (int) $s[2], 'inside' => (bool) $s[3]];
      }
    }
    return $out;
  }

  public static function pass($i) {
    if (!$i || intval($i['sat_type'] ?? 0) >= 2) return null;
    $fail = (string) ($i['fail_reason'] ?? '');
    $snr = isset($i['snr_peak']) ? (float) $i['snr_peak'] : null;
    $q = isset($i['quality']) ? (int) $i['quality'] : null;
    $el = isset($i['max_elev']) ? (int) $i['max_elev'] : null;
    $gain = isset($i['gain']) ? (float) $i['gain'] : null;
    $spurs = self::spurs($i['spurs'] ?? '');
    $inside = array_values(array_filter($spurs, function ($s) { return $s['inside'] && $s['db'] >= 6; }));
    $good = $q !== null && $q >= 70;

    if (in_array($fail, ['no_sdr', 'no_samples', 'receiver'], true)) {
      return ['kind' => 'bad', 'key' => 'dg_receiver', 'vars' => []];
    }
    if ($fail === 'daylight_only') return ['kind' => 'info', 'key' => 'dg_daylight', 'vars' => []];
    # the satellite sent a bare carrier without data (v1.16.0): its own fault
    $bare = intval($i['carrier_s'] ?? 0);
    if ($fail === 'sat_fault' || ($bare >= 30 && !$good)) {
      return ['kind' => 'info', 'key' => 'dg_satfault', 'vars' => ['{m}' => max(1, (int) round($bare / 60))]];
    }
    if ($inside && !$good) {
      return ['kind' => 'bad', 'key' => 'dg_spur',
              'vars' => ['{f}' => sprintf('%.3f', $inside[0]['mhz']), '{db}' => round($inside[0]['db'])]];
    }
    if (count($spurs) >= 4 && $gain !== null && $gain >= 45 && !$good) {
      return ['kind' => 'warn', 'key' => 'dg_overload', 'vars' => ['{n}' => count($spurs), '{g}' => $gain]];
    }
    if ($snr !== null && $snr < 3) {
      if ($el !== null && $el < 25) return ['kind' => 'info', 'key' => 'dg_low', 'vars' => ['{el}' => $el]];
      return ['kind' => 'bad', 'key' => 'dg_antenna', 'vars' => ['{el}' => $el ?? '?']];
    }
    if ($q !== null && $q < 40) {
      if ($el !== null && $el < 25) return ['kind' => 'info', 'key' => 'dg_low', 'vars' => ['{el}' => $el]];
      return ['kind' => 'warn', 'key' => 'dg_weak', 'vars' => ['{snr}' => $snr === null ? '?' : round($snr, 1)]];
    }
    if ($q !== null && $q < 70) return ['kind' => 'warn', 'key' => 'dg_fair', 'vars' => ['{q}' => $q]];
    if ($good) {
      return $inside ? ['kind' => 'warn', 'key' => 'dg_good_spur', 'vars' => ['{f}' => sprintf('%.3f', $inside[0]['mhz'])]]
                     : ['kind' => 'good', 'key' => 'dg_good', 'vars' => ['{q}' => $q]];
    }
    return null;
  }
}
