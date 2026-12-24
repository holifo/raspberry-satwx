<?php

namespace App\Controllers;

use Config\Config;
use Lib\View;

# /stats (v1.10.0): what the station's history says, from Models\Stats. ?days=30|90|365 (the
# router's $args) sets the period of the figures; the calendar always covers CALENDAR_DAYS.
class StatsController extends \Lib\Controller {
  const PERIODS = [30, 90, 365];
  const CALENDAR_DAYS = 182;
  const INTERFERENCE_WEEKS = 12;

  public function indexAction($args) {
    $days = (int) ($args['days'] ?? 90);
    if (!in_array($days, self::PERIODS, true)) { $days = 90; }
    $st = $this->loadModel('Stats');
    $tz = Config::TIMEZONE;

    # the calendar: weeks (Monday first) of local days, oldest first
    $cal = $st->calendar(self::CALENDAR_DAYS, $tz);
    $zone = new \DateTimeZone($tz);
    $end = new \DateTime('today', $zone);
    $start = (clone $end)->modify('-' . (self::CALENDAR_DAYS - 1) . ' days');
    $start->modify('-' . ((int) $start->format('N') - 1) . ' days');
    $weeks = [];
    for ($d = clone $start; $d <= $end; $d->modify('+1 day')) {
      $k = $d->format('Y-m-d');
      $weeks[intdiv((int) $start->diff($d)->days, 7)][] = ['day' => $k, 'ts' => $d->getTimestamp(),
        'v' => $cal[$k] ?? null, 'future' => false];
    }

    View::renderTemplate('Stats/index.html', array_merge($args, array(
      'page' => 'stats', 'days' => $days, 'periods' => self::PERIODS,
      'sats' => $st->satellites($days),
      'records' => $st->records($days, $tz),
      'scatter' => $st->scatter($days),
      'bands' => $st->bands(),
      'weeks' => array_values($weeks),
      'hours' => $st->hours($days, $tz),
      'interference' => $st->interference(self::INTERFERENCE_WEEKS),
      'liked' => $st->topLiked(8, $days),
      'expect_days' => \App\Models\Stats::EXPECT_DAYS,
    )));
  }
}
