<?php

namespace App\Controllers;

use Config\Config;
use Lib\Likes;
use Lib\Security;

# POST /likes/toggle (v1.7.0, assets/js/likes.js): like or take back a like on one picture of a
# capture. Fields pass_id, image, sw1_csrf; the request must come from the station's own pages.
# Answers JSON {liked, count} or {error}.
class LikesController extends \Lib\Controller {
  public function toggleAction($args) {
    header('Content-Type: application/json');
    header('Cache-Control: no-store');
    $fail = function ($code, $why) { http_response_code($code); echo json_encode(['error' => $why]); };
    if (!Likes::on()) { return $fail(404, 'off'); }
    if ($_SERVER['REQUEST_METHOD'] !== 'POST') { return $fail(405, 'post'); }
    $origin = $_SERVER['HTTP_ORIGIN'] ?? ($_SERVER['HTTP_REFERER'] ?? '');
    $o_host = parse_url($origin, PHP_URL_HOST);
    $o_port = parse_url($origin, PHP_URL_PORT);
    if (!$o_host || $o_host . ($o_port ? ':' . $o_port : '') !== ($_SERVER['HTTP_HOST'] ?? '')
        || !Security::tokenOk($_POST['sw1_csrf'] ?? '')) {
      return $fail(403, 'origin');
    }
    $id = (int) ($_POST['pass_id'] ?? 0);
    $image = (string) ($_POST['image'] ?? '');
    if ($id <= 0 || !preg_match(Likes::IMAGE_RE, $image)) { return $fail(400, 'bad'); }

    # the picture must be one this capture really shows
    $capture = $this->loadModel('Capture');
    $capture->getEnhancements($id);
    $capture->getImagePath($id);
    $pass = (string) ($capture->image_path ?? '');
    if ($pass === '' || !in_array($image, $capture->enhancements ?? [], true)) { return $fail(404, 'image'); }

    $res = Likes::toggle($pass, $image);
    if (isset($res['error'])) { return $fail($res['error'] === 'busy' ? 429 : 500, $res['error']); }
    echo json_encode($res);
  }
}
