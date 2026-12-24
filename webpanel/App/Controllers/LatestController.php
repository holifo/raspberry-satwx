<?php

namespace App\Controllers;

use App\Models\Capture;
use Config\Config;

# The station's newest good Meteor picture for other sites, wallpapers and chat bots (v1.11.0):
#   /latest         JSON: satellite, time, elevation, quality, day or night, the page, the picture
#                   and its thumbnail (absolute addresses; CORS open, it is public data)
#   /latest/image   a redirect to that picture (?size=thumb for the 300 px thumbnail)
# "Good" = the newest decoded pass of the last PICK_DAYS days with quality ≥ GOOD_Q, else the newest
# decoded pass at all. 404 with no decoded pass in that time.
class LatestController extends \Lib\Controller {
  const PICK_DAYS = 7;
  const GOOD_Q = 50;

  private static function base() {
    $https = (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off')
          || (($_SERVER['HTTP_X_FORWARDED_PROTO'] ?? '') === 'https');
    $host = preg_replace('/[^A-Za-z0-9.:\[\]-]/', '', (string) ($_SERVER['HTTP_HOST'] ?? 'localhost'));
    return ($https ? 'https' : 'http') . '://' . $host;
  }

  private function pick() {
    $rows = $this->loadModel('Capture')->recentMeteor(self::PICK_DAYS, 60);
    $pick = null;
    foreach ($rows as $r) {
      if ($r['quality'] !== null && (int) $r['quality'] >= self::GOOD_Q) { $pick = $r; break; }
    }
    if (!$pick && $rows) { $pick = $rows[0]; }
    if (!$pick) { return null; }
    list($full, $name, $card) = Capture::cardPicture($pick['file_path']);
    if (!$full && !$card) { return null; }
    $pick['image'] = $full ?: $card;
    $pick['thumb'] = $card ?: $full;
    $pick['image_name'] = $name;
    return $pick;
  }

  public function indexAction($args) {
    header('Content-Type: application/json; charset=utf-8');
    header('Access-Control-Allow-Origin: *');
    header('Cache-Control: public, max-age=300');
    $p = $this->pick();
    if (!$p) {
      http_response_code(404);
      echo json_encode(['error' => 'no decoded pass in the last ' . self::PICK_DAYS . ' days']);
      return;
    }
    $b = self::base();
    echo json_encode([
      'station'   => Config::STATION_TITLE,
      'satellite' => $p['sat_name'],
      'time'      => gmdate('c', (int) $p['pass_start']),
      'unix'      => (int) $p['pass_start'],
      'elevation' => $p['max_elev'] !== null ? (int) $p['max_elev'] : null,
      'quality'   => $p['quality'] !== null ? (int) $p['quality'] : null,
      'daylight'  => (int) $p['daylight_pass'] === 1,
      'picture'   => $p['image_name'],
      'page'      => $b . '/captures/listImages?pass_id=' . (int) $p['id'],
      'image'     => $b . $p['image'],
      'thumb'     => $b . $p['thumb'],
    ], JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT);
  }

  public function imageAction($args) {
    $p = $this->pick();
    header('Cache-Control: public, max-age=300');
    if (!$p) {
      http_response_code(404);
      header('Content-Type: text/plain');
      echo "No decoded pass in the last " . self::PICK_DAYS . " days\n";
      return;
    }
    $thumb = ($args['size'] ?? '') === 'thumb';
    header('Location: ' . ($thumb ? $p['thumb'] : $p['image']), true, 302);
  }
}
