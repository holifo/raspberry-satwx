<?php

namespace App\Controllers;

use Lib\View;

# /best (v1.6.0): the best Meteor passes of each week, by quality (Capture::bestByWeek), the best
# one large, two more beside it. Public; linked from the footer and the Captures page.
class BestController extends \Lib\Controller {
  const WEEKS = 12;

  public function indexAction($args) {
    $cap = $this->loadModel('Capture');
    $args = array_merge($args, ['weeks' => $cap->bestByWeek(self::WEEKS, 3), 'page' => 'best']);
    View::renderTemplate('Best/index.html', $args);
  }
}
