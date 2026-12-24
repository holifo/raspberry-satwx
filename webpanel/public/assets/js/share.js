/*
 * The Share button on a capture's page (v1.11.0): the system's share sheet where the browser has
 * one (phones, Safari, Edge), else the link copied to the clipboard. Hidden without either.
 */
(function () {
  'use strict';
  var btn = document.querySelector('.share-btn');
  if (!btn) { return; }
  var canShare = typeof navigator.share === 'function';
  var canCopy = !!(navigator.clipboard && window.isSecureContext);
  if (!canShare && !canCopy) { return; }
  btn.hidden = false;
  btn.addEventListener('click', function () {
    var url = location.href.split('#')[0];
    var title = (btn.getAttribute('data-title') || document.title).trim();
    if (canShare) {
      navigator.share({ title: title, url: url }).catch(function () { /* closed by the user */ });
      return;
    }
    navigator.clipboard.writeText(url).then(function () {
      var label = btn.lastChild, old = label.textContent;
      label.textContent = ' ' + btn.getAttribute('data-copied');
      btn.classList.add('is-done');
      setTimeout(function () { label.textContent = old; btn.classList.remove('is-done'); }, 1800);
    }).catch(function () { /* clipboard refused */ });
  });
})();
