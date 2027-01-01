<?php

namespace App\Controllers;

use Lib\View;
use Config\Config;

class CapturesController extends \Lib\Controller {
  # the Meteor passes and the dish's full disks, with a 30-day overview and filters
  const HISTORY_DAYS = 30;

  public function indexAction($args) {
    $capture = $this->loadModel('Capture');
    $total_pages = $capture->totalPages(Config::CAPTURES_PER_PAGE);

    # pagination - and check for sanity
    $page_number = 1;
    if (array_key_exists('page_no', $args) and $args['page_no'] > 0) $page_number = (int) $args['page_no'];
    if ($page_number > $total_pages) $page_number = $total_pages;

    $capture->getList($page_number, Config::CAPTURES_PER_PAGE);
    $capture->getHistory(self::HISTORY_DAYS);
    $like_totals = \Lib\Likes::totals(array_column($capture->list ?: [], 'file_path'));
    $args = array_merge($args, array('page' => 'captures', 'capture' => $capture,
                                     # the geostationary dish's state line
                                     'geo' => self::geoStatus(), 'hrpt' => self::hrptStatus(),
                                     'history_days' => self::HISTORY_DAYS,
                                     'like_totals' => $like_totals,
                                     'cur_page' => $page_number,
                                     'page_count' => $total_pages));

    View::renderTemplate('Captures/index.html', $args);
  }

  # the dish's state for the Captures page and the Home tab (receive_geo.sh writes geo.json)
  public static function geoStatus() {
    $g = @json_decode((string) @file_get_contents(Config::IMAGE_PATH . '/live/geo.json'), true);
    if (!is_array($g) || empty($g['sat'])) {
      return (defined('Config\\Config::GEO_SAT') && Config::GEO_SAT !== '') ? array('sat' => Config::GEO_SAT, 'state' => 'starting') : null;
    }
    $g['fresh'] = (time() - intval($g['made'] ?? 0)) < 120;
    if (!$g['fresh'] && ($g['state'] ?? '') === 'receiving') { $g['state'] = 'stopped'; }
    return $g;
  }

  # the HRPT dish while it records (live/hrpt.json, written by scripts/tools/hrpt.py watch); null otherwise
  public static function hrptStatus() {
    if (!defined('Config\\Config::HRPT_SATS') || Config::HRPT_SATS === '') { return null; }
    $h = @json_decode((string) @file_get_contents(Config::IMAGE_PATH . '/live/hrpt.json'), true);
    return (is_array($h) && !empty($h['sat']) && time() - intval($h['made'] ?? 0) < 60) ? $h : null;
  }

  # GET /captures/zip?pass_id=N (v1.11.0, "Download all" on a capture's page): every picture and
  # graph of the pass in one zip (Lib\ZipOut, stored), named after the pass
  public function zipAction($args) {
    $pass_id = (int) ($args['pass_id'] ?? 0);
    $capture = $this->loadModel('Capture');
    $rel = '';
    if ($pass_id > 0 && $this->db_conn->querySingle('SELECT COUNT(*) FROM decoded_passes WHERE id = ' . $pass_id)) {
      $capture->getEnhancements($pass_id);
      $capture->getImagePath($pass_id);
      $rel = (string) ($capture->image_path ?? '');
    }
    if ($rel === '' || !preg_match('#^[A-Za-z0-9_./-]+$#', $rel) || strpos($rel, '..') !== false) {
      http_response_code(404);
      header('Content-Type: text/plain');
      echo "No such capture\n";
      return;
    }
    $base = basename($rel);
    $files = [];
    foreach ($capture->enhancements ?? [] as $e) {
      $files[$base . $e] = \Config\Config::IMAGE_PATH . '/' . $rel . $e;
    }
    \Lib\ZipOut::send($base . '.zip', $files);
  }

  public function listImagesAction($args) {
    $capture = $this->loadModel('Capture');
    $pass_id = is_scalar($args['pass_id'] ?? null) ? (int) $args['pass_id'] : 0;
    # a pass that isn't there (v1.16.0): PHP's warnings about it filled the reply's header, which nginx
    # answered with a 502
    if ($pass_id <= 0 || !$this->db_conn->querySingle('SELECT id FROM decoded_passes WHERE id = ' . $pass_id)) {
      View::notFound();
      return;
    }

    $capture->getEnhancements($pass_id);
    $capture->getImagePath($pass_id);
    $capture->getGain($pass_id);
    $capture->getPassInfo($pass_id);
    $capture->getRecording();
    $capture->getExports();

    # the link preview's picture (v1.10.0): the full-size one the card thumbnail was made from
    $og = $capture->image_path ? \App\Models\Capture::cardPicture($capture->image_path) : [null, '', null];
    $args = array_merge($args, array('page' => 'capture', 'capture' => $capture,
                                     'og_picture' => $og[0] ?: $og[2],
                                     'pass_id' => (int) ($pass_id ?? 0),
                                     'likes' => \Lib\Likes::on() ? \Lib\Likes::forPass($capture->image_path) : null));

    # its raw recording (v1.17.0, scripts/redecode_meteor.sh): decoding it again is the owner's button
    $args['raw'] = \Lib\RawRecording::forPass($capture->image_path);
    $args['raw_button'] = \Lib\Security::isAdmin();
    $args['raw_result'] = in_array($args['raw_r'] ?? '', \Lib\RawRecording::RESULTS, true) ? $args['raw_r'] : '';

    View::renderTemplate('Captures/show.html', $args);
  }
}

?>
