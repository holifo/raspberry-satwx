<?php
namespace Lib;

use Config\Config;

# The raw recordings of Meteor passes (v1.17.0, docs/raw_recordings.md): which passes have one
# (live/raw.json, scripts/tools/raw_list.py) and how decoding one again went (live/redecode.json,
# scripts/redecode_meteor.sh).
class RawRecording {
  const RESULTS = ['started', 'busy', 'pass', 'gone', 'fail'];

  private static function read($name) {
    $f = Config::IMAGE_PATH . '/live/' . $name;
    $d = is_file($f) ? json_decode((string) file_get_contents($f), true) : null;
    return is_array($d) ? $d : [];
  }

  # null, or {base, mb, state: ''|running|better|same|failed, before, after}
  public static function forPass($path) {
    $base = basename((string) $path);
    $r = self::read('raw.json')[$base] ?? null;
    if (!preg_match('/^METEOR-M2-[34]-\d{8}-\d{6}$/', $base) || !is_array($r)) { return null; }
    $out = ['base' => $base, 'mb' => (int) ($r['mb'] ?? 0), 'state' => '', 'before' => 0, 'after' => 0];
    if (isset($r['frames_live'])) {                # its pictures come from a later try
      $out = array_merge($out, ['state' => 'better', 'before' => (int) $r['frames_live'], 'after' => (int) ($r['frames'] ?? 0)]);
    }
    $s = self::read('redecode.json');
    if (($s['base'] ?? '') === $base) {
      $state = (string) ($s['state'] ?? '');
      # cut off by a restart: not running any more
      if ($state === 'running' && time() - (int) ($s['time'] ?? 0) > 3 * 3600) { $state = 'failed'; }
      if ($state === 'same' && $out['state'] === 'better') { return $out; }
      $out = array_merge($out, ['state' => $state, 'before' => (int) ($s['before'] ?? 0), 'after' => (int) ($s['after'] ?? 0)]);
    }
    return $out;
  }
}
