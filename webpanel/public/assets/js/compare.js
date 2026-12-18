// Before/after slider on a capture's page (v1.4.0, Views/Captures/show.html #cmp): two pictures of
// the same pass stacked, the top one clipped at the handle. The pictures are only fetched once the
// panel is opened (they are full size). The choice is kept for the session (sw1-cmp).
(function () {
  var box = document.getElementById('cmp');
  if (!box) return;
  var list;
  try { list = JSON.parse(box.getAttribute('data-images') || '[]'); } catch (e) { return; }
  if (!list || list.length < 2) return;
  var $ = function (id) { return document.getElementById(id); };
  var selA = $('cmp-a'), selB = $('cmp-b'), imgA = $('cmp-img-a'), imgB = $('cmp-img-b');
  var tagA = $('cmp-tag-a'), tagB = $('cmp-tag-b'), range = $('cmp-range'), stage = $('cmp-stage');

  list.forEach(function (it, i) {
    [selA, selB].forEach(function (sel) {
      var o = document.createElement('option'); o.value = i; o.textContent = it.name; sel.appendChild(o);
    });
  });
  var saved = {};
  try { saved = JSON.parse(sessionStorage.getItem('sw1-cmp') || '{}'); } catch (e) {}
  var byName = function (n) { for (var i = 0; i < list.length; i++) if (list[i].name === n) return i; return -1; };
  var a = byName(saved.a), b = byName(saved.b);
  if (a < 0) a = 0;
  if (b < 0 || b === a) b = a === 1 ? 0 : 1;
  selA.value = a; selB.value = b;

  function show() {
    var ia = list[+selA.value], ib = list[+selB.value];
    if (box.open) {
      if (imgA.getAttribute('src') !== ia.url) imgA.src = ia.url;
      if (imgB.getAttribute('src') !== ib.url) imgB.src = ib.url;
    }
    imgA.alt = tagA.textContent = ia.name;
    imgB.alt = tagB.textContent = ib.name;
    try { sessionStorage.setItem('sw1-cmp', JSON.stringify({ a: ia.name, b: ib.name })); } catch (e) {}
  }
  function move() { stage.style.setProperty('--x', range.value + '%'); }

  selA.addEventListener('change', show);
  selB.addEventListener('change', show);
  $('cmp-swap').addEventListener('click', function () { var t = selA.value; selA.value = selB.value; selB.value = t; show(); });
  range.addEventListener('input', move);
  box.addEventListener('toggle', show);
  // the arrow keys move the handle in small steps once it has focus
  stage.addEventListener('click', function (e) {
    if (e.target === range) return;
    var r = stage.getBoundingClientRect();
    range.value = Math.max(0, Math.min(100, (e.clientX - r.left) / r.width * 100)); move();
  });
  move(); show();
})();
