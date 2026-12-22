<?php

namespace App\Controllers;

use Lib\View;

# /best (v1.6.0): the best Meteor passes of each week, by quality (Capture::bestByWeek), the best
# one large, two more beside it. Public; linked from the footer and the Captures page.
class BestController extends \Lib\Controller {
  const WEEKS = 12;

  public function indexAction($args) {
    $cap = $this->loadModel('Capture');
    $weeks = $cap->bestByWeek(self::WEEKS, 3);
    $paths = [];
    foreach ($weeks as $w) { foreach ($w['top'] as $p) { $paths[] = $p['file_path']; } }
    $args = array_merge($args, ['weeks' => $weeks, 'page' => 'best', 'like_totals' => \Lib\Likes::totals($paths)]);
    View::renderTemplate('Best/index.html', $args);
  }
}
