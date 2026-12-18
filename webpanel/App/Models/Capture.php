<?php

namespace App\Models;
use Config\Config;

class Capture extends \Lib\Model {
  public $enhancements;
  public $image_path;
  public $start_epoch;
  public $travel_direction;
  public $gain;
  public $info = [];

  # the captures: the Meteors (sat_type 0) and the geostationary dish's full disks (sat_type 2)
  const WEATHER = 'decoded_passes.sat_type < 3';
  # a geostationary set has no predicted pass: its row carries the satellite and the dish's elevation
  const SAT_NAME = 'COALESCE(decoded_passes.sat_name, predict_passes.sat_name)';
  const MAX_ELEV = 'COALESCE(predict_passes.max_elev, decoded_passes.elev)';

  # get a list of captures for the given page and number per page
  public function getList($page, $img_per_page) {
    $where = self::WEATHER;
    $query = $this->db_conn->prepare("SELECT decoded_passes.id,
                                             decoded_passes.pass_start,
                                             file_path,
                                             daylight_pass,
                                             sat_type,
                                             img_count,
                                             IFNULL(decoded, 1) AS decoded,
                                             gain,
                                             quality,
                                             snr_peak,
                                             " . self::SAT_NAME . " AS sat_name,
                                             " . self::MAX_ELEV . " AS max_elev,
                                             predict_passes.pass_start_azimuth,
                                             predict_passes.direction,
                                             predict_passes.azimuth_at_max,
                                             predict_passes.fail_reason
                                             FROM decoded_passes
                                             LEFT JOIN predict_passes
                                               ON predict_passes.pass_start = decoded_passes.pass_start
                                             WHERE $where AND (predict_passes.pass_start IS NOT NULL OR decoded_passes.sat_name IS NOT NULL)
                                             ORDER BY decoded_passes.pass_start DESC LIMIT ? OFFSET ?;");
    $query->bindValue(1, $img_per_page);
    $query->bindValue(2, $img_per_page * ($page-1));
    $result = $query->execute();

    $captures = [];
    while ($row = $result->fetchArray(SQLITE3_ASSOC)) {
      $captures[] = $row;
    }

    $this->list = $captures;
  }

  # number of pages
  public function totalPages($images_per_page) {
    $n = $this->db_conn->querySingle("SELECT count() FROM decoded_passes WHERE " . self::WEATHER . ";");
    return max(1, ceil($n / $images_per_page));
  }

  # Home tab (v2.15.0): the newest decoded capture, with its satellite and elevation; $geo
  # (v2.21.0): only the dish's full disks (true) or only Meteor passes (false)
  public function latest($geo = null) {
    $only = $geo === null ? '' : ($geo ? ' AND decoded_passes.sat_type = 2' : ' AND decoded_passes.sat_type != 2');
    $row = $this->db_conn->querySingle("SELECT decoded_passes.id, decoded_passes.pass_start, decoded_passes.file_path,
                                               decoded_passes.sat_type, decoded_passes.img_count, decoded_passes.daylight_pass,
                                               " . self::SAT_NAME . " AS sat_name, " . self::MAX_ELEV . " AS max_elev
                                        FROM decoded_passes LEFT JOIN predict_passes ON predict_passes.pass_start = decoded_passes.pass_start
                                        WHERE " . self::WEATHER . $only . " AND IFNULL(decoded_passes.decoded, 1) = 1
                                        ORDER BY decoded_passes.pass_start DESC LIMIT 1", true);
    if (!$row) return null;
    if (empty($row['sat_name'])) $row['sat_name'] = preg_replace('/-\d{8}-\d{6}$/', '', basename($row['file_path']));
    return $row;
  }

  # Home's picture across the top (v1.4.0): the decoded Meteor passes of the last $days days,
  # newest first, with their quality and elevation
  public function recentMeteor($days, $limit = 30) {
    $since = time() - intval($days) * 86400;
    $out = array();
    $q = $this->db_conn->query("SELECT decoded_passes.id, decoded_passes.pass_start, decoded_passes.file_path,
                                       decoded_passes.daylight_pass, decoded_passes.quality,
                                       " . self::SAT_NAME . " AS sat_name, " . self::MAX_ELEV . " AS max_elev
                                FROM decoded_passes LEFT JOIN predict_passes ON predict_passes.pass_start = decoded_passes.pass_start
                                WHERE decoded_passes.sat_type < 2 AND IFNULL(decoded_passes.decoded, 1) = 1
                                  AND decoded_passes.pass_start > $since
                                ORDER BY decoded_passes.pass_start DESC LIMIT " . intval($limit));
    while ($q && ($row = $q->fetchArray(SQLITE3_ASSOC))) {
      if (empty($row['sat_name'])) $row['sat_name'] = preg_replace('/-\d{8}-\d{6}$/', '', basename($row['file_path']));
      $out[] = $row;
    }
    return $out;
  }

  # the Meteor passes' average signal quality over the last $days days (null with none)
  public function averageQuality($days) {
    $since = time() - intval($days) * 86400;
    $row = $this->db_conn->querySingle("SELECT AVG(quality) AS q, COUNT(quality) AS n FROM decoded_passes
                                        WHERE sat_type < 2 AND quality IS NOT NULL AND pass_start > $since", true);
    return ($row && $row['n'] > 0) ? array('q' => (int) round($row['q']), 'n' => (int) $row['n']) : null;
  }

  # the channels each Meteor sent in its newest pass that had any (decoded_passes.channels, v2.11.0)
  public function meteorChannels() {
    $out = array();
    $q = $this->db_conn->query("SELECT predict_passes.sat_name, decoded_passes.channels FROM decoded_passes
                                JOIN predict_passes ON predict_passes.pass_start = decoded_passes.pass_start
                                WHERE decoded_passes.sat_type < 2 AND IFNULL(decoded_passes.channels, '') != ''
                                ORDER BY decoded_passes.pass_start DESC LIMIT 40;");
    while ($q && ($row = $q->fetchArray(SQLITE3_ASSOC))) {
      if (!isset($out[$row['sat_name']])) $out[$row['sat_name']] = preg_replace('/\D/', '', (string) $row['channels']);
    }
    ksort($out);
    return $out;
  }

  # every capture since $days days ago, oldest first, for the page's overview (KPIs and the pass
  # chart): pass_start, sat_name, sat_type, img_count, decoded, quality, max_elev, daylight_pass
  public $history = [];
  public function getHistory($days = 30) {
    $since = time() - $days * 86400;
    $result = $this->db_conn->query("SELECT decoded_passes.id, decoded_passes.pass_start, decoded_passes.sat_type,
                                            IFNULL(decoded_passes.img_count, 0) AS img_count,
                                            IFNULL(decoded_passes.decoded, 1) AS decoded,
                                            decoded_passes.quality, decoded_passes.daylight_pass,
                                            decoded_passes.file_path,
                                            " . self::SAT_NAME . " AS sat_name, " . self::MAX_ELEV . " AS max_elev
                                     FROM decoded_passes
                                     LEFT JOIN predict_passes ON predict_passes.pass_start = decoded_passes.pass_start
                                     WHERE " . self::WEATHER . " AND decoded_passes.pass_start > $since
                                     ORDER BY decoded_passes.pass_start ASC;");
    $out = [];
    while ($result && ($row = $result->fetchArray(SQLITE3_ASSOC))) {
      $out[] = $row;
    }
    $this->history = $out;
    $this->since = $since;
  }
  public $since = 0;

  # get the enhancements for the particular capture
  public function getEnhancements($id) {
    $query = $this->db_conn->prepare('SELECT daylight_pass,
                                             sat_type,
                                             file_path,
                                             img_count,
                                             has_spectrogram,
                                             has_polar_az_el,
                                             has_polar_direction,
                                             has_pristine,
                                             has_histogram
                                      FROM decoded_passes
                                      WHERE id = ?;');
    $query->bindValue(1, $id);
    $result = $query->execute();
    $pass = $result->fetchArray();

    # the settings list for a day or night pass comes first, in its order; every other image
    # this pass made follows, so new SatDump composites show up without a settings change
    $list = ($pass['daylight_pass'] == 1) ? Config::METEOR_DAY_ENHANCEMENTS : Config::METEOR_NIGHT_ENHANCEMENTS;
    $enhancements = [];
    foreach (preg_split('/\s+/', trim($list)) as $name) {
      if ($name !== '' && file_exists(Config::IMAGE_PATH . '/' . $pass['file_path'] . '-' . $name . '.jpg')) {
        $enhancements[] = '-' . $name . '.jpg';
      }
    }
    $prefix = Config::IMAGE_PATH . '/' . $pass['file_path'] . '-';
    $this->sat_type = (int) $pass['sat_type'];
    $this->img_count = (int) $pass['img_count'];
    $others = [];
    foreach (glob(addcslashes($prefix, '*?[') . '*.jpg') ?: [] as $file) {
      $e = '-' . substr($file, strlen($prefix));
      if (in_array($e, $enhancements) || in_array($e, ['-website-thumbnail.jpg', '-polar-azel.jpg', '-histogram.jpg',
                                                         '-spectrogram-full.jpg', '-spectrogram-channel.jpg'])) { continue; }
      $others[] = $e;
    }
    sort($others, SORT_NATURAL);    # Channel_2 before Channel_10
    # a geostationary set (v2.21.0): the colour composites before the single channels
    if ($this->sat_type == 2) {
      usort($others, function ($a, $b) {
        $ca = strncmp($a, '-Channel_', 9) === 0; $cb = strncmp($b, '-Channel_', 9) === 0;
        return $ca === $cb ? strnatcmp($a, $b) : ($ca ? 1 : -1);
      });
    }
    $enhancements = array_merge($enhancements, $others);

    # capture spectrogram if one exists
    if ($pass['has_spectrogram'] == '1') {
      array_push($enhancements, '-spectrogram.png');
      # the full-resolution pictures spectrogram.py writes next to it (v1.44.0)
      foreach (['-spectrogram-channel.jpg', '-spectrogram-full.jpg'] as $e) {
        if (file_exists($prefix . substr($e, 1))) { $enhancements[] = $e; }
      }
    }
    # capture polar azimuth elevation graph if one exists
    if ($pass['has_polar_az_el'] == '1') {
      array_push($enhancements, '-polar-azel.jpg');
    }
    # capture polar direction graph if one exists
    if ($pass['has_polar_direction'] == '1') {
      array_push($enhancements, '-polar-direction.png');
    }
    # capture pristine if one exists
    if ($pass['has_pristine'] == '1') {
      array_push($enhancements, '-pristine.png');
    }
    if ($pass['has_histogram'] == '1') {
      array_push($enhancements, '-histogram.jpg');
    }

    $this->enhancements = $enhancements;
  }

  public $sat_type = 0;
  public $img_count = 0;

  # get the image path for the specific capture
  public function getImagePath($id) {
    $query = $this->db_conn->prepare('SELECT file_path FROM decoded_passes WHERE id = ?;');
    $query->bindValue(1, $id);
    $result = $query->execute();
    $image = $result->fetchArray();

    $this->image_path = $image['file_path'];
  }

  # get the gain for the specific capture
  public function getGain($id) {
    $query = $this->db_conn->prepare('SELECT gain FROM decoded_passes WHERE id = ?;');
    $query->bindValue(1, $id);
    $result = $query->execute();
    $image = $result->fetchArray();

    $this->gain = $image['gain'];
  }

  # pass details for the page head of one capture (satellite, times, elevation, direction)
  public function getPassInfo($id) {
    $query = $this->db_conn->prepare('SELECT decoded_passes.pass_start,
                                             decoded_passes.daylight_pass,
                                             decoded_passes.quality,
                                             decoded_passes.snr_peak,
                                             decoded_passes.snr_avg,
                                             decoded_passes.locked_s,
                                             decoded_passes.channels,
                                             decoded_passes.file_path,
                                             decoded_passes.sat_type,
                                             IFNULL(decoded_passes.decoded, 1) AS decoded,
                                             predict_passes.fail_reason,
                                             ' . self::SAT_NAME . ' AS sat_name,
                                             predict_passes.pass_end,
                                             ' . self::MAX_ELEV . ' AS max_elev,
                                             predict_passes.direction
                                      FROM decoded_passes
                                      LEFT JOIN predict_passes
                                        ON predict_passes.pass_start = decoded_passes.pass_start
                                      WHERE decoded_passes.id = ?;');
    $query->bindValue(1, $id);
    $result = $query->execute();
    $this->info = $result->fetchArray() ?: [];
    # the MSU-MR channels the pass sent (v2.11.0); older Meteor passes: from the grey channel
    # images still there (those with a picture)
    $ch = (string)($this->info['channels'] ?? '');
    if ($ch === '' && isset($this->info['file_path']) && intval($this->info['sat_type'] ?? 0) < 2) {
      foreach (glob(Config::IMAGE_PATH . '/' . $this->info['file_path'] . '-MSU-MR_Channel_[1-6]_corrected.jpg') ?: [] as $f) {
        if (preg_match('/_Channel_([1-6])_corrected\.jpg$/', $f, $m)) $ch .= $m[1];
      }
      $ch = implode('', array_unique(str_split($ch)));
      if ($ch !== '') { $c = str_split($ch); sort($c); $ch = implode('', $c); }
    }
    $this->info['channel_list'] = $ch === '' ? [] : str_split($ch);
  }

  # the decoded frames (.cadu) kept for this capture, if any: name, size in MB
  public $recording = [];
  public function getRecording() {
    $base = basename((string)$this->image_path);
    if ($base === '') return;
    $file = Config::RECORDING_PATH . '/' . $base . '.cadu';
    $url = '/recordings/' . rawurlencode($base . '.cadu');
    if (is_file($file)) {
      $this->recording = ['name' => basename($file), 'url' => $url, 'size' => round(filesize($file) / 1048576, 1)];
    }
  }

  # get the epoch start time for the capture
  public function getStartEpoch($id) {
    $query = $this->db_conn->prepare('SELECT pass_start FROM decoded_passes WHERE id = ?;');
    $query->bindValue(1, $id);
    $result = $query->execute();
    $res = $result->fetchArray();

    $this->start_epoch = $res['pass_start'];
  }

  # delete a capture by id
  public function deleteById($id) {
    $query = $this->db_conn->prepare('DELETE FROM decoded_passes WHERE id = ?;');
    $query->bindValue(1, $id);
    $result = $query->execute();
  }
}

?>
