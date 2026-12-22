/*
 * Likes on a capture's pictures (v1.7.0, Lib\Likes): the heart on each card of
 * .cap-grid[data-likes] (and the viewer's, through window.SW1_LIKES) likes the picture or takes
 * the like back, one per browser. POST /likes/toggle; every heart of the same picture follows
 * through the 'sw1-like' event ({image, liked, count}).
 */
(function () {
  'use strict';
  var grid = document.querySelector('.cap-grid[data-likes]');
  if (!grid) { return; }
  var tr = window.tr || function (k, d) { return d; };
  var passId = grid.getAttribute('data-likes'), csrf = grid.getAttribute('data-csrf') || '';
  var busy = {};

  function paint(btn, liked, count) {
    btn.classList.toggle('is-liked', liked);
    btn.setAttribute('aria-pressed', liked ? 'true' : 'false');
    btn.title = liked ? tr('unlike', 'You like this picture: click to take it back') : tr('like', 'Like this picture');
    var i = btn.querySelector('i');
    if (i) { i.className = (liked ? 'fas' : 'far') + ' fa-heart'; }
    var n = btn.querySelector('.like-n');
    if (n) { n.textContent = count > 0 ? count : ''; }
  }

  function toggle(btn) {
    var image = btn.getAttribute('data-image');
    if (!image || busy[image]) { return; }
    busy[image] = true;
    btn.classList.add('is-busy');
    var body = new URLSearchParams({ pass_id: passId, image: image, sw1_csrf: csrf });
    fetch('/likes/toggle', { method: 'POST', body: body, credentials: 'same-origin' })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (res) {
        if (!res.ok || res.j.error) {
          btn.classList.add('is-error');
          btn.title = res.j && res.j.error === 'busy'
            ? tr('like_busy', 'Too many likes from here for now: try again later')
            : tr('like_failed', 'The like could not be saved: reload the page and try again');
          setTimeout(function () { btn.classList.remove('is-error'); }, 1500);
          return;
        }
        document.dispatchEvent(new CustomEvent('sw1-like', { detail: { image: image, liked: res.j.liked, count: res.j.count } }));
      })
      .catch(function () { btn.classList.add('is-error'); setTimeout(function () { btn.classList.remove('is-error'); }, 1500); })
      .then(function () { busy[image] = false; btn.classList.remove('is-busy'); });
  }

  document.addEventListener('sw1-like', function (ev) {
    var d = ev.detail;
    document.querySelectorAll('.like-btn').forEach(function (b) {
      if (b.getAttribute('data-image') === d.image) {
        paint(b, d.liked, d.count);
        if (d.liked) { b.classList.remove('pop'); void b.offsetWidth; b.classList.add('pop'); }
      }
    });
  });

  // the hearts sit inside the cards' links: a click likes, it doesn't open the viewer
  grid.querySelectorAll('.like-btn').forEach(function (b) {
    b.addEventListener('click', function (ev) { ev.preventDefault(); ev.stopPropagation(); toggle(b); });
    b.addEventListener('keydown', function (ev) {
      if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); ev.stopPropagation(); toggle(b); }
    });
  });

  window.SW1_LIKES = { toggle: toggle, paint: paint };
})();
