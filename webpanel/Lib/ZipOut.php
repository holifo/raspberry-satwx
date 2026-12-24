<?php

namespace Lib;

# A zip of files streamed to the browser as it is written (v1.11.0, "Download all" on a capture's
# page). The files are stored, not compressed: JPEG and PNG pictures don't get smaller, and storing
# needs no PHP extension (php-zip isn't installed on the stations) and almost no memory. Names are
# UTF-8 (flag bit 11); a file over 4 GB or more than 65,535 files would need Zip64 and are refused.
class ZipOut {
  # $files: [name in the zip => path on disk]; files that can't be read are left out.
  # Returns the number of files written.
  public static function send($zipName, array $files) {
    $list = [];
    foreach ($files as $name => $path) {
      if (is_file($path) && is_readable($path) && filesize($path) < 0xFFFFFFFF) {
        $list[(string) $name] = $path;
      }
    }
    if (count($list) > 0xFFFF) { $list = array_slice($list, 0, 0xFFFF, true); }
    $total = 22;
    foreach ($list as $name => $path) { $total += 30 + 46 + 2 * strlen($name) + filesize($path); }

    @set_time_limit(0);
    while (ob_get_level() > 0) { ob_end_clean(); }
    header('Content-Type: application/zip');
    header('Content-Disposition: attachment; filename="' . str_replace(['"', "\r", "\n"], '', $zipName) . '"');
    header('Content-Length: ' . $total);
    header('Cache-Control: private, max-age=300');

    $central = '';
    $offset = 0;
    foreach ($list as $name => $path) {
      $size = filesize($path);
      $crc = hexdec(hash_file('crc32b', $path));
      list($dtime, $ddate) = self::dosTime(filemtime($path));
      $head = pack('VvvvvvVVVvv', 0x04034b50, 20, 0x0800, 0, $dtime, $ddate, $crc, $size, $size, strlen($name), 0);
      echo $head, $name;
      readfile($path);
      $central .= pack('VvvvvvvVVVvvvvvVV', 0x02014b50, 20, 20, 0x0800, 0, $dtime, $ddate, $crc, $size, $size,
                       strlen($name), 0, 0, 0, 0, 0, $offset) . $name;
      $offset += 30 + strlen($name) + $size;
      flush();
    }
    echo $central;
    echo pack('VvvvvVVv', 0x06054b50, 0, 0, count($list), count($list), strlen($central), $offset, 0);
    flush();
    return count($list);
  }

  # MS-DOS time and date of a Unix time (local time, two-second steps, 1980 at the earliest)
  private static function dosTime($t) {
    $d = getdate(max($t, 315532800));
    return [($d['hours'] << 11) | ($d['minutes'] << 5) | intdiv($d['seconds'], 2),
            (($d['year'] - 1980) << 9) | ($d['mon'] << 5) | $d['mday']];
  }
}
