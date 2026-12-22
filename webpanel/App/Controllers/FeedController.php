<?php

namespace App\Controllers;

use Config\Config;

# /feed (v1.6.0): the newest decoded captures as an Atom feed, for feed readers and anyone who
# follows the station without Discord. Each entry links its page and shows the card thumbnail;
# passes that gave no pictures are left out. Links are absolute, from the address the reader used.
class FeedController extends \Lib\Controller {
  const ENTRIES = 30;

  private static function base() {
    $https = (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off')
          || (($_SERVER['HTTP_X_FORWARDED_PROTO'] ?? '') === 'https');
    $host = preg_replace('/[^A-Za-z0-9.:\[\]-]/', '', (string) ($_SERVER['HTTP_HOST'] ?? 'localhost'));
    return ($https ? 'https' : 'http') . '://' . $host;
  }

  private static function x($s) {
    return htmlspecialchars((string) $s, ENT_QUOTES | ENT_XML1, 'UTF-8');
  }

  public function indexAction($args) {
    $cap = $this->loadModel('Capture');
    $cap->getList(1, self::ENTRIES * 2);
    $rows = array_values(array_filter($cap->list ?: [], function ($r) {
      return intval($r['decoded']) === 1 && intval($r['img_count']) > 0;
    }));
    $rows = array_slice($rows, 0, self::ENTRIES);
    $base = self::base();
    $title = Config::STATION_TITLE . ' · Raspberry-SatWX';
    $updated = $rows ? date('c', (int) $rows[0]['pass_start']) : date('c');

    header('Content-Type: application/atom+xml; charset=utf-8');
    header('Cache-Control: max-age=300');
    $o = '<?xml version="1.0" encoding="utf-8"?>' . "\n";
    $o .= '<feed xmlns="http://www.w3.org/2005/Atom">' . "\n";
    $o .= '  <title>' . self::x($title) . "</title>\n";
    $o .= '  <subtitle>' . self::x('Weather satellite pictures received by this station') . "</subtitle>\n";
    $o .= '  <link rel="alternate" type="text/html" href="' . self::x($base . '/captures') . '"/>' . "\n";
    $o .= '  <link rel="self" type="application/atom+xml" href="' . self::x($base . '/feed') . '"/>' . "\n";
    $o .= '  <id>' . self::x($base . '/feed') . "</id>\n";
    $o .= '  <updated>' . $updated . "</updated>\n";
    $o .= '  <icon>' . self::x($base . '/assets/web_img/icon-192.png') . "</icon>\n";
    $o .= '  <author><name>' . self::x(Config::STATION_TITLE) . "</name></author>\n";
    $tf = 'D d/m/Y H:i';
    foreach ($rows as $r) {
      $url = $base . '/captures/listImages?pass_id=' . intval($r['id']);
      $when = date($tf, (int) $r['pass_start']);
      $geo = intval($r['sat_type']) === 2;
      $bits = [$when];
      if (!$geo && $r['max_elev'] !== null && $r['max_elev'] !== '') $bits[] = intval($r['max_elev']) . '° max';
      if (!$geo) $bits[] = intval($r['daylight_pass']) === 1 ? 'day' : 'night';
      if ($r['quality'] !== null) $bits[] = 'quality ' . intval($r['quality']) . ' %';
      $bits[] = intval($r['img_count']) . ' pictures';
      $thumb = $base . '/images/thumb/' . str_replace('%2F', '/', rawurlencode($r['file_path'])) . '-website-thumbnail.jpg';
      $html = '<p><a href="' . self::x($url) . '"><img src="' . self::x($thumb) . '" alt=""/></a></p><p>'
            . self::x(implode(' · ', $bits)) . '</p>';
      $o .= "  <entry>\n";
      $o .= '    <title>' . self::x(($r['sat_name'] ?: 'Capture') . ' · ' . $when) . "</title>\n";
      $o .= '    <link rel="alternate" type="text/html" href="' . self::x($url) . '"/>' . "\n";
      $o .= '    <id>' . self::x($url) . "</id>\n";
      $o .= '    <updated>' . date('c', (int) $r['pass_start']) . "</updated>\n";
      $o .= '    <summary>' . self::x(implode(' · ', $bits)) . "</summary>\n";
      $o .= '    <content type="html">' . self::x($html) . "</content>\n";
      $o .= "  </entry>\n";
    }
    $o .= "</feed>\n";
    echo $o;
  }
}
